"""Install, verify and remove RobloxForge's skill catalog without destroying user work.

Design rules, each one earned by a defect this file used to have:

* A version stamp alone never proves an install. Every skill carries a manifest of the files we
  wrote and their hashes, so `status` can tell `current` from `partial` (payload missing) and
  `modified` (the payload changed, or extra files appeared).
* Manifests are untrusted input. They live on disk, in a directory the user can edit, so every path
  in one is validated and proven to stay inside the skill directory before anything is deleted.
* `current` means current in EVERY root the agent uses. Hermes runs one skill tree per profile, so
  one healthy profile and one untouched profile is not "current".
* Nothing is deleted to make room. Preflight runs over every root before a single byte is written; a
  foreign skill aborts the whole install, and a directory we do not fully own is moved to a
  timestamped backup instead of being removed.
* Installation is a transaction: every skill is staged and validated first, then activated by rename,
  and a failure anywhere restores what was already activated.
* Uninstall removes only files whose bytes still match the manifest. A modified file, an extra file,
  or a directory without a valid manifest is preserved and reported.
* `current` is decided by content, never by the version stamp: an install whose recorded hashes equal
  what this checkout would write is current, whatever release stamped it (DECISIONS #16).
* By default an agent gets ONE skill, the router. The 24 specialists travel inside it as
  `specialists/<name>/SPECIALIST.md` files it loads on demand; they are not named SKILL.md, because
  Hermes and Codex scan skill roots recursively and would list them again. `--full-set` also installs
  them as separate skills. Every listed skill costs its description in every turn of every chat
  (DECISIONS #15).
"""
import hashlib
import json
import os
import shutil
import stat
import time

from . import paths
from .errors import ForgeError

OUR_SKILLS = (
    "roblox-game-development",
    "roblox-docs",
    "roblox-analytics-liveops",
    "roblox-architecture",
    "roblox-audio",
    "roblox-characters-animation",
    "roblox-code-review",
    "roblox-data-stores",
    "roblox-game-systems",
    "roblox-input",
    "roblox-luau",
    "roblox-monetization",
    "roblox-networking",
    "roblox-npc-ai",
    "roblox-open-cloud",
    "roblox-performance",
    "roblox-physics",
    "roblox-security",
    "roblox-studio-mcp",
    "roblox-teleport-matchmaking",
    "roblox-testing",
    "roblox-text-chat",
    "roblox-tooling",
    "roblox-ui",
    "roblox-world-building",
)
ROUTER = "roblox-game-development"
SPECIALISTS = tuple(name for name in OUR_SKILLS if name != ROUTER)
SPECIALIST_DIR = "specialists"
SPECIALIST_FILE = "SPECIALIST.md"
STAMP = ".rbforge-version"
MANIFEST = ".rbforge-manifest.json"
ESSENTIAL = "SKILL.md"
POINTER = "KNOWLEDGE-PATH.txt"  # generated per checkout, so never part of the content comparison
LICENCE = "ROBLOX-SKILLS-LICENSE.txt"  # MIT text of the adopted specialists, beside them in skills/

# Discovered skill roots on this machine class. Env override wins.
_ROOTS = {
    "hermes": ("RBFORGE_HERMES_SKILLS",
               ("%LOCALAPPDATA%\\hermes\\skills", "~/AppData/Local/hermes/skills")),
    "claude": ("RBFORGE_CLAUDE_SKILLS", ("~/.claude/skills",)),
    "codex": ("RBFORGE_CODEX_SKILLS", ("~/.codex/skills",)),
    "grok": ("RBFORGE_GROK_SKILLS", ("~/.grok/skills",)),
    # Kimi Code keeps its home in ~/.kimi-code; older Kimi CLI builds used ~/.kimi.
    "kimi": ("RBFORGE_KIMI_SKILLS", ("~/.kimi-code/skills", "~/.kimi/skills")),
}


def _expand(p):
    return paths.expand(p)


def roots_for(agent):
    """Every skill root this agent keeps.

    Hermes runs one skill tree PER PROFILE (`profiles/<name>/skills`), so a single hardcoded root
    updates the wrong agent the moment more than one profile exists - it reports a skill as blocked
    while the session in front of you still loads the old copy.
    """
    env_name, candidates = _ROOTS[agent]
    env = os.environ.get(env_name)
    if env and os.path.isdir(env):
        return [env]
    out, seen = [], set()

    def add(path):
        # The same root arrives spelled two ways (`\\` vs `/`, case), and installing it twice is
        # just work; compare normalized paths, keep the first spelling.
        key = os.path.normcase(os.path.abspath(path))
        if path and key not in seen and os.path.isdir(path):
            seen.add(key)
            out.append(path)

    for cand in candidates:
        add(_expand(cand))
    if agent == "hermes":
        # paths.local_appdata(), not "%LOCALAPPDATA%": expandvars leaves %VAR% untouched off Windows,
        # so the literal string became a relative path and the profile scan found nothing.
        profiles = os.path.join(paths.local_appdata(), "hermes", "profiles")
        if os.path.isdir(profiles):
            for name in sorted(os.listdir(profiles)):
                # `.deleted` is where Hermes parks removed profiles; no session loads it, so
                # installing there only made "current" claims about a profile nobody runs.
                if name.startswith("."):
                    continue
                add(os.path.join(profiles, name, "skills"))
    return out


def _looks_like_ours(skill_dir):
    """Adopt an unstamped directory only if it is unmistakably a prior copy."""
    return os.path.isfile(os.path.join(skill_dir, "references", "development-loop.md"))


def _installed_version(skill_dir):
    try:
        with open(os.path.join(skill_dir, STAMP), encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return None


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_rel(rel, skill_dir, resolved=None):
    """Absolute path for a manifest entry, or None when the entry is not provably inside.

    `resolved` is a dict the caller keeps for one skill directory. It holds the real path of each
    folder already resolved, so a manifest resolves its two or three folders once instead of every
    entry (three `GetFinalPathNameByHandle` calls each; `skills status` spent most of its time there).

    A manifest is user-editable data, so it can name `../victim.txt`, a drive-qualified path, or a
    link out of the tree. Anything that does not resolve inside the skill directory is refused, and
    the refusal is what stops `remove` from becoming an arbitrary file deleter.
    """
    if not isinstance(rel, str) or not rel.strip():
        return None
    if rel.startswith(("/", "\\")) or ":" in rel or "\x00" in rel:
        return None
    parts = rel.replace("\\", "/").split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    candidate = os.path.join(skill_dir, *parts)
    resolved = {} if resolved is None else resolved

    def real_dir(path):
        if path not in resolved:
            resolved[path] = os.path.realpath(path)
        return resolved[path]

    root = real_dir(skill_dir)
    if _reparse_point(candidate):
        real = os.path.realpath(candidate)
    else:
        # Not a link itself, so its real path is its folder's real path plus its own name.
        real = os.path.join(real_dir(os.path.dirname(candidate)), parts[-1])
    if os.path.commonpath([root, real]) != root:
        return None  # a symlink or a crafted name escaped the tree
    return candidate


def _reparse_point(path):
    """True for a symlink, a junction or any other reparse point; one lstat, False when absent."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(
        getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _read_manifest(skill_dir, version=None, resolved=None):
    """A validated manifest, or None.

    Requires the documented shape, a version that matches the stamp, at least one entry, the
    essential file, and every path provably inside the directory. A manifest that fails any of these
    is treated as absent: the install then reads as `partial`, never `current`.
    """
    try:
        with open(os.path.join(skill_dir, MANIFEST), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or set(data) - {"version", "files", "dirs"}:
        return None
    resolved = {} if resolved is None else resolved
    dirs = data.get("dirs")
    if dirs is not None and (not isinstance(dirs, list)
                             or any(safe_rel(d, skill_dir, resolved) is None for d in dirs)):
        return None
    files = data.get("files")
    if not isinstance(files, dict) or not files:
        return None
    if version is not None and data.get("version") != version:
        return None
    if ESSENTIAL not in files:
        return None
    for rel, want in files.items():
        if not isinstance(want, str) or len(want) != 64:
            return None
        if safe_rel(rel, skill_dir, resolved) is None:
            return None
    return data


def _is_link(path):
    """A symlink or a Windows junction. Junctions are directories, not symlinks, to the OS."""
    if os.path.islink(path):
        return True
    checker = getattr(os.path, "isjunction", None)
    try:
        return bool(checker and checker(path))
    except OSError:
        return False


def _manifest_files(skill_dir):
    """Every file we would write for this skill, relative to its directory."""
    out = []
    for base, _dirs, names in os.walk(skill_dir):
        for name in names:
            rel = os.path.relpath(os.path.join(base, name), skill_dir).replace("\\", "/")
            if rel in (STAMP, MANIFEST):
                continue
            out.append(rel)
    return sorted(out)


def _manifest_dirs(skill_dir):
    """Every directory inside the skill, links included and never followed.

    Files alone are not an inventory: a user can add an empty folder or a junction into a skill, and
    a file-only walk cannot see either - so `remove` would delete them and `_matches_source` would call
    the tree ours. Links are reported as themselves, never as their target.
    """
    out = []
    for base, dirs, _names in os.walk(skill_dir, followlinks=False):
        prune = []
        for name in list(dirs):  # a stable copy: removing while iterating skips the next entry
            path = os.path.join(base, name)
            rel = os.path.relpath(path, skill_dir).replace("\\", "/")
            out.append(rel)
            if _is_link(path):
                prune.append(name)  # never descend: the target is not ours
        for name in prune:
            dirs.remove(name)
    return sorted(out)


def _extra_files(skill_dir, manifest):
    """Anything on disk this install never wrote - files, empty folders, symlinks, junctions."""
    if manifest is None:
        return []
    known = set(manifest.get("files") or {})
    known.update({STAMP, MANIFEST})
    extras = [p for p in _manifest_files(skill_dir) if p not in known]
    owned_dirs = manifest.get("dirs")
    if owned_dirs is not None:  # manifests before 0.13.11 did not record directories
        extras += [d for d in _manifest_dirs(skill_dir) if d not in set(owned_dirs)]
    return sorted(extras)


def _expected_tree(name, src_root=None):
    """What an install of `name` from this checkout holds: ({rel: source file}, [rel dirs]), or None.

    For every skill but the router that is its source folder. The router also carries each specialist
    as `specialists/<name>/`, with the specialist's SKILL.md renamed SPECIALIST.md and every other byte
    identical. The generated knowledge pointer, stamp and manifest are not part of it.
    """
    src_root = src_root or paths.skills_source_dir()
    base = os.path.join(src_root, name)
    if not os.path.isdir(base):
        return None
    files = {rel: os.path.join(base, rel.replace("/", os.sep)) for rel in _manifest_files(base)
             if rel != POINTER}
    dirs = list(_manifest_dirs(base))
    if name == ROUTER:
        bundled = [spec for spec in SPECIALISTS if os.path.isdir(os.path.join(src_root, spec))]
        if bundled:
            dirs.append(SPECIALIST_DIR)
        for spec in bundled:
            sdir = os.path.join(src_root, spec)
            prefix = "%s/%s/" % (SPECIALIST_DIR, spec)
            dirs.append(prefix[:-1])
            dirs.extend(prefix + d for d in _manifest_dirs(sdir))
            for rel in _manifest_files(sdir):
                target = SPECIALIST_FILE if rel == ESSENTIAL else rel
                files[prefix + target] = os.path.join(sdir, rel.replace("/", os.sep))
        licence = os.path.join(src_root, LICENCE)
        if bundled and os.path.isfile(licence):
            # The adopted specialists are MIT: their licence travels with every installed copy.
            files["%s/%s" % (SPECIALIST_DIR, LICENCE)] = licence
    return files, sorted(dirs)


def expected_hashes(name, src_root=None):
    """{rel: sha256} of what this checkout installs for `name` (pointer excluded), or None."""
    tree = _expected_tree(name, src_root)
    if tree is None:
        return None
    return {rel: _sha(path) for rel, path in tree[0].items()}


def _stage_copy(name, stage, src_root):
    """Write what `_expected_tree` describes into `stage` (which must not exist yet)."""
    shutil.copytree(os.path.join(src_root, name), stage)
    if name != ROUTER:
        return
    for spec in SPECIALISTS:
        sdir = os.path.join(src_root, spec)
        if not os.path.isdir(sdir):
            continue
        dst = os.path.join(stage, SPECIALIST_DIR, spec)
        shutil.copytree(sdir, dst)
        if os.path.isfile(os.path.join(dst, ESSENTIAL)):
            os.replace(os.path.join(dst, ESSENTIAL), os.path.join(dst, SPECIALIST_FILE))
    licence = os.path.join(src_root, LICENCE)
    if os.path.isdir(os.path.join(stage, SPECIALIST_DIR)) and os.path.isfile(licence):
        shutil.copyfile(licence, os.path.join(stage, SPECIALIST_DIR, LICENCE))


def _matches_source(skill_dir, name, src_root=None):
    """True when every file and directory matches what this checkout installs: provably ours."""
    tree = _expected_tree(name, src_root)
    if tree is None:
        return False
    files, dirs = tree
    ours = [rel for rel in _manifest_files(skill_dir) if rel != POINTER]
    if sorted(ours) != sorted(files):
        return False
    # An empty folder or a junction the user added is not in the source tree, so the copy is not
    # provably ours and must be backed up rather than replaced in place.
    if _manifest_dirs(skill_dir) != dirs:
        return False
    for rel in ours:
        try:
            if _sha(os.path.join(skill_dir, rel.replace("/", os.sep))) != _sha(files[rel]):
                return False
        except OSError:
            return False
    return True


_NO_EXPECTATION = object()


def state_of(skill_dir, expected=_NO_EXPECTATION):
    """One directory's state: absent | foreign | partial | legacy | modified | stale | current.

    `expected` is `expected_hashes(<name>)`; it is computed here when the caller did not pass it.
    `current` means the recorded hashes equal what this checkout installs, whatever release wrote the
    stamp: a patch release that changed no skill no longer calls every install stale. `stale` means the
    content really differs. Without a source to compare (a name this checkout does not ship) the stamp
    is the only evidence left and decides.
    """
    from . import __version__

    if not os.path.isdir(skill_dir):
        return "absent"
    version = _installed_version(skill_dir)
    if version is None:
        return "stale (unstamped)" if _looks_like_ours(skill_dir) else "foreign"
    resolved = {}
    manifest = _read_manifest(skill_dir, version, resolved)
    if manifest is None:
        if not os.path.isfile(os.path.join(skill_dir, ESSENTIAL)):
            # Pre-manifest installs can only be judged by their entry point.
            return "partial (no SKILL.md)"
        if os.path.isfile(os.path.join(skill_dir, MANIFEST)):
            return "partial (manifest rejected)"
        # Version stamp alone proves nothing: without a manifest there is no record of which files we
        # wrote or whether they survived. Reinstall migrates it; until then it is not `current`.
        return "legacy (no manifest)"
    else:
        for rel, want in manifest["files"].items():
            path = safe_rel(rel, skill_dir, resolved)
            if path is None or not os.path.isfile(path):
                return "partial (missing %s)" % rel
            if _sha(path) != want:
                return "modified (%s)" % rel
    if _extra_files(skill_dir, manifest):
        return "modified (extra files kept)"
    if expected is _NO_EXPECTATION:
        expected = expected_hashes(os.path.basename(os.path.normpath(skill_dir)))
    if expected is not None:
        installed = {rel: want for rel, want in manifest["files"].items() if rel != POINTER}
        if installed == expected:
            return "current"
        if version != __version__:
            return "stale (%s -> %s)" % (version, __version__)
        return "stale (content differs from this checkout)"
    if version != __version__:
        return "stale (%s -> %s)" % (version, __version__)
    return "current"


# Worst-first: one bad root must not be hidden by a healthy one.
_WORST = ("foreign", "partial", "legacy", "stale", "modified", "absent")


def _combine(values):
    for prefix in _WORST:
        for v in values:
            if v.startswith(prefix):
                return v
    return "current"


PROBLEMS_SHOWN = 6  # the default status lists at most this many root/skill pairs per agent


def _states():
    """{agent: roots}, {dir: state} for every skill name in every root, read side by side."""
    from concurrent.futures import ThreadPoolExecutor

    all_roots = {agent: roots_for(agent) for agent in _ROOTS}
    expected = {name: expected_hashes(name) for name in OUR_SKILLS}  # hashed once, not per root
    jobs = sorted({(os.path.join(r, name), name) for roots in all_roots.values() for r in roots
                   for name in OUR_SKILLS})
    # Hundreds of small reads: disk-bound, so the directories are read side by side.
    with ThreadPoolExecutor(max_workers=8) as pool:
        states = list(pool.map(lambda job: state_of(job[0], expected[job[1]]), jobs))
    return all_roots, {job[0]: state for job, state in zip(jobs, states)}


def _is_problem(name, state):
    """Whether a root/skill pair needs attention. The router must be current in every root. A
    specialist is optional at the top level (the router carries it), so its absence is normal and a
    foreign folder with its name is somebody else's; any copy of ours that is not current is reported."""
    if name == ROUTER:
        return state != "current"
    return not (state == "current" or state == "absent" or state.startswith("foreign"))


def status(full=False):
    """Skill health per agent.

    Default (bounded, a few KB): per agent the roots, the install mode, the worst state, counts per
    state, and only the root/skill pairs that need attention (at most PROBLEMS_SHOWN). `full=True`
    adds the per-skill map and, for agents with more than one root, every root's state per skill.
    """
    all_roots, states_by_dir = _states()
    out = {}
    for agent in _ROOTS:
        roots = all_roots[agent]
        entry = {"root": roots[0] if roots else None, "roots": len(roots)}
        if not roots:
            entry.update(state="absent", current=False, note="skill directory not found",
                         fix="install the agent, or set %s to its skill folder" % _ROOTS[agent][0])
            if full:
                entry["skills"] = {name: "absent" for name in OUR_SKILLS}
            out[agent] = entry
            continue
        counts, problems, separate = {}, [], 0
        for root in roots:
            for name in OUR_SKILLS:
                state = states_by_dir[os.path.join(root, name)]
                if name != ROUTER and state == "absent":
                    continue  # the normal router install: nothing to count
                key = state.split(" ")[0]
                counts[key] = counts.get(key, 0) + 1
                if name != ROUTER and not state.startswith("foreign"):
                    separate += 1
                if _is_problem(name, state):
                    problems.append({"root": root, "skill": name, "state": state})
        router_states = [states_by_dir[os.path.join(r, ROUTER)] for r in roots]
        worst = _combine([p["state"] for p in problems] + router_states)
        entry["mode"] = ("full-set" if separate >= len(SPECIALISTS) * len(roots)
                         else "router" if separate == 0 else "router + %d separate copies" % separate)
        entry["state"] = worst
        entry["current"] = not problems
        entry["counts"] = counts
        if problems:
            entry["problems_total"] = len(problems)
            entry["problems"] = problems[:PROBLEMS_SHOWN]
            # A folder of that name that is not ours blocks the install, so `update` alone cannot fix it.
            foreign = [os.path.join(p["root"], p["skill"]) for p in problems if p["state"].startswith("foreign")]
            entry["fix"] = ("move or rename %s, then rbforge skills install %s" % (" and ".join(foreign), agent)
                            if foreign else "rbforge skills update %s" % agent)
        if full:
            entry["roots"] = roots
            per_skill = {}
            for name in OUR_SKILLS:
                per_root = {r: states_by_dir[os.path.join(r, name)] for r in roots}
                per_skill[name] = _combine(list(per_root.values()))
                if len(roots) > 1:
                    entry.setdefault("by_root", {})[name] = per_root
            entry["skills"] = per_skill
        out[agent] = entry
    return out


def drift():
    """For doctor: per agent, the worst state and how many root/skill pairs need attention (by
    content hash). Small on purpose; `rbforge skills status` has the detail."""
    out = {}
    for agent, entry in status().items():
        brief = {"state": entry["state"], "current": entry["current"]}
        if entry.get("problems_total"):
            brief["problems"] = entry["problems_total"]
            brief["fix"] = entry["fix"]
        elif entry.get("note"):
            brief["note"] = entry["note"]
        out[agent] = brief
    return out


def _write_manifest(dst, version):
    files = {rel: _sha(os.path.join(dst, rel.replace("/", os.sep))) for rel in _manifest_files(dst)}
    payload = {"version": version, "files": files, "dirs": _manifest_dirs(dst)}
    with open(os.path.join(dst, MANIFEST), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, sort_keys=True)
    with open(os.path.join(dst, STAMP), "w", encoding="utf-8") as fh:
        fh.write(version)
    return payload


def _write_knowledge_pointer(dst, src_root):
    """Where the forge itself is, for an agent whose shell does not find `rbforge` on PATH."""
    root = os.path.dirname(os.path.abspath(src_root))
    # macOS and most Linux systems have no `python`. An absolute interpreter path would die with that
    # Python's next update, and nothing compares this file.
    python, launcher = ("python", "rbforge.cmd") if os.name == "nt" else ("python3", "./rbforge")
    with open(os.path.join(dst, POINTER), "w", encoding="utf-8") as fh:
        fh.write("RobloxForge is at:\n%s\n\nIf `rbforge` is not on PATH, run %s in that folder, or its CLI as:\n"
                 "%s \"%s\" --help\n" % (root, launcher, python, os.path.join(root, "src", "rbforge_cli.py")))


def backup_root():
    """Where replaced copies go. Never inside a skill root: every directory there is a loadable skill,
    and a backup named `roblox-audio.rbforge-backup-*` shows up as a duplicate skill in the agent UI."""
    return os.path.join(paths.home(), "backups")


def migrate_backups(agents=None):
    """Move backups that older versions left inside skill roots into the private backup folder.

    Only directories named after one of our own skills are touched - `<skill>.rbforge-backup-*` - so an
    unrelated folder whose name merely contains that marker is left alone. Failures are reported, not
    swallowed, and every agent name is validated before anything is read or moved.
    """
    targets = list(agents or _ROOTS)
    for agent in targets:
        if agent not in _ROOTS:
            raise ForgeError("RBF-ARG-001", "unknown agent %r" % agent,
                             hint="one of: %s" % ", ".join(_ROOTS))
    moved, failed = [], []
    by_agent = {agent: {"moved": [], "failed": []} for agent in targets}
    for agent in targets:
        for root in roots_for(agent):
            try:
                names = os.listdir(root)
            except OSError as exc:
                message = "%s: %s" % (root, exc)
                failed.append(message)
                by_agent[agent]["failed"].append(message)
                continue
            for name in names:
                if not any(name.startswith(skill + ".rbforge-backup-") for skill in OUR_SKILLS):
                    continue  # not ours, even if the marker appears somewhere in the name
                source = os.path.join(root, name)
                if not os.path.isdir(source):
                    continue
                try:
                    os.makedirs(backup_root(), exist_ok=True)
                    target = _unique(os.path.join(backup_root(), name))
                    os.replace(source, target)  # a rename: every byte inside moves with it
                    moved.append(target)
                    by_agent[agent]["moved"].append(target)
                except OSError as exc:
                    message = "%s: %s" % (source, exc)
                    failed.append(message)
                    by_agent[agent]["failed"].append(message)
    return {"moved": moved, "failed": failed, "by_agent": by_agent}


def _unique(path):
    """A path that does not exist yet - backups must never overwrite each other."""
    candidate, n = path, 1
    while os.path.exists(candidate):
        candidate = "%s-%d" % (path, n)
        n += 1
    return candidate


def _plan(agent, names=OUR_SKILLS):
    """Preflight every root before touching anything.

    Returns (roots, plan) where plan maps root -> {skill: decision}. Decision is one of
    `current` (skip), `install`, `replace`, `backup-and-replace` or `blocked:<reason>`.
    """
    src_root = paths.skills_source_dir()
    roots = roots_for(agent)
    expected = {name: expected_hashes(name, src_root) for name in names}
    plan = {}
    for root in roots:
        per_skill = {}
        for name in names:
            if expected[name] is None:
                per_skill[name] = "blocked: source skill %s is missing from this install" % name
                continue
            dst = os.path.join(root, name)
            state = state_of(dst, expected[name])
            if state == "absent":
                per_skill[name] = "install"
            elif state.startswith("foreign"):
                per_skill[name] = ("blocked: %s is not RobloxForge's; move or rename it, then run "
                                   "the command again" % dst)
            elif state == "current" and _records_dirs(dst):
                # Same content as this checkout, whatever release stamped it: nothing to copy.
                per_skill[name] = "current"
            elif state.startswith(("modified", "partial")):
                # Something on disk differs from what we recorded - an edited file, an added folder,
                # a touched generated pointer. Never replace in place: keep a copy, always.
                per_skill[name] = "backup-and-replace"
            elif state.startswith("stale (") and _records_dirs(dst):
                # An older release, and state_of just proved it untouched: every file matches the
                # manifest that install wrote and nothing was added. It is ours, so it is replaced.
                # Comparing it with the NEW source instead called every skill whose text changed
                # between releases a user copy and kept a backup of it per root per upgrade.
                per_skill[name] = "replace"
            else:
                # No usable record of the tree (unstamped, legacy, or a manifest from before 0.13.11,
                # which has no `dirs` and so cannot prove a folder or a link the user added is ours):
                # replace in place only when files AND directories equal the shipped copy.
                per_skill[name] = ("replace" if _matches_source(dst, name, src_root)
                                   else "backup-and-replace")
        plan[root] = per_skill
    return roots, plan


def _records_dirs(skill_dir):
    """True when the install's own manifest inventories directories as well as files."""
    manifest = _read_manifest(skill_dir, _installed_version(skill_dir))
    return manifest is not None and manifest.get("dirs") is not None


def _migration_note(migration, agent):
    """What migration did for this agent, or "" - failures must reach the caller, not vanish."""
    report = (migration.get("by_agent") or {}).get(agent) or {}
    parts = []
    if report.get("moved"):
        parts.append("migrated %d backup(s) out of a skill root" % len(report["moved"]))
    if report.get("failed"):
        parts.append("MIGRATION FAILED: " + "; ".join(report["failed"]))
    return ("; " + "; ".join(parts)) if parts else ""


def _no_unrecorded_dirs(skill_dir):
    """True when no folder or link on disk is unaccounted for by the manifest.

    A current manifest lists its directories, and `state_of` already compared them. A manifest from
    before 0.13.11 lists only files, so every folder on disk must be the parent of a recorded file
    and none may be a link; otherwise the copy is not provably untouched.
    """
    manifest = _read_manifest(skill_dir, _installed_version(skill_dir))
    if manifest is None:
        return False
    if manifest.get("dirs") is not None:
        return True
    parents = set()
    for rel in manifest["files"]:
        parts = rel.split("/")[:-1]
        parents.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
    for rel in _manifest_dirs(skill_dir):
        if rel not in parents or _is_link(os.path.join(skill_dir, *rel.split("/"))):
            return False
    return True


def _retire_specialists(root):
    """Router install: take back the separate specialist copies this forge's own ledger proves it
    wrote and nobody edited. Anything else stays where it is and is reported.

    Proof is the stamp plus a valid manifest whose every file still matches and no extra entry
    (`current` or `stale`). An edited, partial or manifest-less copy is the user's to keep; a folder
    without our stamp is not ours at all and is not even mentioned.
    """
    removed, kept = [], []
    for name in SPECIALISTS:
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        state = state_of(d, None)  # only the ledger matters here, not the source
        if state.startswith("foreign"):
            continue
        ledger_clean = state == "current" or (state.startswith("stale (") and state != "stale (unstamped)")
        if ledger_clean and _no_unrecorded_dirs(d):
            outcome, detail = _remove_one(d, name)
            (removed if outcome == "removed" else kept).append(detail if outcome != "removed" else name)
        else:
            kept.append("%s (%s)" % (name, state))
    return removed, kept


def install(agents=None, full=False):
    """`install_report` without the list of blocked agents."""
    return install_report(agents, full)[0]


def install_report(agents=None, full=False):
    """Copy our skills into every skill root each agent has, as one transaction per root.

    Returns ({agent: what happened}, [agents where a folder that is not ours blocked the install]).

    Default: the router alone, carrying the specialists as on-demand files, and the separate
    specialist copies an earlier install left are taken back when they are provably untouched.
    `full=True`: the router plus all 24 specialists as separate skills.
    """
    from . import __version__

    targets = agents or list(_ROOTS)
    for agent in targets:
        if agent not in _ROOTS:
            raise ForgeError("RBF-ARG-001", "unknown agent %r" % agent,
                             hint="one of: %s" % ", ".join(_ROOTS))
    names = OUR_SKILLS if full else (ROUTER,)
    results, blocked_agents = {}, []
    migration = migrate_backups(targets)
    for agent in targets:
        roots, plan = _plan(agent, names)
        if not roots:
            results[agent] = "skipped: no skill directory found" + _migration_note(migration, agent)
            continue
        blocked = [msg for per in plan.values() for msg in per.values()
                   if isinstance(msg, str) and msg.startswith("blocked")]
        if blocked:
            # Nothing was written: a foreign skill anywhere cancels the whole batch.
            blocked_agents.append(agent)
            results[agent] = ("blocked before any change: " + "; ".join(sorted(set(blocked)))
                              + _migration_note(migration, agent))
            continue

        src_root = paths.skills_source_dir()
        notes = []
        for root in roots:
            pending = [name for name in names if plan[root][name] != "current"]
            skipped = [name for name in names if plan[root][name] == "current"]

            # Phase 1: stage and validate every replacement before activating any of them.
            staged = {}
            attempted = []
            try:
                for name in pending:
                    stage = _unique(os.path.join(root, ".rbforge-stage-%s-%s-%d"
                                                 % (name, os.urandom(3).hex(), os.getpid())))
                    # Recorded before the copy: copytree can create the directory and then fail,
                    # which would leave debris that no cleanup list knows about.
                    attempted.append(stage)
                    _stage_copy(name, stage, src_root)
                    _write_knowledge_pointer(stage, src_root)
                    _write_manifest(stage, __version__)
                    manifest = _read_manifest(stage, __version__)
                    if manifest is None or not os.path.isfile(os.path.join(stage, ESSENTIAL)):
                        raise ForgeError("RBF-SKILL-004",
                                         "staged copy of %s failed validation" % name,
                                         hint="nothing was activated")
                    staged[name] = stage
            except (OSError, ForgeError) as exc:
                for stage in attempted:
                    shutil.rmtree(stage, ignore_errors=True)
                raise ForgeError("RBF-SKILL-002", "could not stage %s: %s" % (agent, exc),
                                 hint="nothing was replaced")

            # Phase 2: activate by rename, recording what to undo.
            done, kept = [], []
            try:
                for name in pending:
                    stage = staged[name]
                    dst = os.path.join(root, name)
                    backup = None
                    if os.path.isdir(dst):
                        os.makedirs(backup_root(), exist_ok=True)
                        base = os.path.join(backup_root(), "%s.%s-%s" % (
                            name, time.strftime("%Y%m%d-%H%M%S"), os.urandom(2).hex()))
                        backup = _unique(base)
                        paths.replace(dst, backup)  # brief retry on a passing Windows lock
                    # The operation is in flight from this point: the original is already in the
                    # backup, so a failure below must put it back, not just report.
                    done.append((dst, backup, plan[root][name]))
                    paths.replace(stage, dst)
            except OSError as exc:
                restored, failed = [], []
                for dst, backup, decision in reversed(done):
                    try:
                        if os.path.isdir(dst):
                            shutil.rmtree(dst, ignore_errors=True)
                        if backup and os.path.isdir(backup):
                            paths.replace(backup, dst)
                        elif not backup:
                            pass  # nothing owned before: the empty destination is the restoration
                        restored.append(os.path.basename(dst))
                    except OSError:
                        failed.append(os.path.basename(dst))
                for stage in staged.values():
                    shutil.rmtree(stage, ignore_errors=True)
                detail = "restored %s" % ", ".join(restored) if restored else "nothing to restore"
                code = "RBF-SKILL-003"
                if failed:
                    detail += ("; ROLLBACK_FAILED for %s - the previous copy is under %s"
                               % (", ".join(failed), backup_root()))
                    code = "RBF-SKILL-005"
                raise ForgeError(code, "activation failed at %s: %s" % (agent, exc), hint=detail)

            for _dst, backup, decision in done:
                if backup and decision != "backup-and-replace":
                    shutil.rmtree(backup, ignore_errors=True)
                elif backup:
                    kept.append(os.path.basename(backup))
            retired, edited = ([], []) if full else _retire_specialists(root)
            parts = []
            if done:
                parts.append("installed %d" % len(done))
            if kept:
                parts.append("kept user copies: %s" % ", ".join(kept))
            if skipped:
                parts.append("already current %d" % len(skipped))
            if retired:
                parts.append("removed %d separate specialist copies (the router carries them)"
                             % len(retired))
            if edited:
                parts.append("kept edited specialist copies: %s" % ", ".join(edited))
            notes.append("%s: %s" % (root, "; ".join(parts) or "nothing to do"))
        results[agent] = " | ".join(notes) + _migration_note(migration, agent)
    return results, blocked_agents


def _remove_one(d, name):
    """Uninstall one skill directory: ("removed" | "kept" | "refused", detail)."""
    stamp = _installed_version(d)
    if stamp is None:
        return "refused", "%s (no RobloxForge stamp)" % name
    manifest = _read_manifest(d, stamp)
    if manifest is None:
        return "refused", "%s (legacy or invalid manifest - reinstall first)" % name

    # Preflight the whole skill before deleting one byte of it.
    targets_ok, modified = [], []
    for rel, want in manifest["files"].items():
        path = safe_rel(rel, d)
        if path is None:
            return "refused", "%s (manifest names a path outside the skill)" % name
        if os.path.isfile(path):
            targets_ok.append(path) if _sha(path) == want else modified.append(rel)
    for path in targets_ok:
        try:
            os.remove(path)
        except OSError:
            modified.append(os.path.basename(path))
    for rel in (STAMP, MANIFEST):
        try:
            os.remove(os.path.join(d, rel))
        except OSError:
            pass
    # The knowledge pointer is generated, but the user may have edited it: it goes through the same
    # manifest-hash rule as every other managed file.
    pointer = os.path.join(d, POINTER)
    if os.path.isfile(pointer):
        want = (manifest.get("files") or {}).get(POINTER)
        if want is None or _sha(pointer) == want:
            try:
                os.remove(pointer)
            except OSError:
                pass
        else:
            modified.append(POINTER)
    # Remove only directories the manifest recorded, deepest first, and only when empty.
    owned_dirs = manifest.get("dirs") or []
    for rel in sorted(owned_dirs, key=len, reverse=True):
        path = safe_rel(rel, d)
        if path:
            try:
                os.rmdir(path)
            except OSError:
                pass
    leftovers = _extra_files(d, manifest) if os.path.isdir(d) else []
    stray = _manifest_files(d) if os.path.isdir(d) else []
    if leftovers or stray:
        return "kept", "%s (kept %s)" % (name, ", ".join((leftovers + stray)[:3]))
    try:
        os.rmdir(d)  # never rmtree: an unknown entry must stop the delete
    except OSError:
        return "kept", "%s (directory not empty)" % name
    return "removed", name


def remove(agents=None):
    """Uninstall ONLY files whose bytes still match our manifest.

    Refuses a directory without a version stamp (not ours), skips a legacy install with no manifest
    (we cannot tell our files from the user's without one), preserves modified and extra files, and
    validates every manifest path before deleting anything.
    """
    targets = agents or list(_ROOTS)
    results = {}
    for agent in targets:
        roots = roots_for(agent)
        if not roots:
            results[agent] = "no skill directory"
            continue
        removed, kept, refused = [], [], []
        for root in roots:
            for name in OUR_SKILLS:
                d = os.path.join(root, name)
                if not os.path.isdir(d):
                    continue
                outcome, detail = _remove_one(d, name)
                {"removed": removed, "kept": kept, "refused": refused}[outcome].append(detail)
        parts = []
        if removed:
            parts.append("removed %d" % len(removed))
        if kept:
            parts.append("kept: %s" % "; ".join(kept))
        if refused:
            parts.append("refused: %s" % "; ".join(refused))
        results[agent] = " | ".join(parts) or "nothing of ours present"
    return results

"""Pre-Studio verification gate: catch what a Studio boot would catch, cheaper.

Booting a Studio playtest to discover a syntax error, a type mismatch or an
unanchored floor costs 10-30 seconds and a pile of context. This module runs
the checks that do not need the engine first, so only real runtime questions
reach the official Studio MCP.

Three outcomes matter and they are NOT the same:

  pass        every check that could run, ran, and passed
  fail        at least one check proved a defect
  incomplete  no defect found, but something could not be checked

`incomplete` is deliberately distinct from `pass`: a machine without StyLua is
not a machine with clean formatting, and an agent must never read a skip as a
green light. Rungs that need the live engine (playtest, Open Cloud) are out of
scope here and reported as not-run rather than faked.
"""
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

from . import luau_text
from . import paths
from . import project as project_mod
from . import rojo_tree
from . import traps
from .errors import ForgeError

# Rung 1 tools: each absent one lowers coverage instead of failing the run.
STATIC_TOOLS = {
    "stylua": "formatter (rokit add JohnnyMorganz/StyLua)",
    "selene": "linter (rokit add Kampfkarren/selene)",
    "luau-lsp": "typechecker (rokit add JohnnyMorganz/luau-lsp)",
}

# Calls that run code nobody reviewed. A `fail` is a defect wherever it stands; a `warn` is a documented
# feature that needs a look (DECISIONS #6: a gate never forbids a method).
DANGEROUS = [
    (re.compile(r"\bloadstring\s*\("), "loadstring", "fail",
     "loadstring is disabled in production and is a backdoor signature"),
    (re.compile(r"\bgetfenv\s*\(|\bsetfenv\s*\("), "fenv", "fail",
     "getfenv/setfenv break type checking and are sandbox escapes"),
    (re.compile(r"\brequire\s*\(\s*\d+\s*\)"), "require-by-id", "warn",
     "runs code that is not in this repository: pin the asset version and review it"),
]

# A part made by script, with the variable it is assigned to when there is one.
_NEW_PART = re.compile(r"(?:(?<![\w.])([\w.]+)\s*(?::[^=\n]*)?=\s*)?"
                       r"(?<![\w.])Instance\.new\s*\(\s*[\"']"
                       r"(?:Part|WedgePart|MeshPart|SpawnLocation|TrussPart)[\"']\s*\)")
# `part.Anchored = fixed`, `{ Anchored = true }` and `part.Anchored, part.CanCollide = true, false`.
_SETS_ANCHORED = re.compile(r"(?:([\w.]+)\s*\.\s*)?\bAnchored\s*(?:,[^=\n]*)?=(?!=)")

# How far after an Instance.new a loop or a property table that sets Anchored may stand.
ANCHOR_WINDOW = 600

# A require by string whose first part is an alias. The engine reference (LuaGlobals.require) resolves ./ ../
# @self/ and @game/ only; @lune/ is Lune's own and never reaches Roblox.
_ALIAS_REQUIRE = re.compile(r"\brequire\s*\(?\s*[\"'`](@(?!(?:self|game|lune)[/\"'`])[^\"'`\n]+)")

# Names Roblox provides and Lune does not: a spec that reads one without making it needs the engine.
_ENGINE_GLOBAL = re.compile(r"(?<![\w.:])(game|workspace|script|Instance|Enum|Vector3|CFrame|Color3|UDim2)\s*[.:]")
_LUNE_REQUIRE = re.compile(r"\brequire\s*\(?\s*[\"'`]@lune/")

# Unit specs run side by side; each keeps its own 180 s ceiling, and once the rung has spent this many
# seconds no new spec starts (the rest are reported as not run, so ten hung specs cost minutes, not half
# an hour).
UNIT_BUDGET = 600
# Proven defects listed one by one before the rest becomes a count.
FAILS_SHOWN = 40
_WORKERS = min(8, os.cpu_count() or 4)
# Characters of file names per selene call: Windows caps a whole command line at 32,767.
_ARGV_BUDGET = 24000


def _run(argv, cwd, timeout=180):
    """Run one check command. Returns (code, output). Never raises."""
    try:
        # The tools print UTF-8 (selene draws its diagnostics with box characters); the locale's code
        # page turned that into mojibake.
        done = subprocess.run(argv, cwd=cwd, capture_output=True, stdin=subprocess.DEVNULL, text=True,
                              timeout=timeout, encoding="utf-8", errors="replace")
        return done.returncode, ((done.stdout or "") + (done.stderr or "")).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "could not run %r: %s" % (argv[0], exc)


def _luau_files(root):
    out = []
    for base, dirs, files in paths.walk(root):
        dirs[:] = [d for d in dirs if d not in {".git", "Packages", "ServerPackages",
                                                "node_modules", "DevPackages"}]
        for name in files:
            if name.endswith(".luau") or name.endswith(".lua"):
                out.append(os.path.join(base, name))
    return sorted(out)


def _skipped_dirs(root):
    """Project-relative directories the static rung must not format or analyze.

    Snapshot and vendored directories (`project.SNAPSHOT_DIRS`, the rule rung 3 uses) and nested work
    trees (a directory with its own `.git`). Git-ignored paths are not listed: StyLua already honours
    .gitignore, and the typechecker's diagnostics are filtered with `project.excluded` instead.
    """
    out = []
    root_abs = os.path.abspath(root)
    for base, dirs, _files in paths.walk(root_abs):
        keep = []
        for d in dirs:
            if d in (".git", "node_modules"):
                continue
            full = os.path.join(base, d)
            rel = _rel(root_abs, full)
            if project_mod.is_snapshot(rel + "/x") or os.path.exists(os.path.join(full, ".git")):
                out.append(rel)
            else:
                keep.append(d)
        dirs[:] = keep
    return sorted(out)


def _some(items, full, limit=5):
    """The first few of a list with the number left out; every one with `full`. A project of 200 files
    printed one line per file, 114 KB, and the agent read none of it."""
    if full or len(items) <= limit:
        return ", ".join(items)
    return "%s and %d more (--full lists them)" % (", ".join(items[:limit]), len(items) - limit)


def _rel(root, path):
    return os.path.relpath(path, root).replace("\\", "/")


# ------------------------------------------------------------- rung 1: static

def _git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, stdin=subprocess.DEVNULL,
                          text=True, encoding="utf-8", errors="replace", timeout=30)


def changed_files(root, base_ref="HEAD"):
    """Luau files changed since `base_ref` (default HEAD means the working tree), plus untracked.

    None when the change set cannot be known (no git, not a work tree, no commits yet); a `base_ref`
    that is not a commit raises RBF-ARG-001.
    """
    return _changed(root, base_ref)[0]


def _changed(root, base_ref="HEAD"):
    """(files or None, note): the changed Luau files, or None and why the full project is checked."""
    try:
        inside = _git(root, "rev-parse", "--is-inside-work-tree")
        if inside.returncode != 0:
            return None, ("changed-only requested but this is not a git work tree; the full project "
                          "was checked")
        # The ref is validated as a commit before it reaches `git diff`, and never as an option:
        # `--base-ref=--output=<file>` made git create that file.
        ref = _git(root, "rev-parse", "--verify", "--quiet", "--end-of-options", base_ref + "^{commit}")
        if ref.returncode != 0:
            if _git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}").returncode != 0:
                return None, ("changed-only requested but the repository has no commits yet; the full "
                              "project was checked")
            raise ForgeError("RBF-ARG-001", "--base-ref %r is not a commit in this repository" % base_ref,
                             hint="pass a branch, tag or commit, e.g. HEAD~1 or origin/main")
        # --relative: `git diff` names files from the repository top, so a project in a subfolder of
        # a repo joined those names onto its own root, found nothing, and skipped format/lint.
        # ls-files already answers relative to -C.
        done = _git(root, "diff", "--name-only", "--relative", "--diff-filter=ACMR", "--end-of-options",
                    base_ref)
        others = _git(root, "ls-files", "--others", "--exclude-standard")
    except (OSError, subprocess.SubprocessError):
        return None, "changed-only requested but git is unavailable; the full project was checked"
    if done.returncode != 0 or others.returncode != 0:
        return None, ("changed-only requested but git could not list the changes (%s); the full project "
                      "was checked" % (done.stderr or others.stderr).strip()[:200])
    names = [n.strip() for n in (done.stdout + "\n" + others.stdout).splitlines() if n.strip()]
    files = []
    for name in names:
        if name.endswith((".luau", ".lua")):
            path = os.path.join(root, name)
            if os.path.isfile(path):
                files.append(path)
    return sorted(set(files)), None



def _project_relative(path, root_abs):
    """Name an analyzer-reported file relative to the project root.

    Containment is a real path check (commonpath), not a string prefix, so `/proj2`
    never counts as being inside `/proj`. A different drive cannot be contained.
    Anything outside the root keeps the path the analyzer printed.
    """
    # luau-lsp names a file resolved through the sourcemap as `c:\...\X.luau [game/...]`: the
    # DataModel suffix is not part of the path, and the drive letter's case may differ from ours.
    path = re.sub(r"\s+\[[^\]]*\]\s*$", "", path)
    absolute = os.path.abspath(path)
    try:
        inside = (os.path.normcase(os.path.commonpath([absolute, root_abs]))
                  == os.path.normcase(root_abs))
    except ValueError:
        inside = False
    return (os.path.relpath(absolute, root_abs) if inside else path).replace("\\", "/")


def _summarize_diagnostics(blocking, code, defs, sourcemap, root="."):
    """Compact map of where the type errors are, so an agent fixes a root cause instead of 4,000 leaves.

    Returns lines: totals, the worst files, the worst message kinds. Pure formating over the parsed
    diagnostics - no second analyzer, no re-run.
    """
    files = {}
    kinds = {}
    root_abs = os.path.abspath(root)
    for loc, kind, msg in blocking:
        path = re.split(r"\(\d+,|:\d+:", loc)[0]
        # Roblox projects are full of same-named files (init.luau, Config.luau) at different depths,
        # so the grouping key is the whole project-relative path: `src/Server/init.luau` and
        # `tests/Server/init.luau` are two files, and a last-two-segments key merged them into one.
        rel = _project_relative(path, root_abs)
        files[rel] = files.get(rel, 0) + 1
        # The first sentence of a diagnostic is its kind; the rest is the specific type.
        head = msg.split(";")[0].split(":")[0][:60]
        kinds[(kind, head)] = kinds.get((kind, head), 0) + 1
    worst_files = sorted(files.items(), key=lambda kv: -kv[1])[:5]
    worst_kinds = sorted(kinds.items(), key=lambda kv: -kv[1])[:5]
    lines = [
        "%d blocking diagnostic(s) in %d file(s); analyzer exit %s; definitions %s; sourcemap %s"
        % (len(blocking), len(files), code, "present" if defs else "missing",
           "present" if sourcemap else "missing"),
        "  worst files: " + ", ".join("%s %d" % (n, c) for n, c in worst_files),
        "  worst kinds: " + ", ".join("%s %d" % (k[1] or k[0], c) for k, c in worst_kinds),
    ]
    return "\n".join(lines)


def rung_static(root, changed=None):
    """Format, lint and typecheck. Each tool is independent; absence is a skip.

    `changed` limits stylua/selene to the files in that list: a project with legacy formatting
    debt should not make every edit look like a regression, and passing the changed set must never
    be reported as the whole project being clean.
    """
    rung = {"id": "static", "name": "Rung 1 - format/lint/typecheck", "checks": []}
    sources = _sources(root)
    if not sources:
        # Three tool results over nothing (formatted, clean, then "no files provided") read like a
        # checked project; one line says what happened.
        rung["checks"].append({"id": "sources", "status": "skip",
                               "detail": "no Luau sources found in %s: nothing to format, lint or typecheck"
                                         % os.path.abspath(root)})
        return rung
    scoped = [p for p in (changed or []) if p.endswith((".luau", ".lua"))] if changed is not None else None
    if scoped:
        # Files named on the command line bypass StyLua's globs, so vendored and worktree copies are
        # dropped here, by the same rule rung 3 uses.
        rels = {p: _rel(root, p) for p in scoped}
        drop = project_mod.excluded(root, rels.values())
        scoped = [p for p in scoped if rels[p] not in drop]
    skipped_dirs = _skipped_dirs(root) if scoped is None else []
    skipped_note = ""
    if skipped_dirs:
        skipped_note = " (not checked: %s%s)" % (
            ", ".join(skipped_dirs[:6]),
            " and %d more" % (len(skipped_dirs) - 6) if len(skipped_dirs) > 6 else "")

    # Independent tools run side by side (the typechecker dominates); results keep this order.
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(_stylua_check, root, scoped, skipped_dirs, skipped_note),
                pool.submit(_selene_check, root, scoped, sources),
                pool.submit(_luau_lsp_check, root)]
        rung["checks"] = [job.result() for job in jobs]
    return rung


def _sources(root):
    """The project's own Luau files (absolute): vendored, snapshot, git-ignored and nested-worktree
    copies left out by the rule every rung uses."""
    kept, _skipped = project_mod.shipped_sources(root, _luau_files(root))
    return sorted(kept)


_NOTHING_CHANGED = "no changed Luau files: nothing to %s (changed-only - the rest of the project was not checked)"


# Files StyLua reads its style from; any of them means the project chose one.
_STYLE_CONFIGS = ("stylua.toml", ".stylua.toml", ".editorconfig")


def _stylua_check(root, scoped, skipped_dirs, skipped_note):
    if not shutil.which("stylua"):
        return {"id": "stylua", "status": "skip", "detail": STATIC_TOOLS["stylua"]}
    if scoped is not None and not scoped:
        return {"id": "stylua", "status": "pass", "detail": _NOTHING_CHANGED % "format"}
    if scoped is not None:
        argv = ["stylua", "--check"] + scoped
    else:
        # Passing any --glob replaces StyLua's defaults, so the two defaults come first.
        argv = ["stylua", "--check", "-g", "**/*.lua", "-g", "**/*.luau"]
        for d in skipped_dirs:
            # A folder name is literal: `[x]` or `{y}` unescaped is a glob pattern that never matches
            # the folder, so the copy inside it was formatted after all.
            argv += ["-g", "!%s/**" % re.sub(r"([\[\]{}*?])", r"[\1]", d)]
        argv.append(".")
    code, out = _run(argv, root)
    if code == 1 and not any(os.path.isfile(os.path.join(root, n)) for n in _STYLE_CONFIGS):
        # 1 is a difference, 2 is a file that does not parse. Without a config the difference is from
        # StyLua's own defaults, which this project never chose.
        return {"id": "stylua", "status": "warn",
                "detail": "%d file(s) differ from StyLua's defaults; the project has no stylua.toml, so this is "
                          "style, not a defect%s" % (len(re.findall(r"(?m)^Diff in ", out)), skipped_note)}
    return {"id": "stylua", "status": "pass" if code == 0 else ("fail" if code else "skip"),
            "detail": ("formatted" + skipped_note) if code == 0 else (out[:800] or "unknown")}


def _batches(names, limit=_ARGV_BUDGET):
    batch, size = [], 0
    for name in names:
        if batch and size + len(name) + 1 > limit:
            yield batch
            batch, size = [], 0
        batch.append(name)
        size += len(name) + 1
    if batch:
        yield batch


def _selene_check(root, scoped, sources):
    """Lint the same files the formatter and the typechecker cover.

    selene has no exclude flag and ignores .gitignore, so it is handed the project's files by name
    (in batches that fit a Windows command line) rather than a folder it would walk on its own.
    """
    if not shutil.which("selene"):
        return {"id": "selene", "status": "skip", "detail": STATIC_TOOLS["selene"]}
    if scoped is not None and not scoped:
        return {"id": "selene", "status": "pass", "detail": _NOTHING_CHANGED % "lint"}
    names = [_rel(root, p) for p in (scoped if scoped is not None else sources)]
    cfg = os.path.join(root, "selene.toml")
    generated = None
    if not os.path.isfile(cfg):
        # With no config selene parses as Lua 5.1 and rejects valid Luau (compound
        # assignment, `continue`, type annotations). Use the Roblox std.
        cfg = generated = _default_selene_config()
    try:
        results = [_run(["selene"] + batch + ["--config", cfg], root) for batch in _batches(names)]
    finally:
        if generated:
            try:
                os.remove(generated)
            except OSError:
                pass
    codes = [c for c, _out in results]
    code = None if None in codes else max(codes)
    out = "\n".join(o for c, o in results if c != 0) or results[-1][1]
    return {"id": "selene", "status": _lint_status(code, out),
            "detail": "clean" if code == 0 else (out[:800] or "unknown")}


def _sourcemap(root):
    """(path, generated, skip_reason) for the typechecker.

    Rojo regenerates the map from the project file on every run, into a temp file (the project's own
    sourcemap.json is never written): a sourcemap.json left on disk goes stale as soon as a module is
    added, and every require of it then reads as unknown. An existing sourcemap.json is used only when
    rojo is absent. A project file with no way to get a map skips the typecheck: every require would
    be unknown, and a clean project would fail on errors that are not in its code.
    """
    project_file = next((os.path.join(root, n) for n in
                         ("default.project.json", "default.project.jsonc", "rojo.json")
                         if os.path.isfile(os.path.join(root, n))), None)
    existing = os.path.join(root, "sourcemap.json")
    if project_file and shutil.which("rojo"):
        try:
            handle, candidate = tempfile.mkstemp(suffix=".sourcemap.json")
            os.close(handle)
        except OSError as exc:
            return None, False, "no sourcemap: cannot create a temp file (%s)" % exc
        code, out = _run(["rojo", "sourcemap", "--output", candidate, project_file], root, 90)
        try:
            size = os.path.getsize(candidate)
        except OSError:
            size = 0
        # An empty or failed sourcemap makes every require unknown again; use it only when rojo
        # actually produced one.
        if code == 0 and size > 2:
            return candidate, True, None
        try:
            os.remove(candidate)
        except OSError:
            pass
        return None, False, ("no sourcemap: rojo could not build one from %s - the project file is invalid "
                             "or unreadable (see the project-map check): %s"
                             % (os.path.basename(project_file), " ".join(out.split())[:240] or "no output"))
    if os.path.isfile(existing):
        return existing, False, None
    if project_file:
        return None, False, ("no sourcemap: rojo is not installed and there is no sourcemap.json, so every "
                             "require would read as unknown (rokit add rojo-rbx/rojo)")
    return None, False, None


def _requires_an_id(root, location):
    """Does the line a diagnostic points at require a module by its asset id?"""
    m = re.match(r"(.*?)(?: \[[^\]]*\])?(?:\((\d+),\d+\)|:(\d+):\d+)$", location)
    if not m:
        return False
    try:
        with open(os.path.join(root, m.group(1)), encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        line = text.splitlines()[int(m.group(2) or m.group(3)) - 1]
    except (OSError, IndexError):
        return False
    what = re.search(r"\brequire\s*\(?\s*(?:(\d)|([A-Za-z_]\w*)\s*\))", line)
    return what is not None and (what.group(1) is not None or re.search(  # a constant that holds the id
        r"(?m)^\s*local\s+%s\s*(?::\s*number\s*)?=\s*\d+\s*(?:--.*)?$" % what.group(2), text) is not None)


def _luau_lsp_check(root):
    # luau-lsp without Roblox definitions reports `game`/`Instance` as unknown
    # and produces pure noise, so it runs only when definitions resolve.
    from . import types as types_mod

    try:
        defs, defs_source = types_mod.discover(root)
    except ForgeError as exc:
        # RBFORGE_LUAU_DEFINITIONS names a missing or empty file: the typecheck is skipped with that
        # reason, the other tools still run.
        return {"id": "luau-lsp", "status": "skip", "detail": "%s (%s)" % (exc.message, exc.hint)}
    if defs is None:
        defs = os.environ.get("RBFORGE_LUAU_DEFINITIONS") or _find_definitions(root)
    if not shutil.which("luau-lsp"):
        return {"id": "luau-lsp", "status": "skip", "detail": STATIC_TOOLS["luau-lsp"]}
    if not defs:
        # discover() says why (a stale cached file is not the same fix as no file at all).
        return {"id": "luau-lsp", "status": "skip",
                "detail": defs_source or ("no Roblox type definitions: run `rbforge types fetch` (offline: "
                                          "set RBFORGE_LUAU_DEFINITIONS to a globalTypes.d.luau)")}
    sourcemap, generated_map, why = _sourcemap(root)
    if why:
        return {"id": "luau-lsp", "status": "skip", "detail": why}
    argv = ["luau-lsp", "analyze", "--platform=roblox", "--definitions=@roblox=%s" % defs,
            "--ignore=artifacts/**", "--ignore=backups/**", "--ignore=.git/**"]
    if sourcemap:
        argv.append("--sourcemap=%s" % sourcemap)
    if os.path.isfile(os.path.join(root, ".luaurc")):
        argv.append("--base-luaurc=%s" % os.path.join(root, ".luaurc"))
    try:
        code, out = _run(argv + [root], root)
    finally:
        if generated_map:
            try:
                os.remove(sourcemap)
            except OSError:
                pass
    # Exit status decides, never a word search: "0 errors" contains "error", and a crashed
    # typechecker (127, "terminated unexpectedly") prints no diagnostics at all. Diagnostics look
    # like `src/a.luau:12:5: TypeError: ...`, so their absence is checked structurally.
    # luau-lsp prints `path(line,col): Kind: message`; older releases used `path:line:col`.
    # It reports type errors and lint findings in the same stream - selene already owns lint, so
    # only TypeError/SyntaxError blocks the gate, and lint-only output is a warning.
    found = re.findall(
        r"^\s*(\S.*?(?:\(\d+,\d+\)|:\d+:\d+)): (\w+): (.*)$", out, re.M)
    # luau-lsp analyzes every file under the root, including vendored packages, git-ignored
    # folders and nested worktrees. Their diagnostics are not this project's defects (rung 3
    # already skips those files), so they are dropped here and counted in the detail.
    found, not_counted = _drop_excluded(found, root)
    note = (" (%d diagnostic(s) under vendored, snapshot, git-ignored or nested-worktree paths "
            "not counted)" % not_counted) if not_counted else ""
    # `lune run` provides @lune/ itself; the typechecker only knows it after `lune setup`.
    lune = [f for f in found if f[2].startswith("Unknown require") and re.search(r"@lune[/\\]", f[2])]
    if lune:
        found = [f for f in found if f not in lune]
        not_counted += len(lune)
        note += " (%d @lune/ require(s) of Lune scripts not typechecked)" % len(lune)
    # `require(1234567)` loads a published module: it runs, and the typechecker cannot follow it (rung 3 names it).
    by_id = [f for f in found if f[2].startswith("Unknown require: unsupported path") and _requires_an_id(root, f[0])]
    if by_id:
        found = [f for f in found if f not in by_id]
        not_counted += len(by_id)
        note += " (%d require(s) of an asset id not typechecked)" % len(by_id)
    # luau-lsp 1.71 on Windows cannot open files below a folder with letters outside ASCII, so every require there is
    # unknown to it. That says nothing about the project.
    unknown = [f for f in found if f[2].startswith("Unknown require")]
    if os.name == "nt" and not os.path.abspath(root).isascii() and (unknown or "path does not exist" in out):
        other = [f for f in found if f not in unknown and f[1] in ("TypeError", "SyntaxError")]
        return {"id": "luau-lsp", "status": "skip",
                "detail": "luau-lsp cannot follow requires below a folder whose name has letters outside ASCII (%s); "
                          "check a copy under a plain path%s" % (os.path.abspath(root), "" if not other else
                          ". It also reported %d other type error(s), which may follow from that: %s" % (
                              len(other), "; ".join("%s %s" % (f[0], f[2]) for f in other[:20])))}
    blocking = [(loc, kind, msg) for loc, kind, msg in found if kind in ("TypeError", "SyntaxError")]
    lint = [(loc, kind, msg) for loc, kind, msg in found if kind not in ("TypeError", "SyntaxError")]
    if code is None:
        status, detail = "skip", "typechecker could not run: " + out[:600]
    elif code not in (0, 1):
        # luau-lsp documents 0 = clean and 1 = findings. Anything else is the tool itself failing
        # (127 not found, crash, bad flag), and partial output must not downgrade that to a warn.
        status, detail = "fail", "typechecker exited %s (not a diagnostics result): %s" % (
            code, out[-400:])
    elif blocking:
        summary = _summarize_diagnostics(blocking, code, bool(defs), bool(sourcemap), root)
        status, detail = "fail", "%d type error(s): " % len(blocking) + "; ".join(
            "%s %s: %s" % (loc[-40:], kind, msg[:110]) for loc, kind, msg in blocking[:3]
        ) + note + "\n" + summary
    elif lint:
        status, detail = "warn", "%d lint finding(s), no type errors: %s" % (
            len(lint), "; ".join("%s %s: %s" % (loc[-30:], kind, msg[:90])
                                 for loc, kind, msg in lint[:3])) + note
    elif code == 0 or (code == 1 and not_counted):
        status, detail = "pass", "no type errors" + note
    else:
        # Non-zero with no readable diagnostics is a tool failure (crash, bad flag, killed process).
        status, detail = "fail", "luau-lsp exited %s without diagnostics: %s" % (code, out[:600])
    return {"id": "luau-lsp", "status": status, "detail": detail}


def _drop_excluded(found, root):
    """(kept, dropped_count): analyzer diagnostics minus those in files that are not the project."""
    root_abs = os.path.abspath(root)
    rels = {}
    for loc, _kind, _msg in found:
        path = re.split(r"\(\d+,|:\d+:", loc)[0]
        rel = _project_relative(path, root_abs)
        # Outside the root (definitions, a path elsewhere) stays counted: not ours to hide.
        outside = os.path.isabs(rel) or re.match(r"^[A-Za-z]:", rel) or rel.startswith("../")
        rels[loc] = None if outside else rel
    drop = project_mod.excluded(root_abs, {r for r in rels.values() if r})
    kept = [f for f in found if rels[f[0]] is None or rels[f[0]] not in drop]
    return kept, len(found) - len(kept)


def _lint_status(code, out):
    """Map a linter's exit status to a check status.

    selene exits 0 = clean, 1 = findings, anything else = the tool itself failed. A crash (127,
    "process terminated unexpectedly") used to be demoted to a warning, which let the whole gate
    report PASS on a linter that never ran.
    """
    if code is None:
        return "fail"  # found on PATH but could not execute: a broken install, not a skip
    if code == 0:
        return "pass"
    if code == 1:
        return "fail" if ("error[" in out or "error:" in out) else "warn"
    return "fail"


def _default_selene_config():
    """A minimal Roblox selene config for projects that ship none."""
    fd, path = tempfile.mkstemp(prefix="rbforge-selene-", suffix=".toml")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write('std = "roblox"\nexclude = ["Packages/**"]\n')
    return path


def _find_definitions(root):
    """Look where the toolchain conventionally caches globalTypes.d.luau."""
    candidates = [
        os.path.join(root, "globalTypes.d.luau"),
        os.path.join(root, "types", "globalTypes.d.luau"),
        os.path.join(os.path.expanduser("~"), ".cache", "roblox-agent", "globalTypes.d.luau"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "roblox-agent", "globalTypes.d.luau"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


# --------------------------------------------------------------- rung 2: unit

def rung_unit(root, budget=UNIT_BUDGET, full=False):
    """Run pure-Luau specs through Lune when the project has them."""
    rung = {"id": "unit", "name": "Rung 2 - headless unit tests", "checks": []}
    tests_dir = os.path.join(root, "tests")
    specs = []
    if os.path.isdir(tests_dir):
        # Lune runs `.lua` as well; a `.spec.lua` that was never run must not pass for a checked one.
        specs = [p for p in _luau_files(tests_dir) if os.path.basename(p).endswith((".spec.luau", ".spec.lua"))]
    lune_specs = [p for p in specs if not _needs_engine(p)]
    engine_specs = [_rel(root, p) for p in specs if p not in lune_specs]
    if not specs:
        # A project without specs is a state to report, not a missing tool: it must not hold every run
        # at `incomplete`.
        rung["checks"].append({"id": "lune", "status": "warn",
                               "detail": "no unit specs (tests/*.spec.luau): nothing was unit tested"})
    elif lune_specs and not shutil.which("lune"):
        rung["checks"].append({"id": "lune", "status": "skip",
                               "detail": "lune not installed (rokit add lune-org/lune); "
                                         "%d spec(s) unrun" % len(lune_specs)})
    elif lune_specs:
        started = time.monotonic()

        def one(spec):
            rel = _rel(root, spec)
            if time.monotonic() - started > budget:
                return {"id": "lune:" + rel, "status": "skip",
                        "detail": "not run: the unit rung's %d s budget was spent before this spec started"
                                  % budget}
            code, out = _run(["lune", "run", rel], root)
            return {"id": "lune:" + rel, "status": "pass" if code == 0 else "fail",
                    "detail": "ok" if code == 0 else out[-800:]}

        with ThreadPoolExecutor(max_workers=min(len(lune_specs), _WORKERS)) as pool:
            rung["checks"] = list(pool.map(one, lune_specs))
    if engine_specs:
        rung["checks"].append({"id": "engine-specs", "status": "warn",
                               "detail": "%d spec(s) need the Roblox engine and were not run here: %s. Run them in "
                                         "Studio or with an Open Cloud Luau execution task"
                                         % (len(engine_specs), _some(engine_specs, full))})
    return rung


def _needs_engine(path):
    """True for a spec that Lune cannot run: it uses Jest or TestEZ, or an engine global it neither
    declares nor gets from an @lune/ library."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            code = luau_text.masked(fh.read(), keep_strings=True)
    except OSError:
        return False
    if re.search(r"\bJestGlobals\b|\bTestEZ\b", code):
        return True
    if _LUNE_REQUIRE.search(code):
        return False
    # `local game = ...`, `game = ...` and `function(game)` all give the spec a value of its own.
    made = r"\blocal\s+(?:\w+\s*,\s*)*%s\b|(?<![\w.])%s\s*=(?!=)|\bfunction\b[^(\n]*\([^)]*\b%s\b"
    return any(not re.search(made % (name, name, name), code) for name in set(_ENGINE_GLOBAL.findall(code)))


# --------------------------------------------------------- rung 3: structural

def _anchor_leads(code, bare):
    """Lines that create a part and never set its Anchored, to either value: not through its variable, nor
    in a loop or a property table close by. `code` keeps the strings that `bare` blanks."""
    parts = [m for m in _NEW_PART.finditer(code) if "Instance" in bare[m.start():m.end()]]
    names = {m.group(1) for m in parts}
    lines = []
    for m in parts:
        name, rest = m.group(1), code[m.end():]
        if name:
            again = re.search(r"(?<![\w.])%s\s*(?::[^=\n]*)?=(?!=)" % re.escape(name), rest)
            mine = rest[:again.start()] if again else rest  # after that the name is another part
            if any(s.group(1) == name for s in _SETS_ANCHORED.finditer(mine)):
                continue
        if any(s.group(1) not in names for s in _SETS_ANCHORED.finditer(rest[:ANCHOR_WINDOW])):
            continue
        lines.append(code.count("\n", 0, m.start()) + 1)
    return lines


def _mapped_paths(root):
    """Every `$path` of the Rojo projects at the root, or None when there is no project file."""
    found, projects = [], sorted(n for n in os.listdir(root) if n.endswith(".project.json"))

    def walk(node):
        if isinstance(node, dict):
            target = node.get("$path")
            target = target.get("optional") if isinstance(target, dict) else target
            if isinstance(target, str):
                found.append(os.path.normpath(target).replace("\\", "/"))
            for key, value in node.items():
                if not key.startswith("$"):
                    walk(value)

    for name in projects:
        try:
            data = rojo_tree.load_json(os.path.join(root, name))
        except (OSError, ValueError):
            continue  # the project-map check reports it
        walk(data.get("tree") if isinstance(data, dict) else None)
    return found if projects else None


def rung_structure(root, full=False):
    """Offline source/DataModel sanity that needs no Roblox install."""
    rung = {"id": "structure", "name": "Rung 3 - offline structure audit", "checks": []}
    # Judge the path inside the project only: a project stored under a folder whose absolute path
    # merely contains "Packages" used to have every file dropped, and an empty audit read as a skip.
    files = [f for f in _luau_files(root)
             if not any(seg.endswith("Packages") for seg in _rel(root, f).split("/")[:-1])]
    # Recovery snapshots, vendored packages, git-ignored files and nested worktrees are copies, not
    # the project: the static rung leaves them out by the same rule (`project.excluded`), and warnings
    # about a three-month-old backup hide the ones about live code.
    files, snapshots = project_mod.shipped_sources(root, files)
    if snapshots:
        rung["checks"].append({"id": "snapshots", "status": "pass",
                               "detail": "%d files under snapshot, vendored, git-ignored or "
                                         "nested-worktree paths not audited" % len(snapshots)})
    if not files:
        # Not a reason to stop: a project can be all project.json + models, and
        # the $path audit below is exactly what catches that state.
        rung["checks"].append({"id": "sources", "status": "skip",
                               "detail": "no Luau sources on disk"})

    problems, untyped, loose, aliased, leads = [], [], [], [], []
    reviewed = {name: (why, []) for _rx, name, status, why in DANGEROUS if status == "warn"}
    mapped = _mapped_paths(root)
    rewrites_aliases = any(os.path.isfile(os.path.join(root, n)) for n in (".darklua.json", ".darklua.json5"))
    for path in files:
        where = _rel(root, path)
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            problems.append("%s: unreadable (%s)" % (where, exc))
            continue
        # A call is code: a comment or a string that names loadstring is not a backdoor, and failing
        # the gate on it taught agents to ignore the gate.
        bare = luau_text.masked(text)
        code = luau_text.masked(text, keep_strings=True)  # for the rules about a class or service name
        for pattern, name, status, why in DANGEROUS:
            m = pattern.search(bare)
            if m and status == "warn":
                reviewed[name][1].append("%s:%d" % (where, bare.count("\n", 0, m.start()) + 1))
            elif m:
                problems.append("%s: %s - %s" % (where, name, why))

        if not luau_text.type_mode(text):
            untyped.append(where)

        # Client code must never touch server-only services: LocalScripts and the client folders'
        # ModuleScripts alike.
        if project_mod.side(where) == "client" and "DataStoreService" in code:
            problems.append("%s: DataStoreService in a client script - "
                            "client has no authority and no access" % where)

        if project_mod.is_test(where):
            continue
        loose += ["%s:%d" % (where, line) for line in _anchor_leads(code, bare)]
        leads += [f for f in traps.scan_text(where, text) if f["severity"] == "high"]
        shipped = mapped is None or any(p == "." or where == p or where.startswith(p + "/") for p in mapped)
        if shipped and not rewrites_aliases:
            aliased += ["%s:%d (%s)" % (where, code.count("\n", 0, m.start()) + 1, m.group(1))
                        for m in _ALIAS_REQUIRE.finditer(code) if bare.startswith("require", m.start())]

    shown = problems if full else problems[:FAILS_SHOWN]
    for item in shown:
        rung["checks"].append({"id": "danger", "status": "fail", "detail": item})
    if len(problems) > len(shown):
        rung["checks"].append({"id": "danger", "status": "fail",
                               "detail": "%d more like these (--full lists them)" % (len(problems) - len(shown))})
    warnings = [
        ("strict", untyped, "%d file(s) have no --!strict / --!nonstrict header: %s"),
        ("anchor", loose, "%d part(s) are created without setting Anchored: %s. Right for a part that moves or is "
                          "welded; scenery falls"),
        ("require-alias", aliased, "%d require(s) by an alias: %s. The engine reference resolves ./ ../ @self/ and "
                                   "@game/ only, so an alias from .luaurc passes the typecheck and may fail in "
                                   "Roblox: use @game/ReplicatedStorage/... or a relative path, or rewrite "
                                   "aliases with darklua"),
    ] + [(name, hits, "%%d place(s): %%s - %s" % why) for name, (why, hits) in sorted(reviewed.items())]
    for name, hits, text in warnings:
        if hits:
            rung["checks"].append({"id": name, "status": "warn", "detail": text % (len(hits), _some(hits, full))})
    if leads:
        counts = {}
        for f in leads:
            counts[f["id"]] = counts.get(f["id"], 0) + 1
        first = leads[0]
        rung["checks"].append({
            "id": "traps", "status": "warn",
            "detail": "%d high-severity trap lead(s) (%s), first: %s:%d %s. `rbforge review <dir> --kind traps` "
                      "gives each one with its fix" % (
                          len(leads), ", ".join("%s x%d" % kv for kv in sorted(counts.items())),
                          first["file"], first["line"], first["why"])})

    # Every Rojo project at the root: a broken dev.project.json fails `rojo build` just as surely.
    for name in sorted(n for n in os.listdir(root) if n.endswith(".project.json")
                       and os.path.isfile(os.path.join(root, n))):
        missing, errors = _validate_project(os.path.join(root, name), root)
        problems = list(errors or [])
        if missing:
            problems.append("missing $path targets: " + ", ".join(missing))
        rung["checks"].append({
            "id": "project-map" if name == "default.project.json" else "project-map:" + name,
            "status": "fail" if problems else "pass",
            "detail": "; ".join(problems[:6]) if problems
                      else "%s is well formed and every $path exists" % name})

    if files:
        # Always state coverage: "no findings" over zero files is not a pass.
        rung["checks"].append({"id": "coverage", "status": "pass",
                               "detail": "%d Luau files audited" % len(files)})
    return rung


# File types a `$path` may name, checked with `rojo build` 7.7.1 and 7.8.0: scripts, models,
# JSON/text/data files (`.toml`, `.csv`, `.yml`, `.yaml` become modules or tables). `.md` and
# `.meta.json` are refused.
_ROJO_FILES = (".luau", ".lua", ".rbxm", ".rbxmx", ".json", ".jsonc", ".txt", ".toml", ".csv",
               ".yml", ".yaml")


def _validate_project(project_file, root):
    """Check a Rojo project's shape, not only that its $paths exist.

    A file like {"name": "has no tree"} used to pass: there were no $paths to miss. Rojo itself
    rejects it, so the gate must too. Returns (missing, errors).
    """
    try:
        data = rojo_tree.load_json(project_file)  # comments and trailing commas are fine, as for Rojo
    except OSError as exc:
        return None, ["unreadable (%s)" % exc]
    except ValueError as exc:
        return None, ["malformed JSON (%s)" % exc]
    if not isinstance(data, dict):
        return None, ["root is %s, expected an object" % type(data).__name__]

    # Checked against Rojo 7.7.1 and 7.8.0: `name` is optional (Rojo falls back to the folder
    # name), while an empty tree is rejected and a tree holding only `$className` builds fine. Only
    # diverge from Rojo where a real build showed the difference.
    name = data.get("name")
    if name is not None and not isinstance(name, str):
        return None, ["'name' must be a string when present"]
    tree = data.get("tree")
    if not isinstance(tree, dict):
        return None, ["missing a 'tree' object - Rojo has nothing to build"]
    if not tree:
        return None, ["'tree' is empty - Rojo rejects a project with no root instances"]

    missing, errors = [], []

    def walk(node, path):
        if not isinstance(node, dict):
            errors.append("%s: expected an object, found %s" % (".".join(path) or "tree",
                                                                type(node).__name__))
            return
        cls = node.get("$className")
        if cls is not None and not isinstance(cls, str):
            errors.append("%s: $className must be a string" % (".".join(path) or "tree"))
        target = node.get("$path")
        optional = False
        # Rojo also takes {"optional": "Packages"}: the path is synced when it exists and skipped
        # when it does not.
        if isinstance(target, dict) and set(target) == {"optional"} and isinstance(target["optional"], str):
            target, optional = target["optional"], True
        if target is not None:
            if not isinstance(target, str):
                errors.append("%s: $path must be a string or {\"optional\": \"...\"}" % (".".join(path) or "tree"))
            else:
                # The same folder mapped twice builds (Rojo 7.7.1 and 7.8.0), so it is not an error here either.
                full = os.path.join(root, target)
                if not os.path.exists(full):
                    if not optional:
                        missing.append(target)
                elif not os.path.isdir(full) and (target.endswith(".meta.json")
                                                  or not target.endswith(_ROJO_FILES)):
                    errors.append("%s: $path %r is not a script, model, data file or directory"
                                  % (".".join(path) or "tree", target))
        for key, value in node.items():
            if key.startswith("$"):
                continue
            walk(value, path + [key])

    walk(tree, [])
    return sorted(set(missing)), errors


# ----------------------------------------------------------------- aggregation

def run(root=".", scope=None, changed_only=False, base_ref="HEAD", full=False):
    """Run the ladder over a project. `scope` limits rungs; `changed_only` limits the linters; `full`
    lists every place of a warning instead of the first few."""
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        # A typo must not come back as "incomplete: no Luau sources" - that reads like a real audit.
        raise ForgeError("RBF-ARG-001", "project directory %s does not exist" % root,
                         hint="pass the project root: `rbforge check <dir>`")
    changed, git_note = _changed(root, base_ref) if changed_only else (None, None)
    rungs = [rung_static, rung_unit, rung_structure]
    if scope:
        rungs = [r for r in rungs if r.__name__.split("_", 1)[1] in scope]
    # The rungs are independent; they run side by side and report in ladder order.
    with ThreadPoolExecutor(max_workers=len(rungs) or 1) as pool:
        jobs = [pool.submit(fn, root, changed=changed) if fn is rung_static else pool.submit(fn, root, full=full)
                for fn in rungs]
        results = [job.result() for job in jobs]
    coverage = {
        "mode": "changed-only" if changed_only else "full",
        "base_ref": base_ref if changed_only else None,
        "changed_luau_files": len(changed) if changed is not None else None,
        "note": None,
    }
    if changed_only:
        coverage["note"] = (("lint/format limited to %d changed file(s) since %s; this is not a whole-project "
                             "audit" % (len(changed), base_ref)) if changed is not None else git_note)

    statuses = [c["status"] for r in results for c in r["checks"]]
    if "fail" in statuses:
        status = "fail"
    elif "skip" in statuses:
        status = "incomplete"
    else:
        status = "pass"

    counts = {k: statuses.count(k) for k in ("pass", "fail", "warn", "skip")}
    # Only a skip that names an install step is a missing tool; "no sources" or a spent budget is not.
    tool_missing = any(c["status"] == "skip" and ("rokit add" in c["detail"] or "types fetch" in c["detail"])
                       for r in results for c in r["checks"])
    trapped = any(c["id"] == "traps" for r in results for c in r["checks"])
    ran = " + ".join(r["id"] for r in results)
    if changed is not None:
        # Changed-only never claims the whole project is clean.
        ran += " (format/lint limited to %d changed file(s) - not a whole-project audit)" % len(changed)
    return {
        "root": root,
        "status": status,
        "counts": counts,
        "rungs_run": [r["id"] for r in results],
        "rungs": results,
        "coverage": coverage,
        "gate": {
            "pass": "No defect found by %s. %s" % (ran, (
                "Read the trap leads (the `traps` line) before Studio: this gate does not judge them."
                if trapped else "Studio work may start.")),
            "incomplete": "No defect found, but checks were skipped - do NOT "
                          "report this as verified. " + (
                              "Install the missing tool or state the gap when claiming work."
                              if tool_missing else
                              "State the gap (the SKIP lines) when claiming work."),
            "fail": "A defect was proven (%s). Fix it before opening Studio." % ran,
        }[status],
    }


def render(report):
    """One line per check, loudest first. Skips are visible, never silent."""
    order = {"fail": 0, "warn": 1, "skip": 2, "pass": 3}
    lines = ["rbforge check - %s" % report["root"], ""]
    for rung in report["rungs"]:
        lines.append(rung["name"])
        for check in sorted(rung["checks"], key=lambda c: order[c["status"]]):
            detail = check["detail"].replace("\n", "\n" + " " * 22)
            lines.append("  %-4s %-34s %s" % (check["status"].upper(),
                                              check["id"][:34], detail))
        lines.append("")
    note = (report.get("coverage") or {}).get("note")
    if note:
        lines.append("coverage: " + note)
    c = report["counts"]
    lines.append("%s - %d pass, %d fail, %d warn, %d skipped"
                 % (report["status"].upper(), c["pass"], c["fail"], c["warn"], c["skip"]))
    lines.append(report["gate"])
    return "\n".join(lines)

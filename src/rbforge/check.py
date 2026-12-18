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
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

from . import luau_text
from . import project as project_mod
from .errors import ForgeError

# Rung 1 tools: each absent one lowers coverage instead of failing the run.
STATIC_TOOLS = {
    "stylua": "formatter (rokit add JohnnyMorganz/StyLua)",
    "selene": "linter (rokit add Kampfkarren/selene)",
    "luau-lsp": "typechecker (rokit add JohnnyMorganz/luau-lsp)",
}

# Patterns that are almost always a defect in AI-written Luau.
DANGEROUS = [
    (re.compile(r"\bloadstring\s*\("), "loadstring", "fail",
     "loadstring is disabled in production and is a backdoor signature"),
    (re.compile(r"\bgetfenv\s*\(|\bsetfenv\s*\("), "fenv", "fail",
     "getfenv/setfenv break type checking and are sandbox escapes"),
    (re.compile(r"require\s*\(\s*\d+\s*\)"), "require-by-id", "fail",
     "require by numeric asset id cannot be typechecked or reviewed"),
]

UNANCHORED = re.compile(r"Instance\.new\s*\(\s*[\"'](Part|WedgePart|MeshPart|SpawnLocation|TrussPart)[\"']\s*\)")

# How far after an Instance.new to look for Anchored before treating it as loose.
ANCHOR_WINDOW = 600

# Unit specs run side by side; each keeps its own 180 s ceiling, and once the rung has spent this many
# seconds no new spec starts (the rest are reported as not run, so ten hung specs cost minutes, not half
# an hour).
UNIT_BUDGET = 600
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
    for base, dirs, files in os.walk(root):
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
    for base, dirs, _files in os.walk(root_abs):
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

def rung_unit(root, budget=UNIT_BUDGET):
    """Run pure-Luau specs through Lune when the project has them."""
    rung = {"id": "unit", "name": "Rung 2 - headless unit tests", "checks": []}
    tests_dir = os.path.join(root, "tests")
    specs = []
    if os.path.isdir(tests_dir):
        # Lune runs `.lua` as well; a `.spec.lua` that was never run must not pass for a checked one.
        specs = [p for p in _luau_files(tests_dir) if os.path.basename(p).endswith((".spec.luau", ".spec.lua"))]
    if not specs:
        # A project without specs is a state to report, not a missing tool: it must not hold every run
        # at `incomplete`.
        rung["checks"].append({"id": "lune", "status": "warn",
                               "detail": "no unit specs (tests/*.spec.luau): nothing was unit tested"})
    elif not shutil.which("lune"):
        rung["checks"].append({"id": "lune", "status": "skip",
                               "detail": "lune not installed (rokit add lune-org/lune); "
                                         "%d spec(s) unrun" % len(specs)})
    else:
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

        with ThreadPoolExecutor(max_workers=min(len(specs), _WORKERS)) as pool:
            rung["checks"] = list(pool.map(one, specs))
    return rung


# --------------------------------------------------------- rung 3: structural

def rung_structure(root):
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

    problems = []
    for path in files:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            problems.append("%s: unreadable (%s)" % (_rel(root, path), exc))
            continue
        where = _rel(root, path)
        # A call is code: a comment or a string that names loadstring is not a backdoor, and failing
        # the gate on it taught agents to ignore the gate.
        code = luau_text.code_only(text)
        for pattern, name, _, why in DANGEROUS:
            if pattern.search(code):
                problems.append("%s: %s - %s" % (where, name, why))

        if not luau_text.type_mode(text):
            rung["checks"].append({"id": "strict:" + where, "status": "warn",
                                   "detail": "no --!strict / --!nonstrict header"})

        # Client code must never touch server-only services: LocalScripts and the client folders'
        # ModuleScripts alike.
        if project_mod.side(where) == "client":
            # The service name is a string literal in real code, so strings stay; comments go.
            if "DataStoreService" in luau_text.code_only(text, keep_strings=True):
                problems.append("%s: DataStoreService in a client script - "
                                "client has no authority and no access" % where)

        for match in UNANCHORED.finditer(text):
            window = text[match.end():match.end() + ANCHOR_WINDOW]
            if "Anchored = true" not in window and "Anchored=true" not in window:
                line = text.count("\n", 0, match.start()) + 1
                rung["checks"].append({
                    "id": "anchor:%s:%d" % (where, line), "status": "warn",
                    "detail": "Instance.new(\"%s\") nearby has no Anchored = true; "
                              "static geometry will fall" % match.group(1)})

    for item in problems:
        rung["checks"].append({"id": "danger", "status": "fail", "detail": item})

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
        with open(project_file, "r", encoding="utf-8") as fh:
            data = json.load(fh)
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

def run(root=".", scope=None, changed_only=False, base_ref="HEAD"):
    """Run the ladder over a project. `scope` limits rungs; `changed_only` limits the linters."""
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
        jobs = [pool.submit(fn, root, changed=changed) if fn is rung_static else pool.submit(fn, root)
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
            "pass": "Clean: %s. Studio work may start." % ran,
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

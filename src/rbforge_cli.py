#!/usr/bin/env python3
"""rbforge CLI - every MCP tool has a CLI equivalent here.

Exit codes: 0 ok, 1 generic, 2 validation, 3 not-found, 4 dependency, 5 refused.
All output is JSON (machine-readable by default).
"""
import argparse
import json
import re
import sys
import time

import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rbforge.errors import ForgeError, ExitCode
from rbforge.planning import GENRE_CHOICES as GENRES

# Agent shells cut a foreground command at about ten minutes; a run that may outlast that should detach.
SHELL_LIMIT_SECONDS = 540


def _emit(obj):
    """JSON on stdout: indented for a person at a terminal, compact when a program reads it."""
    try:
        tty = sys.stdout.isatty()
    except (AttributeError, ValueError):
        tty = False
    if tty:
        print(json.dumps(obj, indent=2, default=str))
    else:
        print(json.dumps(obj, separators=(",", ":"), default=str))


def _fail(exc, cmd=None):
    payload = exc.to_dict()
    if exc.code.startswith("RBF-ARG"):
        # A usage error carries what to change (`fix`) and the one command to run next (`next`):
        # the working call when the hint is one, else the help of the command that was used.
        hint = exc.hint or ""
        payload["fix"] = hint or "see the command's help"
        payload["next"] = hint if hint.startswith("rbforge ") else (
            "rbforge %s --help" % cmd if cmd else "rbforge --help")
    _emit(payload)
    return exc.exit_code


def _utf8_output():
    """Print UTF-8 whatever the console code page: a path outside cp1252 (a Cyrillic user name)
    used to raise UnicodeEncodeError from `print` and turn a finished check into a traceback."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


_LUAU_NAME = re.compile(r"^[A-Za-z0-9_]{1,100}$")


def _luau_list(text):
    """`QaSlot,Stage` -> `{"QaSlot","Stage"}` for a probe parameter; names only, so nothing to escape."""
    items = [x.strip() for x in text.split(",") if x.strip()]
    for x in items:
        if not _LUAU_NAME.match(x):
            raise ForgeError("RBF-ARG-002", "%r is not an attribute name (letters, digits, _)" % x)
    return "{%s}" % ",".join('"%s"' % x for x in items)


class _Parser(argparse.ArgumentParser):
    """argparse, but a bad command line is the same JSON error object every other failure is.

    The stock parser prints usage to stderr and exits 2 with nothing on stdout, so a caller that
    parses stdout got an empty string. The message names what was wrong; the hint is the usage line
    of the command that was being parsed and where its full help is.
    """

    def error(self, message):
        owner = self
        if self.prog == "rbforge" and _NAMED.get("cmd") in _COMMANDS:
            # argparse reports a subcommand's unknown option from the top-level parser; the usage and
            # the next step still belong to the subcommand that was named.
            owner = _COMMANDS[_NAMED["cmd"]]
        usage = " ".join(owner.format_usage().split()[1:])
        hint = "usage: %s  (all options: %s --help)" % (usage, owner.prog)
        payload = ForgeError("RBF-ARG-001", message, hint=hint).to_dict()
        # `fix` says what to change, `next` is the one command to run now: the help of the command
        # that was being parsed, or of the closest real command when the command itself was wrong.
        payload["fix"] = hint
        payload["next"] = "%s --help" % owner._next_target(message)
        _emit(payload)
        raise SystemExit(ExitCode.VALIDATION)

    def _next_target(self, message):
        if self.prog != "rbforge":
            return self.prog  # a subcommand's own parser: `rbforge doctor`
        import difflib
        m = re.search(r"invalid choice: '([^']*)'", message)
        guess = difflib.get_close_matches(m.group(1), sorted(_COMMANDS), n=1, cutoff=0.6) if m else []
        return "rbforge %s" % guess[0] if guess else "rbforge"  # nothing close: the command list


_COMMANDS = {}  # filled by build_parser: subcommand name -> its parser
_NAMED = {}     # set by main: the subcommand the command line names, for a usage error's next step


def build_parser():
    parser = _Parser(prog="rbforge",
                     description="RobloxForge - AI-operable Roblox development workbench",
                     epilog="start: doctor --no-probe --json -> plan \"<request>\" -> new <dir> (or audit <dir> "
                            "for an existing game) -> check <dir> --json -> push, servertest, capture in Studio")
    from rbforge import __version__
    parser.add_argument("--version", action="version", version="rbforge %s" % __version__)
    sub = parser.add_subparsers(dest="cmd", parser_class=_Parser)

    p_doc = sub.add_parser("doctor", help="full health report")
    p_doc.add_argument("--no-probe", action="store_true", help="skip live MCP handshake")
    p_doc.add_argument("--json", action="store_true",
                       help="the whole report as JSON, with a `failures` list (check, file, cause, fix)")
    p_doc.add_argument("--vision", choices=["yes", "no"], default=None,
                       help="declare whether the host model can inspect images")

    sub.add_parser("capabilities", help="honest capability matrix")

    p_docs = sub.add_parser("docs", help="creator-docs knowledge cache")
    p_docs.add_argument("action", choices=["status", "update", "search", "read"])
    p_docs.add_argument("query", nargs="?", help="a search query; for read, a path or URL from search")
    p_docs.add_argument("--limit", type=int, help="search: how many results (default 8)")
    p_docs.add_argument("--around", metavar="TEXT",
                        help="read: start at this member's declaration on a reference page, else around this text")
    p_docs.add_argument("--max-chars", type=int, metavar="N", help="read: characters to return (default 8000)")
    p_docs.add_argument("--offset", type=int, metavar="N", help="read: start here (next_offset of the last read)")

    p_tools = sub.add_parser("tools", help="optional Luau toolchain status")
    p_tools.add_argument("action", nargs="?", default="status", choices=["status"])

    p_opt = sub.add_parser("optimize", help="which optimization levels this project has earned")
    p_opt.add_argument("--root", default=".", help="project directory to scan")
    p_opt.add_argument("--premise", default="", help="one line describing the game")
    p_opt.add_argument("--text", action="store_true", help="human-readable instead of JSON")

    p_types = sub.add_parser("types", help="Roblox type definitions for the luau-lsp typecheck")
    p_types.add_argument("action", nargs="?", default="status", choices=["status", "fetch"])
    p_types.add_argument("--force", action="store_true", help="re-download even when cached")

    p_assets = sub.add_parser("assets", help="Blender/add-on detection and mesh export validation")
    p_assets.add_argument("action", nargs="?", default="status", choices=["status", "check"])
    p_assets.add_argument("path", nargs="?", help="export to check (.glb/.gltf/.fbx/.obj)")
    p_assets.add_argument("--require-uv", action="store_true",
                          help="fail (exit 2) when a GLB mesh has no UVs; without it they are only reported")
    p_map = sub.add_parser("map", help="optional external map prover (SyphoDev roblox-map)")
    p_map.add_argument("action", nargs="?", default="status", choices=["status", "prove"])
    p_map.add_argument("spec", nargs="?", help="spec name in its specs/ folder, or a path to a .json")
    p_map.add_argument("--out", help="where to write the JSON report")
    p_map.add_argument("--res", type=float, help="surface sampling resolution in studs (upstream default 4)")

    p_check = sub.add_parser("check", help="offline verification gate (run before Studio)")
    # Both `rbforge check .` and `rbforge check --root .` are documented; accept either.
    p_check.add_argument("path", nargs="?", help="project directory (same as --root)")
    p_check.add_argument("--root", default=None, help="project directory to check")
    p_check.add_argument("--scope", nargs="+", choices=["static", "unit", "structure"],
                         help="limit which rungs run")
    p_check.add_argument("--changed-only", action="store_true",
                         help="limit format/lint to files changed in git (never claims the project is clean)")
    p_check.add_argument("--base-ref", default="HEAD",
                         help="with --changed-only: diff against this commit (default HEAD = working tree)")
    p_check.add_argument("--full", action="store_true",
                         help="list every place behind a warning (default: the first few and a count)")
    p_check.add_argument("--json", action="store_true", help="machine-readable report")

    p_agents = sub.add_parser("agent", help="agent MCP wiring + skills")
    p_agents.add_argument("action", choices=["status", "connect", "disconnect"])
    p_agents.add_argument("name", nargs="?", help="hermes|claude|codex|grok|kimi (or 'all')")

    p_scaf = sub.add_parser("scaffold", help="create a project from a genre template")
    p_scaf.add_argument("path")
    p_scaf.add_argument("--genre", default="generic",
                        choices=GENRES)

    p_new = sub.add_parser("new", help="scaffold + slice plan + next steps in one go")
    p_new.add_argument("path")
    p_new.add_argument("--genre", choices=GENRES, help="default: read from the premise, else generic")
    p_new.add_argument("--premise", default="", help="one sentence: what the game is")

    p_plan = sub.add_parser("plan", help="what to build first: a game's first slice, or the guides for one change")
    p_plan.add_argument("words", nargs="+", metavar="request",
                        help='plain words ("a horror game in a mall", "add a leaderboard"), or a genre and a quoted '
                             f'premise; genres: {", ".join(GENRES)}')
    p_plan.add_argument("--change", action="store_true",
                        help="this is one change to a game that exists, whatever the words look like")

    p_audit = sub.add_parser("audit", help="ranked health report for an existing project: what to fix first")
    p_audit.add_argument("path", nargs="?", default=".")
    p_audit.add_argument("--json", action="store_true", help="machine-readable report")

    p_rev = sub.add_parser("review", help="static architecture/security review")
    p_rev.add_argument("target", nargs="?", default=None, help="project root (same as --path)")
    p_rev.add_argument("--path", default=".")
    p_rev.add_argument("--live", action="store_true", help="review the live Studio place")
    p_rev.add_argument("--kind", default="both", choices=["both", "architecture", "security", "traps", "all"],
                       help="traps = engine-trap lint (Luau that compiles but breaks in Roblox); all = everything")

    p_probe = sub.add_parser("probe", help="ready-made Luau diagnostics for execute_luau (list, or render one)")
    p_probe.add_argument("name", nargs="?", help="probe name; omit to list")
    p_probe.add_argument("--set", action="append", default=[], metavar="KEY=LUAU",
                         help='override a parameter with a Luau expression, e.g. --set pattern=\"Door\"')
    p_probe.add_argument("--json", action="store_true", help="emit JSON instead of raw code")
    p_probe.add_argument("--full", action="store_true",
                         help="list: every probe with its parameters and full purpose (default: brief)")
    p_probe.add_argument("--run", action="store_true", help="run it in Studio now (official MCP) and print the result")
    p_probe.add_argument("--dm", choices=["Edit", "Client", "Server"],
                         help="datamodel for --run (default: the probe's own; one that runs anywhere takes Edit, and "
                              "during a playtest the running game: Server or Client, named on stderr)")
    p_probe.add_argument("--studio", help="Studio id for --run (auto when one Studio is open)")

    p_push = sub.add_parser("push", help="set Studio script sources from disk via the official MCP, checksum-verified")
    p_push.add_argument("paths", nargs="+", help="source files mapped by the Rojo project, or ALL")
    p_push.add_argument("--project", default="default.project.json")
    p_push.add_argument("--studio")
    p_push.add_argument("--force", action="store_true",
                        help="overwrite scripts edited in Studio since the last push (backed up first)")

    p_exec = sub.add_parser("exec", help="run a Luau file in Studio (official MCP) and print what it returns; "
                                         "print() output goes to Studio's console, not here - end the file "
                                         "with `return <value>`")
    p_exec.add_argument("file")
    p_exec.add_argument("--dm", default="Edit", choices=["Edit", "Client", "Server"])
    p_exec.add_argument("--studio")
    p_exec.add_argument("--shared", action="store_true",
                        help="run inside the running game (Play), sharing its module cache, so require() "
                             "returns the game's own module state; --dm Server (default) or Client")
    p_exec.add_argument("--timeout", type=int, default=None,
                        help="seconds before the code is stopped: default 300, at most 900 (Studio's limit for one "
                             "call); with --shared default 60, no upper limit")

    p_cap = sub.add_parser("capture", help="capture named views of the Studio viewport to files: brings Studio "
                                           "forward, places the camera, waits, captures, flags blank frames")
    p_cap.add_argument("--views", required=True,
                       help='JSON: [{"name": "spawn", "position": [x, y, z], "look": [x, y, z]}, ...]')
    p_cap.add_argument("--out", default="captures", help="folder for <name>.jpg (default ./captures)")
    p_cap.add_argument("--settle", type=float, default=2.5, help="seconds between placing the camera and "
                                                                  "capturing (default 2.5; LOD seams otherwise)")
    p_cap.add_argument("--quality", type=int, default=21,
                       help="render quality forced for the batch and restored after (1-21; 0 leaves it alone)")
    p_cap.add_argument("--no-front", action="store_true", help="do not bring Studio's window forward")
    p_cap.add_argument("--studio")

    p_save = sub.add_parser("save", help="save_place behind save-check: refused while a test slot, a stage "
                                         "marker or a playtest is in the place")
    p_save.add_argument("--attrs", help="comma list of test attribute names (default QaSlot)")
    p_save.add_argument("--prefixes", help="comma list of attribute prefixes (default Stage,Debug,Forge)")
    p_save.add_argument("--override", metavar="REASON", help="save anyway; the reason is recorded in the output")
    p_save.add_argument("--notes", help="version notes for a cloud place")
    p_save.add_argument("--studio")

    p_tpl = sub.add_parser("templates", help="copyable kits (qa-minimal, dev-bridge, balance, scale-yard, movement-guard): "
                                             "list, or copy one into a project")
    p_tpl.add_argument("name", nargs="?", help="kit name; omit to list")
    p_tpl.add_argument("--to", default=".", help="project folder to copy into (default: current)")
    p_tpl.add_argument("--force", action="store_true", help="overwrite files that already exist")

    p_tel = sub.add_parser("telemetry", help="playtest TELEMETRY console lines to CSV")
    p_tel.add_argument("file", nargs="?", help="console dump or log file; omit with --live")
    p_tel.add_argument("--live", action="store_true", help="read Studio's console through the MCP")
    p_tel.add_argument("--out", help="CSV path (default: CSV on stdout)")
    p_tel.add_argument("--prefix", default="TELEMETRY", help="line marker before the JSON (default TELEMETRY)")
    p_tel.add_argument("--studio")

    p_st = sub.add_parser("servertest", help="run a test as a temporary server Script in Play (shares module cache)")
    p_st.add_argument("file", nargs="?")
    p_st.add_argument("attr", nargs="?",
                      help="attribute the test sets to 'PASS ...' or 'FAIL ...' on workspace or its own Script "
                           "(default RbforgeTest)")
    p_st.add_argument("--timeout", type=int, default=120)
    p_st.add_argument("--studio")
    p_st.add_argument("--dm", default="Server", choices=["Server", "Client"],
                      help="Client runs the test as a LocalScript in the local player's PlayerScripts")
    p_st.add_argument("--ready", help="wait for <instance path>.<Attribute>=<value> before the test starts")
    p_st.add_argument("--grace", type=float, default=0.0,
                      help="seconds to wait after the result before destroying the test Script "
                           "(destroying it kills the threads it started)")
    p_st.add_argument("--keep", action="store_true", help="leave the test Script in place (stopping Play discards it)")
    p_st.add_argument("--suite", help="JSON manifest of suites; exit code is the number of failed suites")
    p_st.add_argument("--only", metavar="NAME[,NAME]",
                      help="with --suite: run only these suites (by name, file name, or file name without "
                           "its .server.luau/.client.luau suffix)")
    p_st.add_argument("--repeat", type=int, default=None,
                      help="run the test (or the whole --suite) N times; exit 0 only for N passes in a row")
    p_st.add_argument("--restart", action="store_true",
                      help="with --repeat: a fresh Play session before every run (starts Play from Edit)")
    p_st.add_argument("--keep-going", action="store_true",
                      help="with --repeat: run all N even after a failure (default: stop and leave Play running)")
    p_st.add_argument("--play-timeout", type=float, default=90.0,
                      help="seconds to wait for Play to stop or start with --restart (default 90)")
    p_st.add_argument("--no-record", action="store_true",
                      help="do not append this run to the project's run ledger (`rbforge runs`)")
    p_st.add_argument("--sessions", type=int, default=None,
                      help="release proof: N runs, each in a fresh Play session (= --repeat N --restart); "
                           "a save written in run 1 must load in run 2")
    p_st.add_argument("--detach", action="store_true",
                      help="run in the background and return a job id at once; follow it with "
                           "`rbforge runs --job ID [--wait]`. Other live rbforge commands refuse until it ends")

    p_ev = sub.add_parser("evidence", help="ask Studio for the console, a screenshot and optionally a test result, "
                                           "and record them for a receipt; exit 0 when all of it was observed clean")
    p_ev.add_argument("--test", nargs="+", metavar=("FILE", "ATTR"),
                      help="test file to run as a server Script in Play, and its result attribute "
                           "(default RbforgeTest)")
    p_ev.add_argument("--project", help="what the evidence belongs to; the receipt must name the same")
    p_ev.add_argument("--scenario", help="which scenario it shows; the receipt must name the same")
    p_ev.add_argument("--revision", help="which source revision it shows; the receipt must name the same")
    p_ev.add_argument("--untested", action="append", metavar="TEXT", help="what this run did not cover (repeatable)")
    p_ev.add_argument("--no-capture", action="store_true", help="do not take a screenshot")
    p_ev.add_argument("--studio")

    p_rec = sub.add_parser("receipt", help="write a verification receipt from recorded evidence; exit 0 verified "
                                           "playtest, 2 the test or the console had errors, 4 not proven")
    p_rec.add_argument("task", help="what was built or fixed")
    p_rec.add_argument("--observation", metavar="ID", help="the observation_id `rbforge evidence` returned; "
                                                           "without one the receipt is only your word")
    p_rec.add_argument("--inspected", metavar="SHA256",
                       help="sha256 of the image you looked at, from the same observation")
    p_rec.add_argument("--project")
    p_rec.add_argument("--scenario")
    p_rec.add_argument("--revision")
    p_rec.add_argument("--studio")
    p_rec.add_argument("--claim", action="append", metavar="TEXT",
                       help="something you say you checked; recorded as a claim, never as proof (repeatable)")
    p_rec.add_argument("--limitation", action="append", metavar="TEXT", help="a known gap to record (repeatable)")

    p_runs = sub.add_parser("runs", help="live test history for a project: pass rate and streaks per test")
    p_runs.add_argument("--job", help="a detached run: running / done / died, its progress and its report")
    p_runs.add_argument("--wait", action="store_true",
                        help="with --job: block until it ends or --wait-timeout passes (exit 124 = still running)")
    p_runs.add_argument("--wait-timeout", type=float, default=540.0,
                        help="seconds --wait blocks at most (default 540, under a 10-minute tool call)")
    p_runs.add_argument("--jobs", action="store_true", help="list recent detached runs")
    p_runs.add_argument("--root", default=".", help="project directory (default: the current one)")
    p_runs.add_argument("--test", help="only tests whose name contains this")
    p_runs.add_argument("--last", type=int, help="only each test's N newest runs")
    p_runs.add_argument("--text", action="store_true", help="a table instead of JSON")

    p_proj = sub.add_parser("project", help="analyze an existing project layout")
    p_proj.add_argument("path", nargs="?", default=".")

    sub.add_parser("plugins", help="detected Studio plugins and their free alternatives")

    p_skills = sub.add_parser("skills", help="install/update RobloxForge skills into agents")
    p_skills.add_argument("action", choices=["status", "install", "update", "remove"])
    p_skills.add_argument("name", nargs="?", help="hermes|claude|codex|grok|kimi or all")
    p_skills.add_argument("--full-set", action="store_true",
                          help="install/update: also install the 24 specialists as separate skills "
                               "(default: one router skill that carries them as on-demand files)")
    p_skills.add_argument("--full", action="store_true",
                          help="status: every skill in every root (default: a bounded summary)")

    _COMMANDS.update(sub.choices)
    return parser


def main(argv=None):
    _utf8_output()
    parser = build_parser()
    raw = list(sys.argv[1:] if argv is None else argv)
    _NAMED["cmd"] = next((a for a in raw if not a.startswith("-")), None)
    if "--json" in raw:  # agents pass --json to every forge; drop it where the command's output is JSON already
        name = next((a for a in raw if not a.startswith("-")), None)
        sub = next((a.choices.get(name) for a in parser._actions if isinstance(a, argparse._SubParsersAction)), None)
        if sub is not None and "--json" not in sub._option_string_actions:
            raw = [a for a in raw if a != "--json"]
    args = parser.parse_args(raw)
    args.raw_argv = raw  # `servertest --detach` re-runs exactly this command in the background
    if not args.cmd:
        parser.print_help()
        return ExitCode.OK

    try:
        return _dispatch(args)
    except ForgeError as exc:
        return _fail(exc, args.cmd)
    except OSError as exc:
        # Backstop for a file the caller named: every failure is JSON with a code, never a traceback.
        return _fail(ForgeError("RBF-ARG-001", "%s: %s" % (type(exc).__name__, exc),
                                hint="check the path you passed"), args.cmd)
    except KeyboardInterrupt:
        return 130
    except Exception as exc:  # noqa: BLE001 - a bug in the forge, reported in the same shape
        import traceback
        frames = traceback.format_exc().strip().splitlines()
        return _fail(ForgeError("RBF-INTERNAL-001", "%s: %s" % (type(exc).__name__, exc),
                                hint="this is a RobloxForge bug, not your input: report it with this output",
                                command=args.cmd, traceback=frames[-12:]))


def _dispatch(args):
    from rbforge import agents, capabilities, doctor, docs as docs_mod, skills, tooling

    if args.cmd == "doctor":
        report = doctor.collect(probe=not args.no_probe,
                                host_vision={"yes": True, "no": False}.get(args.vision))
        if args.json:
            _emit(report)
        else:
            print(doctor.render(report))
        # An absent Studio or tool is a reported state. Only a broken install of the forge itself fails.
        return ExitCode.DEPENDENCY if report["failures"] else ExitCode.OK

    if args.cmd == "capabilities":
        _emit(capabilities.compute(host_vision=None))
        return ExitCode.OK

    if args.cmd == "docs":
        takes = {"search": ("limit",), "read": ("around", "max_chars", "offset")}
        for name in ("limit", "around", "max_chars", "offset"):
            if getattr(args, name) is not None and name not in takes.get(args.action, ()):
                raise ForgeError("RBF-ARG-001", "docs %s does not take --%s" % (args.action, name.replace("_", "-")),
                                 hint='rbforge docs search "Humanoid" --limit 20, then '
                                      "rbforge docs read <path> --max-chars 50000 --offset 0")
        if args.action == "status":
            _emit(docs_mod.freshness())
        elif args.action == "update":
            _emit(docs_mod.ensure(refresh=True))
        elif args.action == "search":
            if not args.query:
                raise ForgeError("RBF-ARG-001", "docs search needs a query",
                                 hint='rbforge docs search "TweenService:Create"')
            _emit(docs_mod.search(args.query, limit=8 if args.limit is None else args.limit))
        elif args.action == "read":
            if not args.query:
                raise ForgeError("RBF-ARG-001", "docs read needs a path",
                                 hint="use a path returned by docs search")
            _emit(docs_mod.read(args.query, max_chars=8000 if args.max_chars is None else args.max_chars,
                                around=args.around, offset=args.offset))
        return ExitCode.OK

    if args.cmd == "evidence":
        from rbforge import verification

        test = args.test or []
        if len(test) > 2:
            raise ForgeError("RBF-ARG-001", "--test takes a file and one attribute name",
                             hint="rbforge evidence --test tests/live/smoke.server.luau RbforgeTest")
        out = verification.collect_evidence(
            studio_id=args.studio, test_path=test[0] if test else None,
            test_attr=test[1] if len(test) == 2 else "RbforgeTest", untested=args.untested,
            project=args.project, scenario=args.scenario, revision=args.revision,
            capture_screenshot=not args.no_capture)
        images = verification.usable_images(out)
        # The receipt has to repeat what the observation was recorded for, so the command is spelled out.
        same = "".join(" --%s %s" % (key, json.dumps(getattr(args, key), ensure_ascii=False))
                       for key in ("project", "scenario", "revision") if getattr(args, key))
        out["next"] = "%srbforge receipt \"<task>\" --observation %s%s%s" % (
            "look at %s, then " % images[0]["artifact"] if images else "", out["observation_id"], same,
            " --inspected %s" % images[0]["sha256"] if images else "")
        _emit(out)
        clean = all(t["passed"] for t in out["tests"]) and out["console_status"] == "ok"
        return ExitCode.OK if clean and (images or args.no_capture) else ExitCode.GENERIC

    if args.cmd == "receipt":
        from rbforge import verification

        rec = verification.receipt(
            args.task, checks=args.claim, observation_id=args.observation, inspected_sha256=args.inspected,
            limitations=args.limitation, project=args.project, scenario=args.scenario, revision=args.revision,
            studio_id=args.studio)
        _emit(rec)
        # The same three answers as `check`: proven, a proven defect, nothing proven.
        return {"verified_playtest": ExitCode.OK, "playtested_with_errors": ExitCode.VALIDATION}.get(
            rec["verification_level"], ExitCode.DEPENDENCY)

    if args.cmd == "tools":
        _emit(tooling.status())
        return ExitCode.OK

    if args.cmd == "optimize":
        from rbforge import optimize as opt_mod

        prof = opt_mod.profile(args.root, args.premise)
        _emit(prof if not args.text else {"text": opt_mod.render(prof)})
        return ExitCode.OK

    if args.cmd == "assets":
        from rbforge import assets

        if args.action == "check":
            if not args.path:
                raise ForgeError("RBF-ARG-001", "assets check needs an export path",
                                 hint="rbforge assets check model.glb   (.glb, .gltf, .fbx or .obj)")
            report = assets.inspect_export(args.path, require_uv=args.require_uv)
            if report.get("status") == assets.STATUS_INVALID and "format" not in report:
                raise ForgeError("RBF-ARG-002", "%s: %s" % (report.get("error"), args.path),
                                 hint="rbforge assets check model.glb   (.glb, .gltf, .fbx or .obj)")
            _emit(report)
            status = report.get("status")
            if status == assets.STATUS_INVALID:
                return ExitCode.VALIDATION   # malformed or wrong type: the file is the problem
            if status == assets.STATUS_NO_UV:
                return ExitCode.VALIDATION   # asked for UVs, and a mesh has none
            if status == assets.STATUS_OVER:
                return ExitCode.VALIDATION   # measured, and over Roblox's per-mesh cap
            if status == assets.STATUS_UNVERIFIED:
                return ExitCode.DEPENDENCY   # recognised but nothing was proven: cannot pass a gate
            return ExitCode.OK
        _emit(assets.status())
        return ExitCode.OK

    if args.cmd == "map":
        from rbforge import mapkit

        if args.action == "prove":
            if not args.spec:
                raise ForgeError("RBF-ARG-001", "map prove needs a spec",
                                 hint="rbforge map prove <name|path.json> [--out report.json]")
            report = mapkit.prove(args.spec, out_path=args.out, res=args.res)
            if not report.get("ok") and not report.get("report"):  # it did not run: the CLI's error envelope
                no_spec = str(report.get("reason")).startswith("no such spec")
                code = "RBF-ARG-002" if no_spec else "RBF-VERIFY-003" if report.get("available") else "RBF-TOOLS-003"
                report["error"] = {"code": code,
                                   "message": report.get("reason") or "the prover returned nothing",
                                   "hint": "rbforge map status"}
                if no_spec:
                    report.update(fix="name a spec the prover has, or give the path of a .json", next="rbforge map status")
            _emit(report)
            if not report.get("available"):
                return ExitCode.DEPENDENCY       # external prover absent or unusable: incomplete, not a pass
            if report.get("reason") and not report.get("report"):
                return ExitCode.VALIDATION       # ran nothing, or wrote nothing readable
            return ExitCode.OK if report.get("ok") else ExitCode.VALIDATION
        _emit(mapkit.status())
        return ExitCode.OK

    if args.cmd == "types":
        from rbforge import types as types_mod

        if args.action == "fetch":
            path, digest, size = types_mod.fetch(force=args.force)
            _emit({"ok": True, "path": path, "sha256": digest, "bytes": size})
        else:
            _emit(types_mod.status())
        return ExitCode.OK

    if args.cmd == "check":
        from rbforge import check as check_mod

        if args.path and args.root and os.path.abspath(args.path) != os.path.abspath(args.root):
            raise ForgeError("RBF-ARG-001", "conflicting project paths",
                             hint="pass the project directory once: `rbforge check <dir>` or "
                                  "`rbforge check --root <dir>`", path=args.path, root=args.root)
        target = args.path or args.root or "."
        report = check_mod.run(target, scope=args.scope, changed_only=args.changed_only,
                               base_ref=args.base_ref, full=args.full)
        if args.json:
            _emit(report)
        else:
            print(check_mod.render(report))
        # 0 = clean, 2 = a defect was proven, 4 = tooling missing so not verified.
        return {"pass": ExitCode.OK, "fail": ExitCode.VALIDATION,
                "incomplete": ExitCode.DEPENDENCY}[report["status"]]

    if args.cmd == "agent":
        names = None if (not args.name or args.name == "all") else [args.name]
        out = {"status": agents.status, "connect": agents.connect, "disconnect": agents.disconnect}[args.action](names)
        _emit(out)
        # Every agent is tried and reported; one that failed fails the command. "skipped" is no failure.
        return ExitCode.GENERIC if any(entry.get("ok") is False for entry in out.values()) else ExitCode.OK

    if args.cmd == "skills":
        names = None if (not args.name or args.name == "all") else [args.name]
        if args.action == "status":
            # status() covers every agent at once; filter client-side, but a typo is an error,
            # not an empty object that reads like "nothing installed".
            if names and names[0] not in skills._ROOTS:
                raise ForgeError("RBF-ARG-001", "unknown agent %r" % names[0],
                                 hint="one of: %s, or all" % ", ".join(sorted(skills._ROOTS)))
            st = skills.status(full=args.full)
            _emit(st if names is None else {k: v for k, v in st.items()
                                            if k in names})
        elif args.action == "remove":
            _emit(skills.remove(names))
        else:  # `update` is the same code path as install
            results, blocked = skills.install_report(names, full=args.full_set)
            _emit(results)
            if blocked:
                return ExitCode.REFUSED  # somebody else's folder has our name: nothing was replaced
        return ExitCode.OK

    if args.cmd == "scaffold":
        from rbforge import scaffold
        _emit(scaffold.scaffold(args.path, args.genre))
        return ExitCode.OK

    if args.cmd == "new":
        from rbforge import scaffold
        _emit(scaffold.new_project(args.path, args.genre, args.premise))
        return ExitCode.OK

    if args.cmd == "plan":
        from rbforge import planning
        genre, request = None, " ".join(args.words)
        # `plan <genre> "<premise>"`. A sentence sent without quotes also starts with some word, and that is
        # a genre argument only when it is a genre's own name: `plan story driven rpg` planned a horror game.
        first, rest = args.words[0].lower(), args.words[1:]
        if not args.change and ((first in GENRES and len(rest) == 1 and " " in rest[0]) or (
                first in planning.GENRES and planning.genre_of(request) == "generic")):
            genre, request = first, " ".join(rest) or request
        _emit(planning.plan(request, genre, args.change))
        return ExitCode.OK

    if args.cmd == "audit":
        from rbforge import audit
        report = audit.audit(args.path)
        if args.json:
            _emit(report)
        else:
            print(audit.render(report))
        return ExitCode.OK

    if args.cmd == "review":
        from rbforge import review
        if args.target:
            args.path = args.target
        out = {}
        if args.kind in ("both", "architecture", "all"):
            out["architecture"] = review.architecture(path=args.path, live=args.live)
        if args.kind in ("both", "security", "all"):
            out["security"] = review.security(path=args.path, live=args.live)
        if args.kind in ("traps", "all"):
            from rbforge import traps
            out["traps"] = traps.review(args.path)
        _emit(out)
        return ExitCode.OK

    if args.cmd == "probe":
        from rbforge import probes
        if not args.name:
            _emit({"probes": probes.catalog() if args.full else probes.brief(),
                   "usage": "rbforge probe <name> [--set key=luau]  ->  paste into execute_luau",
                   "more": "rbforge probe <name> --json shows its parameters; --full lists them all"})
            return ExitCode.OK
        if args.run:
            from rbforge import live
            out = live.run_probe(args.name, probes.parse_sets(args.set), args.dm, args.studio)
            state = {True: "a playtest is running; --dm Edit|Client|Server chooses another", False: "no playtest",
                     None: "Studio did not say whether a playtest runs"}[out["playing"]]
            print("ran in %s (%s)" % (out["datamodel"], state), file=sys.stderr)
            print(out["output"])
            return ExitCode.OK
        res = probes.render(args.name, probes.parse_sets(args.set))
        if args.json:
            _emit(res)
        else:
            print("-- run: %s" % res["run"])
            print(res["code"])
        return ExitCode.OK

    if args.cmd == "push":
        from rbforge import live
        res = live.push(args.paths, args.project, args.studio, force=args.force)
        _emit(res)
        return ExitCode.OK if not res["failed"] else 1

    if args.cmd == "exec":
        from rbforge import live
        if args.timeout is not None and args.timeout <= 0:
            raise ForgeError("RBF-ARG-002", "--timeout %d is not a positive number of seconds" % args.timeout)
        if args.shared:
            print(live.run_shared(args.file, "Server" if args.dm == "Edit" else args.dm, args.studio,
                                  args.timeout or 60))
            return ExitCode.OK
        try:
            src = live._read_source(args.file, "Luau file")
        except ForgeError:
            src = ""  # run_file reports the unreadable file itself
        if live.requires_modules(src):
            print("note: execute_luau has its own module cache: require() here loads a fresh copy of the "
                  "module, not the running game's state. For the game's own state use `rbforge exec FILE "
                  "--shared` (in Play), or a Studio-only dev bridge (`rbforge templates dev-bridge`).",
                  file=sys.stderr)
        out = live.run_file(args.file, args.dm, args.studio, args.timeout or live.LUAU_SECONDS)
        if out is not None and str(out) != "":
            print(out)
        # A script with no `return` comes back as "nil" (Studio, 2026-11-26) or as nothing: stdout keeps what
        # Studio sent, and the note goes to stderr so scripts that read stdout are unaffected.
        if out is None or str(out).strip() in ("", "nil"):
            print("(no return value: execute_luau shows only what the script returns; print() goes to "
                  "Studio's console)", file=sys.stderr)
        return ExitCode.OK

    if args.cmd == "servertest":
        from rbforge import live, runs
        progress = lambda line: print(line, file=sys.stderr, flush=True)  # noqa: E731 - stdout stays JSON
        if args.suite and (args.file or args.attr):
            raise ForgeError("RBF-ARG-001", "pass either --suite or FILE ATTR, not both")
        if args.only and not args.suite:
            raise ForgeError("RBF-ARG-001", "--only picks suites from a --suite manifest")
        if not args.suite and not args.file:
            raise ForgeError("RBF-ARG-001", "servertest needs FILE [ATTR], or --suite MANIFEST")
        if args.sessions is not None:
            if args.repeat is not None and args.repeat != args.sessions:
                raise ForgeError("RBF-ARG-001", "--sessions N already means --repeat N --restart")
            args.repeat, args.restart = args.sessions, True
        if args.repeat is None and (args.restart or args.keep_going):
            raise ForgeError("RBF-ARG-001", "--restart and --keep-going belong to --repeat N",
                             hint="for one fresh run: --repeat 1 --restart")
        from rbforge import jobs
        if args.detach and not os.environ.get(jobs.ENV_JOB):
            # Inside a job the flag is ignored: a child must never detach again. The flag is removed in
            # any spelling argparse accepts (`--det`, `--deta`, ...), not only the exact one.
            jobs.refuse_if_held()
            child_argv = [a for a in args.raw_argv if not (len(a) >= 4 and "--detach".startswith(a))]
            job = jobs.start(child_argv)
            _emit({"job": job["job"], "pid": job["pid"], "log": job["log"], "out": job["out"],
                   "status": "rbforge runs --job %s" % job["job"],
                   "wait": "rbforge runs --job %s --wait" % job["job"],
                   "note": "other live rbforge commands refuse until this job ends; direct Studio MCP calls "
                           "still work, but do not Play/Stop or edit the place meanwhile"})
            return ExitCode.OK
        root = runs.project_root(args.suite or args.file)

        # What is being tested, read before anything runs: a commit or merge during a long run is not it.
        tested_sha, tested_dirty = runs.git_state(root)
        tested = {"sha": tested_sha, "dirty": tested_dirty}
        if args.suite:
            tested["manifest_sha256"] = live.manifest_digest(args.suite)

        def keep(res, streak):
            res["tested"] = tested
            # Ledger + logs, then the full console text leaves the JSON either way (logs hold it).
            if args.no_record:
                runs.compact(streak)
            else:
                res["record"] = runs.record_streak(root, streak, tested=(tested_sha, tested_dirty))

        entries = None
        if args.suite or args.repeat is not None:
            entries = live.load_suite(args.suite, args.only) if args.suite else [live.single_entry(
                args.file, args.attr or "RbforgeTest", args.timeout, args.dm, args.ready, args.grace, args.keep)]
            if args.only:
                tested["only"] = [e["name"] for e in entries]
            worst = live.worst_case_seconds(entries, args.repeat, args.restart, args.play_timeout)
            if worst > SHELL_LIMIT_SECONDS and not os.environ.get(jobs.ENV_JOB):
                # Agent shells cut a foreground command at about ten minutes and lose the report with it.
                progress("note: this run may take up to %.0f s, past a 10-minute tool-call limit; run it with "
                         "--detach and follow it with `rbforge runs --job ID --wait`, or narrow it with --only"
                         % worst)
        if args.repeat is not None:
            res = live.run_streak(entries, args.repeat, restart=args.restart, keep_going=args.keep_going,
                                  studio_id=args.studio, report=progress, play_timeout=args.play_timeout)
            if res.get("budget"):
                progress(live.render_budget(res["budget"]))
            keep(res, res)
            _emit(res)
            return ExitCode.OK if res["passed"] else 1
        if args.suite:
            # One progress line per suite on stderr; the JSON report stays the only stdout.
            res = live.run_suite(args.suite, args.studio, report=progress, forensics=True, suites=entries)
            if res.get("budget"):
                progress(live.render_budget(res["budget"]))
            keep(res, {"runs": [{"run": 1, "tests": res["suites"]}]})
            _emit(res)
            return min(res["failed"], 100)
        # The documented default: a test that reports through `RbforgeTest` needs no second argument.
        t0 = time.time()
        res = live.server_test(args.file, args.attr or "RbforgeTest", args.timeout, args.studio, datamodel=args.dm,
                               ready=args.ready, grace=args.grace, keep=args.keep, forensics=True)
        res.setdefault("name", args.file)
        res.setdefault("datamodel", args.dm)
        res.setdefault("seconds", round(time.time() - t0, 2))
        keep(res, {"runs": [{"run": 1, "tests": [res]}]})
        _emit(res)
        return ExitCode.OK if res["passed"] else 1

    if args.cmd == "capture":
        from rbforge import capture
        views = capture.load_views(args.views)
        if args.quality and not 1 <= args.quality <= 21:
            raise ForgeError("RBF-ARG-002", "--quality is 1-21, or 0 to leave it alone")
        res = capture.capture_views(views, args.out, args.studio, settle=max(0.0, args.settle),
                                    quality=args.quality, front=not args.no_front)
        for w in res["warnings"]:
            print("warning: " + w, file=sys.stderr)
        _emit(res)
        return ExitCode.OK if not res["failed"] else ExitCode.GENERIC

    if args.cmd == "save":
        from rbforge import live
        overrides = {}
        if args.attrs is not None:
            overrides["attrs"] = _luau_list(args.attrs)
        if args.prefixes is not None:
            overrides["prefixes"] = _luau_list(args.prefixes)
        if args.override is not None and not args.override.strip():
            raise ForgeError("RBF-ARG-002", "--override needs a reason")
        _emit(live.save_place(args.studio, overrides, args.override, args.notes))
        return ExitCode.OK

    if args.cmd == "templates":
        from rbforge import kits
        if not args.name:
            _emit({"kits": kits.catalog(), "usage": "rbforge templates NAME --to <project>"})
            return ExitCode.OK
        _emit(kits.copy(args.name, args.to, force=args.force))
        return ExitCode.OK

    if args.cmd == "telemetry":
        from rbforge import telemetry
        if bool(args.file) == bool(args.live):
            raise ForgeError("RBF-ARG-001", "pass a console FILE or --live, one of them")
        if args.live:
            from rbforge import live
            with live.Session(args.studio) as s:
                text = s.call("get_console_output", {"studio_id": s.studio_id}) or ""
        else:
            with open(args.file, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        rows, skipped = telemetry.parse_lines(text.splitlines(), args.prefix)
        summary = telemetry.summarize(rows, skipped)
        if args.out:
            with open(args.out, "w", encoding="utf-8", newline="") as fh:
                fh.write(telemetry.to_csv(rows))
            summary["out"] = os.path.abspath(args.out)
            _emit(summary)
        else:
            sys.stdout.write(telemetry.to_csv(rows))
            print("telemetry: %d rows, %d unreadable lines" % (len(rows), skipped), file=sys.stderr)
        return ExitCode.OK if rows else ExitCode.NOT_FOUND

    if args.cmd == "runs":
        from rbforge import runs, jobs
        if args.jobs:
            _emit({"jobs": jobs.listing()})
            return ExitCode.OK
        if args.wait and not args.job:
            raise ForgeError("RBF-ARG-001", "--wait needs --job ID")
        if args.job:
            st = jobs.wait(args.job, args.wait_timeout) if args.wait else jobs.status(args.job)
            _emit(st)
            if st["state"] == "running":
                # 124 (the timeout convention) is outside every code a finished run can return: a suite
                # exits with its failed-suite count, 0-100.
                return jobs.STILL_RUNNING if args.wait else ExitCode.OK
            if st["state"] == "died":
                return ExitCode.GENERIC
            return st["exit"] if isinstance(st.get("exit"), int) else ExitCode.GENERIC
        if args.last is not None and args.last < 1:
            raise ForgeError("RBF-ARG-002", "--last must be 1 or more")
        summary = runs.summarize(runs.project_root(args.root), test=args.test, last=args.last)
        if args.text:
            print(runs.render(summary))
        else:
            _emit(summary)
        return ExitCode.OK

    if args.cmd == "project":
        from rbforge import project
        _emit(project.analyze(args.path))
        return ExitCode.OK

    if args.cmd == "plugins":
        from rbforge import plugins
        _emit(plugins.status())
        return ExitCode.OK

    return ExitCode.GENERIC


if __name__ == "__main__":
    sys.exit(main())

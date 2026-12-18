# AGENTS.md - RobloxForge

The one home of the agent contract (`CLAUDE.md` points here). Building a game: `AI-INTEGRATION.md`
and the `roblox-game-development` skill; this file is the CLI contract and the repository runbook.

## Contract

- Entry: `rbforge <command>` (`rbforge.cmd` on Windows, `./rbforge` in POSIX shells, or
  `python src/rbforge_cli.py`). `rbforge --help` lists the commands; `--help` and `--version` print
  and exit 0, they never start anything.
- Start here: `rbforge doctor --no-probe --json` (health: `failures` lists only what is broken in
  the forge itself) -> `rbforge plan "<request>"` (a vertical-slice plan) -> `rbforge check <dir> --json`
  (the offline gate, before any Studio run).
- Output: JSON on stdout (compact unless a terminal), progress on stderr; every command accepts
  `--json`.
- Errors: one JSON object `{"ok": false, "error": {"code", "message", "hint"}}` on stdout, stderr
  empty. A usage error (`RBF-ARG-*`, exit 2) also carries `fix` and `next`, the command to run next.
- Exit codes: 0 ok, 1 generic, 2 bad input or a proven defect, 3 not found, 4 a dependency is
  missing so nothing was proven (`check` incomplete; `doctor` only when the forge's own files are
  missing), 5 refused. `runs --job --wait` returns 124 while the job still runs.
- Bounded listings: `capabilities`, `doctor --json`, `skills status` and `probe` stay under 8 KB;
  `skills status --full` and `probe --full` print everything.
- No prompt on any path. The forge never launches Studio, publishes a place, uploads assets or
  spends Robux.
- MCP: `mcp_server/server.py` is an optional stdio server, wired disabled by `rbforge agent
  connect`; its tools are `rb_*` (`rb_doctor`, `rb_check`, ...; `tools/list` has them all). The CLI
  is the interface (DECISIONS #2).
- Skills: `rbforge skills install all` puts one router skill in each agent, carrying the 24
  specialists as on-demand files; `--full-set` also installs them as separate skills. `skills status`
  and `doctor` compare installed copies with this checkout by content hash.
- Conformance: `tests/checks_core.py`, `tests/checks_skills.py` (JSON errors, byte ceilings,
  installer dry run under Windows PowerShell 5.1), in the suite and in CI.

## Read first

`STATE.md`, `PLAN.md`, `QUALITY.md`, `tests/`, `.github/` and `docs/archive/` are repository-only:
in the git checkout, not in the release zip (the zip carries the changelog instead).

1. `lesson-inbox/`, when present: take each on its merits, apply what holds or reject it,
   and close it with `lesson.py done <file> --into <where>`.
2. `STATE.md`: version, next action, what is proven and what is not.
3. `PLAN.md`: open work only, one row per task with its verify command.
4. `DECISIONS.md` before changing a policy (exit codes, what ships, what the forge never does).

## Where things live

| Path | What |
|---|---|
| `src/rbforge_cli.py` | every command: `build_parser()` and `_dispatch()` |
| `src/rbforge/` | one module per area (`check`, `live`, `studio`, `skills`, `agents`, `docs`, `doctor`, ...) |
| `src/rbforge/errors.py` | `ForgeError(code, message, hint)`; the code prefix picks the exit code |
| `mcp_server/server.py` | the optional MCP server, thin wrappers over the same modules |
| `templates/` | probes, kits, the starter project `rbforge new` copies, genre plans |
| `skills/` | the catalog: `roblox-game-development` routes, 24 specialists beside it |
| `scripts/` | `build_release.py`, `smoke_artifact.py`, the CI tool installer and its lock |
| `tests/run_tests.py`, `tests/checks_*.py` | the suite (repository-only): no pytest, no Roblox |

Sources of truth: the version is `src/rbforge/__init__.py`; tool pins are `rokit.toml`; the release
file list is `PATHS` in `scripts/build_release.py`; machine state lives in `RBFORGE_HOME`
(`%LOCALAPPDATA%\RobloxForge`), never in the checkout.

## The loop

```
python tests/run_tests.py                             # the gate; ends with a FAILED list
RBFORGE_TEST_ONLY="skills" python tests/run_tests.py  # only tests whose name contains the text
python src/rbforge_cli.py doctor --no-probe --json    # health, no Studio needed
python scripts/build_release.py HEAD --out dist       # the release build, twice, identical bytes
```

- A bug gets a failing test first, in `tests/checks_<area>.py`. Tests never write to the real
  `RBFORGE_HOME` or agent homes.
- Anything that talks to Studio is proven live on a disposable place, or reported as offline-only.
  One Studio instance: never start a second, never close one you did not start.
- A new command emits JSON, raises `ForgeError` with a hint that shows the working call, and gets a
  row in `README.md` and the router skill.
- Windows: Git stores LF; `rbforge` and `templates/kits/**` stay LF. Write patch scripts to a file.

## Release (the one path)

1. Bump `src/rbforge/__init__.py`; add `## X.Y.Z - YYYY-MM-DD` to `CHANGELOG.md`; set `STATE.md`
   and `QUALITY.md` to it (a test checks they agree).
2. `python tests/run_tests.py` green, push `main`, then CI and CodeQL green on that exact commit with
   no open Dependabot, code-scanning or secret-scanning alert.
3. `git tag vX.Y.Z` on that commit, push the tag. `release.yml` tests, builds, smoke-tests the zip,
   publishes zip + `.sha256` + `.receipt.json` and re-checks the download. Never move a published tag.
4. On this PC: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Update.ps1 -SkipPull`
   (refreshes every agent's skills), then `rbforge doctor`: every `skills` entry reads `current`.
5. Record the commit and the asset sha256 in `STATE.md`.

## Boundaries

- The forge edits an agent's config only through `rbforge agent connect|disconnect` and
  `rbforge skills install|remove`.
- Installed products, game projects and `knowledge/vendor` sources are inputs. Third-party reference
  clones are never vendored (`docs/INTEGRATIONS.md`).
- What you learn about another owner's tool, forge or skill that the next agent should not
  rediscover goes to that owner: `lesson.py drop <owner>`.
- Public text names only SenjuWoo: no personal names, machine paths or session stories (tested).

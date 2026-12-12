# AGENTS.md - maintaining RobloxForge

Runbook for a session that changes this repository. Using the forge to build a Roblox game is a
different job: that is `AI-INTEGRATION.md` and the `roblox-game-development` skill.

## Read first

1. `lesson-inbox/`, when present: defects and better ways other sessions found. Reproduce, fix, note it in
   the changelog, then close it with `lesson.py done <file>`.
2. `STATE.md`: version, next action, what is proven and what is not.
3. `PLAN.md`: the open work, one row per task with its verify command.
4. `DECISIONS.md` before changing a policy (exit codes, what ships, what the forge never does).

## Where things live

| Path | What |
|---|---|
| `src/rbforge_cli.py` | every command: `build_parser()` and `_dispatch()`. Output is JSON on stdout |
| `src/rbforge/` | one module per area (`check`, `live`, `studio`, `skills`, `agents`, `docs`, `doctor`, ...) |
| `src/rbforge/errors.py` | `ForgeError(code, message, hint)`; the code prefix picks the exit code |
| `mcp_server/server.py` | optional stdio MCP server, thin wrappers over the same modules |
| `templates/` | probes (Luau run in Studio), kits, the starter project `rbforge new` copies, genre plans |
| `skills/` | the skill catalog `rbforge skills install` copies into agents. `roblox-game-development` routes |
| `knowledge/` | vendored references and their source manifest |
| `scripts/` | `install_ci_tools.py` + `ci-tools.lock.json` (pinned, sha256-checked), `build_release.py`, `smoke_artifact.py` |
| `tests/run_tests.py`, `tests/checks_*.py` | the suite. No pytest, no Roblox needed |

Sources of truth: the version is `src/rbforge/__init__.py`; tool pins are `rokit.toml` (the CI lock and
the scaffold must agree, a test checks it); the release file list is `PATHS` in `scripts/build_release.py`;
machine state lives in `RBFORGE_HOME` (`%LOCALAPPDATA%\RobloxForge`), never in the checkout.

## The loop

```
python tests/run_tests.py                          # full gate, about a minute; ends with a FAILED list
RBFORGE_TEST_ONLY="skills" python tests/run_tests.py   # quick mode: tests whose name contains the text
RBFORGE_TEST_TIMES=1 python tests/run_tests.py     # also print the slowest tests
python src/rbforge_cli.py doctor --no-probe --json # health, no Studio needed; `failures` lists what is broken
python scripts/build_release.py HEAD --out dist    # the release build, twice, identical bytes
```

- A bug gets a failing test first, in `tests/checks_<area>.py`; the fix goes in the shared function.
- Put new tests in a `tests/checks_<area>.py` file (they run in `run_tests.py`'s namespace, so `check`,
  `tempdir` and the fakes are in scope). Tests never write to the real `RBFORGE_HOME` or agent homes.
- Anything that talks to Studio is proven live on a disposable place, or reported as offline-only.
  One Studio instance: never start a second one, never close one you did not start, never Play while
  another session works in it.
- A new command emits JSON, raises `ForgeError` with a hint that shows the working call, and gets a row in
  `README.md` and the router skill.
- Windows: working-tree files are CRLF (Git stores LF); `rbforge` and `templates/kits/**` stay LF. Shell
  heredocs mangle backslashes here: write patch scripts to a file.

## Release

1. `__version__`, a `CHANGELOG.md` section and `STATE.md` agree (a test checks the first two and STATE).
2. Full suite green locally, then push `main`; CI and CodeQL green on that exact commit; no open
   Dependabot, code-scanning or secret-scanning alert.
3. `git tag vX.Y.Z` on that commit and push the tag. `release.yml` re-runs the suite, builds with
   `scripts/build_release.py`, smoke-tests the unpacked zip, publishes zip + `.sha256` + `.receipt.json`,
   then downloads the published asset and compares it.
4. `.\Update.ps1 -SkipPull` (refreshes the skills in every agent), then `rbforge doctor`.
5. Record the commit and the asset sha256 in `STATE.md`.

## Boundaries

- The forge never launches Studio, publishes a place, uploads assets or spends Robux; it never edits an
  agent's config except through `rbforge agent connect|disconnect` and `rbforge skills install|remove`.
- Installed products, game projects and `knowledge/vendor` sources are inputs. Third-party reference
  clones are never vendored (`docs/INTEGRATIONS.md`).
- Public text (README, changelog, release notes) says what the product does: no personal names, machine
  paths or session stories.

## Agent contract (all forges)

- Every command accepts `--json` (JSON on stdout; errors are one JSON envelope on stdout, stderr stays empty, exit 2 = usage). `--version` exits 0.
- ``rbforge.cmd <cmd>`` — `capabilities` is brief by default (full dump behind its flag); `doctor` and `plan "<task>"` exist on every forge.
- MCP: native MCP server (`mcp_server/server.py`, included in the release zip): tools `plan` / `capabilities` / `doctor` / `run`, stdio, never auto-started.
- Conformance: this repo's `test_agent_contract.py` runs in its suite/CI.

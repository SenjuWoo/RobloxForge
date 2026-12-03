# PLAN - 0.25.0 owner upgrade: correct, fast, lean, reproducible

Goal: audit the whole forge against its own claims and the forge standard, fix what is broken, fragile,
slow or wasteful, and leave it easy to continue. Public commands, file formats and content stay unless
changing them is the fix. The previous plan is `docs/archive/PLAN-0.24.0.md`.

Evidence format: `cmd:<command> @ <sha> exit=<n>`. `T=python tests/run_tests.py`.

## Baseline (v0.24.0 @ 2331a2a, 2026-12-03, Windows 11, Python 3.14)

| Measure | Before |
|---|---|
| Suite | 283 passed, 0 failed, 0 skipped, 65.3 s |
| CLI cold start (`--help`) | 0.09 s (Python floor 0.03 s) |
| `doctor --no-probe` / `doctor` | 6.27 s / 8.14 s |
| `agent status` | 5.1 s (32.7 s on a second run: `claude mcp list`) |
| `skills status` | 1.96 s |
| `tools` / `capabilities` | 0.72 s / 2.63 s |
| `check` on a fresh scaffold | 3.9 s |
| Release zip | 1,470,811 bytes |
| Workspace on disk | 62.5 MB (50.1 MB is `.ci-tools`, an ignored download cache) |
| `RBFORGE_HOME/backups` | 108 folders, 27 MB |
| `STATE.md` (read every session) | 43,184 bytes |
| Router `SKILL.md` | 15,415 bytes; 25 `SKILL.md` 204 KB, references 353 KB (on demand) |
| CI on HEAD, open alerts | green; 0 Dependabot, 0 code-scanning, 0 secret-scanning |
| Tool pins vs upstream latest | all current (rojo 7.7.1, luau-lsp 1.70.1, selene 0.33.0, StyLua 2.6.0, lune 0.11.2, rokit 1.2.0) |

## Tasks (ranked: broken or untrue, fragile, slow or wasteful, untidy)

| ID | Task | Status | Depends on | Verify | Evidence |
|---|---|---|---|---|---|
| U01 | `skills install` backed up every unmodified older install as a "user copy" (one per skill per root per release) | pending | - | `cmd:RBFORGE_TEST_ONLY="untouched older install" T` | - |
| U02 | Live path: `push ALL` with nothing mapped exits 0; a mid-batch error hides what landed; a ledger write error replaces the result; class-change backup unreported; stale job lock on a reused pid; capture leaves `ForgeSavedCamera`; launcher path with `&`; stderr pipe stall; launcher override typo ignored; raw OSError from Session | pending | - | `cmd:RBFORGE_TEST_ONLY="live" T` + `file:tests/checks_live.py` | - |
| U03 | Gate: clean scaffold fails without rojo; valid Rojo projects rejected; selene lints a fraction; `--changed-only`/`--base-ref` conflations and an argument injection; top-level `server/`/`client/` unseen by traps and review; stale sourcemap; empty dir; kit name `..`; rule false positives; starter DataService drops the last change on leave during a save | pending | - | `cmd:RBFORGE_TEST_ONLY="check" T` + `file:tests/checks_gate.py` | - |
| U04 | Docs, types, assets, receipts, MCP server defects and docs-versus-code drift | pending | - | `cmd:T` | - |
| U05 | CI tool downloads unverified, `extractall`, four near-identical scripts, wrong StyLua asset name on Intel macOS, pins not test-enforced | pending | - | `cmd:RBFORGE_TEST_ONLY="pins" T` | - |
| U06 | A bad command line printed nothing on stdout; an internal error was a traceback; three ad hoc error shapes | pending | - | `cmd:python src/rbforge_cli.py bogus` (JSON, exit 2) | - |
| U07 | `doctor`: no JSON, no own-payload check, no failures list, serial probes; `agent status` waits on agent CLIs; `skills status`, `tools` slow | pending | - | `cmd:python src/rbforge_cli.py doctor --no-probe --json` | - |
| U08 | `check`: static tools and Lune specs run one after another | pending | U03 | before/after wall time | - |
| U09 | Release: not built twice, no receipt, published asset not compared, `AI-INTEGRATION.md` (linked from the README) not shipped | pending | - | `cmd:python scripts/build_release.py HEAD --out dist` | - |
| U10 | Agent cost and continuity: 43 KB `STATE.md`, no `AGENTS.md`, no `DECISIONS.md`, no `uabs-companion.json`, one 7000-line test file | pending | - | `file:AGENTS.md`, `file:DECISIONS.md`, `file:STATE.md` | - |
| U11 | Dead and duplicated code | pending | U02, U03 | `cmd:T` | - |
| U12 | Workspace waste: `.ci-tools` (50 MB), 108 skill backups (27 MB) | pending | owner agrees | report, then delete | - |
| U13 | Version 0.25.0, changelog, README, skill text in step with the code | pending | U01-U11 | `cmd:T` | - |
| U14 | Verifier pass, then release: push, checks green on the exact commit, tag, published asset verified, install, doctor | pending | U13 | `cmd:gh run list` + asset sha256 | - |

## Decisions

Policy lives in `DECISIONS.md`. Specific to this plan:

- New tests go in `tests/checks_<area>.py`; `run_tests.py` executes them in its own namespace. One runner
  and one summary stay, and two sessions can add tests without editing the same file.
- `doctor` keeps exit 0 when Studio or a tool is absent (install scripts and CI depend on it) and exits 4
  only when the forge's own files are incomplete.
- Agent status reads config files first. Measured: 5.1-32.7 s through the CLIs, 0.06 s from the files.
- `STATE.md` holds the current release only; the full record through 0.24.0 moved to `docs/archive/`.

## Findings

Recorded per task as they are fixed; the audit reports with file:line and command output are summarized
in `CHANGELOG.md` under 0.25.0.

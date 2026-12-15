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
| U01 | `skills install` backed up every unmodified older install as a "user copy" (one per skill per root per release) | done | - | `cmd:RBFORGE_TEST_ONLY="untouched older install" T` | `cmd:RBFORGE_TEST_ONLY="untouched older install" T @ 0c94327 exit=0`; verifier: 0.24.0 -> HEAD install, 25 skills, 0 backups |
| U02 | Live path: `push ALL` with nothing mapped exits 0; a mid-batch error hides what landed; a ledger write error replaces the result; class-change backup unreported; stale job lock on a reused pid; capture leaves `ForgeSavedCamera`; launcher path with `&`; stderr pipe stall; launcher override typo ignored; raw OSError from Session | done | - | `cmd:RBFORGE_TEST_ONLY="live" T` + `file:tests/checks_live.py` | `cmd:python tests/run_tests.py @ 0c94327 exit=0` (362 passed); 22 tests in `tests/checks_live.py`. Offline and Lune only, no live Studio run |
| U03 | Gate: clean scaffold fails without rojo; valid Rojo projects rejected; selene lints a fraction; `--changed-only`/`--base-ref` conflations and an argument injection; top-level `server/`/`client/` unseen by traps and review; stale sourcemap; empty dir; kit name `..`; rule false positives; starter DataService drops the last change on leave during a save | done | - | `cmd:RBFORGE_TEST_ONLY="check" T` + `file:tests/checks_gate.py` | `cmd:python tests/run_tests.py @ 0c94327 exit=0` (362 passed); 30 tests in `tests/checks_gate.py`, each failing on v0.24.0; 10 genres x all kits pass `rbforge check` |
| U04 | Docs, types, assets, receipts, MCP server defects and docs-versus-code drift | done | - | `cmd:T` | `cmd:python tests/run_tests.py @ 0c94327 exit=0` (362 passed); 16 tests in `tests/checks_services.py`; MCP server answers a ping after both crashing inputs |
| U05 | CI tool downloads unverified, `extractall`, four near-identical scripts, wrong StyLua asset name on Intel macOS, pins not test-enforced | done | - | `cmd:RBFORGE_TEST_ONLY="pins" T` | `cmd:RBFORGE_TEST_ONLY="pins" T @ 0c94327 exit=0`; all four tools downloaded and hash-checked once |
| U06 | A bad command line printed nothing on stdout; an internal error was a traceback; three ad hoc error shapes | done | - | `cmd:python src/rbforge_cli.py bogus` (JSON, exit 2) | `cmd:python src/rbforge_cli.py bogus @ 0c94327 exit=2` (JSON `RBF-ARG-001` on stdout) |
| U07 | `doctor`: no JSON, no own-payload check, no failures list, serial probes; `agent status` waits on agent CLIs; `skills status`, `tools` slow | done | - | `cmd:python src/rbforge_cli.py doctor --no-probe --json` | `cmd:python src/rbforge_cli.py doctor --no-probe --json @ 0c94327 exit=0`; 6.27 s -> 0.57 s, agent status 5.1 s -> 0.17 s |
| U08 | `check`: static tools and Lune specs run one after another | done | U03 | before/after wall time | 3.9 s -> 3.15 s best of three; floor is luau-lsp (3.0 s) |
| U09 | Release: not built twice, no receipt, published asset not compared, `AI-INTEGRATION.md` (linked from the README) not shipped | done | - | `cmd:python scripts/build_release.py HEAD --out dist` | `cmd:python scripts/build_release.py HEAD --out dist @ 0c94327 exit=0` (reproducible: true); unpacked zip passes `scripts/smoke_artifact.py` |
| U10 | Agent cost and continuity: 43 KB `STATE.md`, no `AGENTS.md`, no `DECISIONS.md`, no `uabs-companion.json`, one 7000-line test file | done | - | `file:AGENTS.md`, `file:DECISIONS.md`, `file:STATE.md` | `file:AGENTS.md`, `file:DECISIONS.md`, `file:uabs-companion.json`; `STATE.md` 43,184 -> under 2,000 bytes; four `tests/checks_*.py` |
| U11 | Dead and duplicated code | done | U02, U03 | `cmd:T` | `cmd:python tests/run_tests.py @ 0c94327 exit=0` (362 passed); removed: `tooling.recommend`, `plugins.render`, `capabilities.snapshot`, `skills.root_for`, two rule tables, a dead receipt branch, four installer scripts |
| U12 | Workspace waste: `.ci-tools` (50 MB), 108 skill backups (27 MB) | closed (moot) | - | report, then delete | report: `.ci-tools` 48 MB (ignored download cache), 108 backup folders 27 MB in `RBFORGE_HOME/backups` (0.25.0 no longer creates them); nothing deleted by this plan. Closed at 0.26.0 (2026-12-15): `.ci-tools` is absent and `RBFORGE_HOME/backups` holds 1 entry, 1,537 bytes, so there is nothing left to delete |
| U13 | Version 0.25.0, changelog, README, skill text in step with the code | done | U01-U11 | `cmd:T` | `cmd:python tests/run_tests.py @ 0c94327 exit=0` (362 passed) (version, changelog and STATE agreement is a test) |
| U14 | Verifier pass, then release: push, checks green on the exact commit, tag, published asset verified, install, doctor | done | U13 | `cmd:gh run list` + asset sha256 | verifier PASS at 97fe4b4 (4 should-fix items fixed in 0c94327); `cmd:gh run list --commit b11baf9 exit=0` (CI, CodeQL success); published zip sha256 8e4b6746...b8b4 equals a local rebuild |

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

Kept on purpose:
- The `mismatched` key in `push` output is never filled (Studio reports `rolled_back` instead). It stays:
  removing it changes the output format.
- `verification.classify_console` and `live._CONSOLE_ERROR` judge a stack-less error line differently.
  No captured real console sample shows which is right; left until one does.
- `CREATE_BREAKAWAY_FROM_JOB` for detached jobs: not provable offline, and the flag fails inside a job
  that forbids breakaway.
- MCP arguments are type-checked strictly (`"limit": "5"` is refused with the working call in the hint).

After numbers (same machine): suite 362 passed in about 80 s (283 in 65 s); release zip 1,514,388 bytes
(1,470,811); router `SKILL.md` 15,745 bytes (15,415); `capabilities` 1.87 s (2.63); `doctor` 1.66 s (8.14);
`skills status` 0.48 s (1.96); `tools` 0.34 s (0.72). Prose `docs search` is slower: 1.4 s (0.6).

## 0.25.1 patch release: ship the UTC/LF determinism fix (d18bd22)

The one commit after v0.25.0 pinned UTC and LF in `scripts/build_release.py` but was in no release.
Evidence format as above; `T=python tests/run_tests.py`.

- Determinism, before: `git archive` (pre-fix logic) at d18bd22 with `core.autocrlf=true`/CRLF gave
  sha256 `25b7cb9e379ba1...49156b`, with forced LF gave `adb76c903fc723...cac30` (differ).
- Determinism, after: `cmd:TZ=Pacific/Kiritimati GIT_CONFIG_GLOBAL=<crlf> python scripts/build_release.py v0.25.1`
  and `cmd:TZ=America/New_York GIT_CONFIG_GLOBAL=<lf> python scripts/build_release.py v0.25.1` both give
  sha256 `1ed37df63d1bf32f3c04dc9c524c2b63de14fb88add1ea3ca76f3f7c3b38a965`, 1,514,043 bytes, `cmp`-identical.
- Gate and release: `cmd:T @ 3613ef2 exit=0` (362 passed); `cmd:gh run list --commit 3613ef2 exit=0`
  (CI, CodeQL success; Release success on tag v0.25.1); tag `v0.25.1` resolves to
  `3613ef2108a579a232ba43fdfdea7728741f6685`; published zip sha256 equals the local rebuild above;
  0 open Dependabot, code-scanning and secret-scanning alerts after the push.

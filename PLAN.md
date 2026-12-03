# PLAN — 0.24.0 cheaper scale, collision, balance and QA for a from-scratch rebuild

Goal: a big action game built with the forge was abandoned over scale, collision, balance and test
overhead. Make those cheaper to get right in the rebuild. Rules for that rebuild: one Studio window and
one place, no multi-client tests, the Studio MCP is mandatory, the owner plays at gates and automation
never closes one. The previous plan is in `docs/archive/PLAN-0.23.0.md`.

Evidence format: `cmd:<command> @ <sha> exit=<n>`. `T=python tests/run_tests.py`.

## Reproduction (live 2026-12-02, disposable place, Studio 0.749, no other Studio running, closed by PID)

| # | Friction | Reproduced? | Verdict |
|---|---|---|---|
| 1 | exec module cache | yes: `require` from `exec --dm Server` read 0 while the game's copy held 2; a game-owned `BindableFunction` invoked from the same exec answered 2 | build `exec --shared` (runs the file as a temporary Script, returns its value) + a loud hint when an exec file calls `require`; dev-bridge kit |
| 2 | rbforge takes the MCP connection | **no**: a direct `execute_luau` worked right after `rbforge exec`, and during an 8 s rbforge call; two StudioMCP processes served Studio at once | fixed upstream; docs corrected (re-list only if a call says not connected); detach note reworded |
| 3 | captures | partly: minimized Studio returned a near-blank JPEG (mean 26/255, 21 KB vs 340 KB) with no error; camera args were honoured in Play with the stock camera (a game camera that sets CFrame every frame overrides them, field report); `capture-quality` runs in Edit | build `rbforge capture --views`: foreground by PID, settle, Edit, per-view files, blank-image check, quality forced and restored in `finally`, Play warning |
| 4 | no `--only`, long manifests | yes (no flag) | build `--only`, per-suite budget, shell-limit hint |
| 5 | test threads die | yes: a loop spawned by the test stopped at 1 tick; one started through the game's BindableFunction kept ticking (3 -> 11) | dev-bridge kit + docs |
| 6 | world-audit cap | yes by reading: header has no shown-of-total, default max 25, the skipped list is cut at max | build: max 0 = all, default 200, "N of M shown", every skip with its pattern |
| 7 | collision | n/a (new) | build probes `walk-sweep`, `wall-sweep`, `group-check`, `assembly-check` |
| 8 | scale | n/a (new) | build probe `scale-check` + kit `scale-yard` |
| 9 | balance | n/a (new) | build kit `balance` (Lune model on the game's config) + `rbforge telemetry` CSV |
| 10 | git-bash | not on this machine (a bundle shim exists); the repo ships only `rbforge.cmd` | ship a POSIX `rbforge` shim beside it; AI-INTEGRATION shell section |
| 11 | save_place | n/a | build `rbforge save`: save-check first, one refusal message, `--override REASON` |
| 12 | thin QA | n/a | kit `qa-minimal` (scaffold default); drop the receipt template and receipt box (reverses 0.23.0 D1) |

| ID | Task | Status | Verify | Evidence |
|---|---|---|---|---|
| A | `servertest --only`, budget summary, shell-limit hint | done | `RBFORGE_TEST_ONLY="only:" T` | offline tests pass; live: smoke+pilot PASS, budget table, `--only pilot`, unknown name RBF-ARG-002 |
| B | `exec --shared`, require hint | done | `RBFORGE_TEST_ONLY="exec" T` | live: plain exec 0, `--shared` 2, require note printed |
| C | `capture --views` | done | `RBFORGE_TEST_ONLY="capture:" T` | live: 2 named views saved, not blank, framed; Play warning |
| D | `save` wrapper | done | `RBFORGE_TEST_ONLY="save:" T` | live: refuse (exit 5) -> override saved with reason -> clean save; Play refusal |
| E | world-audit cap; probes walk-sweep, wall-sweep, group-check, assembly-check, scale-check | done | `RBFORGE_TEST_ONLY="probes:" T` | live on planted faults + controls (STATE proven row), world-audit cap and skip list live; group-check fixed after review (CanQuery needs CanCollide=false, docs); assembly-check fixed: single-part roots skipped, character owners listed |
| F | `templates` command; kits qa-minimal, dev-bridge, balance, scale-yard; scaffold drops receipts | done | `RBFORGE_TEST_ONLY="kits:" T` | offline: scaffold + every kit pass check static/structure/unit, Brute 40 fails the Balance spec; live: qa-minimal suites, dev-bridge fixture 100->115, scale-yard 8/8 in band |
| G | `telemetry` CSV | done | `RBFORGE_TEST_ONLY="telemetry:" T` | live: 2 TELEMETRY lines -> CSV |
| H | POSIX shim, docs, skills, knowledge | done | `RBFORGE_TEST_ONLY="docs:" T` | docs tests pass; Git Bash runs `./rbforge` |
| R1 | full suite, version 0.24.0, changelog, STATE | done | `T` | 283/283 after STATE update |
| R2 | live: every new probe on planted faults + controls, capture, save, exec --shared, kits | done | live | done 2026-12-02, disposable place, Studio closed by PID |
| R3 | install, doctor; local commit only (no push/tag/publish: not asked) | done | `rbforge doctor` | see STATE log |

## Decisions

- No MCP `rb_*` additions: the catalog has a size cap, and every new feature is a CLI command.
- `save` refuses with an explicit `--override REASON` escape: a gate requires evidence, never forbids.
- Bringing Studio forward is one Win32 foreground call on Studio's own window, not input automation.

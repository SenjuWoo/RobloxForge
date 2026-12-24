# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.27.2
Commit: f6433365c003
Date: 2026-12-23
Assessor: claude-opus-5-6, 0.27.2: guides only, each new fact checked against the creator docs at 09adc49 or marked as reported; scores carried from 0.27.1: every tool call the forge makes compared with the schemas Studio 0.751 serves; scores otherwise carried from the 0.27.0 fresh-agent pass: plan, new, check, capabilities, docs search and wrong calls run by hand, every guide searched for limits the engine does not have, suite and CI cut to checks that catch a break
Verdict: usable-with-gaps
Bar: a well-kept single-purpose developer CLI with an agent contract (one JSON envelope, stable exit codes, bounded output, reproducible release), plus Roblox's own Studio MCP and rbx-* skills for the engine side

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 3 | cmd: python tests/run_tests.py with RBFORGE_REQUIRE_LUAU_LSP=1: 387 passed, 0 failed, 0 skipped; rbforge new + rbforge check on two scaffolds: 10 pass, 0 skip; rojo 7.8.1 build and sourcemap of the scaffold; 0.27.0's screenshot call was refused by Studio 0.751 (datamodel_type), 0.27.1's calls match all its schemas; live Studio paths (push, servertest, capture) and the weak-model benchmark not run |
| Output quality (look, feel, sound, craft against the bar) | 4 | run: plans keep the whole request as scope and read the genre right on 12 plain requests; capabilities reads runtime_required with Studio closed (was verified); listings under 8 KB (doctor --json with a live probe 6,342 bytes) |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: the docs cache swap test passed 20 of 20 after the retry fix (2 of 3 isolated runs failed before); installer fixtures cover edited, foreign, legacy and linked skill copies; the CI toolchain download retries transient failures (test: handshake timeout, 503 and truncated body then success; bounded at the attempt limit; 404 and non-network errors not retried; it fails on 0.26.3's installer) |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: the vendored second and third copy of the specialists removed after a line comparison (108 lines differed, all headers, anchors or replaced advice); 12 tests that pinned prose removed; tests/run_tests.py is still one 330 KB runner by decision |
| Install, docs and packaging (a stranger can use it) | 4 | run: tools/install-toolchain.ps1 under Windows PowerShell 5.1 moved this PC's stale global pins and reports every tool from outside a checkout; the archive built twice identical, unpacked and smoke-tested; Update.ps1 for 0.27.0 not run (it follows the release) |
| Evidence (what was really run or seen, not assumed) | 3 | cmd: gate, scaffolds, live MCP handshake (44 tools, no Studio), toolchain installer and archive smoke run this pass; every new test failed against the 0.26.4 code; no live Studio run |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- The central claim (a weak model ships a working slice with the forge) is still unproven: the E2E benchmark has never run.
- Live Studio paths were not exercised in this pass; their last live proof is from 0.17-0.24.
- A weak model may load the router and skip the specialist file it names; the router table and its "read specialists/<name>/SPECIALIST.md" line are the only guard.

## Not checked
- Rojo 7.8.1 `serve` with the Studio plugin (only `build` and `sourcemap` ran).
- Live Studio: push, servertest, capture, probes --run (no live Studio run for 0.27.1 or 0.27.2).
- A live Kimi Code session with the robloxforge server enabled (PLAN O7).
- The terrain formula and the other engine facts of 0.27.2 in a Studio place of the forge's own.

## Next to raise the score
- Run the weak-model benchmark (tests/agent-benchmarks/01) baseline versus RobloxForge.

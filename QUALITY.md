# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.26.4
Commit: 32acce98c629
Date: 2026-12-18
Assessor: claude-opus-5-5, CI-downloader pass for 0.26.4: only `scripts/install_ci_tools.py` (bounded retry with backoff) and its test changed, checked by the full gate, a real pinned download and CI; dimensions this pass did not touch keep their 0.26.2 evidence
Verdict: usable-with-gaps
Bar: a well-kept single-purpose developer CLI with an agent contract (one JSON envelope, stable exit codes, bounded output, reproducible release), plus Roblox's own Studio MCP and rbx-* skills for the engine side

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 3 | cmd: python tests/run_tests.py with RBFORGE_REQUIRE_LUAU_LSP=1 and the pinned luau-lsp 1.71.0 / StyLua 2.7.0 / Selene 0.33.0 first on PATH: 386 passed, 0 failed, 0 skipped (0.26.2); rbforge new + rbforge check on the scaffold: 10 pass, 0 skip with Rojo 7.8.0; the live Studio paths (push, servertest, capture) were not re-run this pass and the weak-model benchmark has never run |
| Output quality (look, feel, sound, craft against the bar) | 4 | run: skills status, probe, doctor --json and capabilities measured under 8 KB (doctor --json with a live probe 5,826 bytes, a worst-case fixture held 1 KB under); usage errors return error, fix and next with stderr empty |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: the docs cache swap test passed 20 of 20 after the retry fix (2 of 3 isolated runs failed before); installer fixtures cover edited, foreign, legacy and linked skill copies; the CI toolchain download retries transient failures (test: handshake timeout, 503 and truncated body then success; bounded at the attempt limit; 404 and non-network errors not retried; it fails on 0.26.3's installer) |
| Code and data health (structure, no dead or copied leftovers) | 3 | file: one retry helper replaces two; the dead Kimi stub removed; tests/run_tests.py is still a 340 KB single runner by decision |
| Install, docs and packaging (a stranger can use it) | 4 | run: Install.ps1 -DryRun under Windows PowerShell 5.1; Update.ps1 -SkipPull on this PC's 15 agent skill roots left one current router each (skill listing 9,964 -> 408 bytes per root) and doctor reports every agent current; the archive test builds the zip and finds every file the docs name, except the repository-only records the shipped AGENTS.md declares |
| Evidence (what was really run or seen, not assumed) | 3 | cmd: gate, installer and byte counts run this pass; release v0.26.0 at 5e68833 with CI, CodeQL and Release green and the published zip equal to a local rebuild; Kimi wiring proven on a copy of a real mcp.json only; no live Studio run this pass |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- The central claim (a weak model ships a working slice with the forge) is still unproven: the E2E benchmark has never run.
- Live Studio paths were not exercised in this pass; their last live proof is from 0.17-0.23.
- A weak model may load the router and skip the specialist file it names; the router table and its "read specialists/<name>/SPECIALIST.md" line are the only guard.

- One `typing-luau.md` example (the optional-read trap) does not reproduce on luau-lsp 1.70.1 or 1.71.0 (PLAN O9).

## Not checked
- Rojo 7.8.0 `serve` with the Studio plugin (only `build` and `sourcemap` ran).
- Live Studio: push, servertest, capture, probes --run (no game client or Studio launch in this pass).
- A live Kimi Code session with the robloxforge server enabled (PLAN O7).

## Next to raise the score
- Run the weak-model benchmark (tests/agent-benchmarks/01) baseline versus RobloxForge.

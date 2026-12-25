# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 0.29.0
Commit: see STATE.md, last release
Date: 2026-12-25
Assessor: claude-opus-5-6, full review of 0.27.2: every command, module, probe and guide read by reviewers, each finding checked by a second reader who tried to refute it; then the merged tree run by hand and tested twice by an agent that had not built it; its findings (no blocker) were fixed. 0.29.0 on top: five field notes checked against the creator docs, one behaviour change; scores unchanged
Verdict: usable-with-gaps
Bar: a well-kept single-purpose developer CLI with an agent contract (one JSON envelope, stable exit codes, bounded output, reproducible release), plus Roblox's own Studio MCP and rbx-* skills for the engine side

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 3 | cmd: python tests/run_tests.py with RBFORGE_REQUIRE_LUAU_LSP=1, all green (count in the run output); plan, new in a Git repository, check, docs search and read, receipt and doctor run by hand on the merged tree; live Studio paths and the end-to-end benchmark not run |
| Output quality (look, feel, sound, craft against the bar) | 4 | run: plan answers game or change only when the words say so, else `unclear` with both commands; docs search puts the declaring class first for inherited members; check prints one line per kind of warning; doctor --json 6,350 bytes on a real machine |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | cmd: tests for a broken agent config, a foreign skill folder, a blank screenshot (also with the display asleep, on doubles), a refused save, a failed push write with children, leave-while-loading, a project under an accented folder |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: ruff finds no unused code in src, mcp_server and scripts; duplicate genre plans, a duplicate starter and hand-kept briefs removed; push and check still keep separate project mapping code |
| Install, docs and packaging (a stranger can use it) | 4 | run: archive built twice identical, unpacked and smoke-tested; installer dry run under Windows PowerShell 5.1; the rokit download itself not run |
| Evidence (what was really run or seen, not assumed) | 3 | cmd: suite, Lune doubles, real rojo build and sourcemap; engine facts checked against creator-docs 83b1fed; no live Studio run |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- "The forge makes the game better" is unproven: the end-to-end benchmark has never run.
- No Studio run for 0.27.1, 0.27.2, 0.28.0 or 0.29.0; the last live proof is from 0.17 to 0.24.
- An agent may load the router and skip the specialist file it names; the table and `rbforge plan` point at it, nothing more.

## Not checked
- The live list in STATE.md, "Still unverified".
- Rojo 7.8.1 `serve` with the Studio plugin (only `build` and `sourcemap` ran).
- A live Kimi Code session with the robloxforge server enabled (PLAN O7).
- Versions and maintenance status of third-party Luau libraries named in the guides.

## Next to raise the score
- The live pass (PLAN O11), then the benchmark (tests/agent-benchmarks/01).

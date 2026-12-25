# PLAN - open work

Pending and active rows only. Finished rows leave at release (CHANGELOG and git are the archive).
Policy is in `DECISIONS.md`.

`T=python tests/run_tests.py`

| ID | Task | Status | Owner | Verify |
|---|---|---|---|---|
| O1 | End-to-end benchmark: the same request with and without RobloxForge, `tests/agent-benchmarks/01-04`. Gates 1.0.0 (DECISIONS #14) | waiting on owner | owner (needs Studio, the model in real use and ten minutes of play per build) | the write-up with both columns, linked from STATE.md |
| O2 | Published-place workflow (Open Cloud upload, live server): `rbforge push` has only run against an unpublished disposable place | waiting on owner | owner (needs a published place) | a live run recorded in STATE.md "proven" |
| O3 | Mobile device pass (touch UI, memory, thermal) on a real phone | waiting on owner | owner (needs a device) | a device run recorded in STATE.md |
| O5 | Idea: stop shipping `docs/presentation/*.png` (~600 KB of the 1.5 MB zip); the zip README would then need absolute image links | idea | owner decides | zip size before/after; the unpacked README still renders |
| O7 | Live Kimi Code session with the forge's MCP entry enabled: wiring is proven on fixtures and a temp copy of a real `mcp.json` only | waiting on owner | owner (needs a signed-in Kimi Code) | `rbforge agent connect kimi`, set `mcpServers.robloxforge.enabled` true, start Kimi Code and have it call `rb_doctor`; record the run in STATE.md "proven", then `rbforge agent disconnect kimi` |
| O11 | Live pass of 0.28.0 and 0.29.0 on a disposable place: every line under "Still unverified" in STATE.md that names them | open | next agent, when Studio is free | the results recorded in STATE.md, the README status rows moved to verified |

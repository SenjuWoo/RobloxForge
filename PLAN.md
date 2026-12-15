# PLAN - open work

Pending and active rows only. Finished rows leave at release (CHANGELOG and git are the archive;
earlier plans are in `docs/archive/`). Policy is in `DECISIONS.md`.

`T=python tests/run_tests.py`

| ID | Task | Status | Owner | Verify |
|---|---|---|---|---|
| O1 | Weak-model end-to-end benchmark: baseline vs RobloxForge on `tests/agent-benchmarks/01-04`. Gates 1.0.0 (DECISIONS #14) | waiting on owner | owner (needs Studio and a weak model) | the benchmark write-up with both runs, linked from STATE.md |
| O2 | Published-place workflow (Open Cloud upload, live server): `rbforge push` has only run against an unpublished disposable place | waiting on owner | owner (needs a published place) | a live run recorded in STATE.md "proven" |
| O3 | Mobile device pass (touch UI, memory, thermal) on a real phone | waiting on owner | owner (needs a device) | a device run recorded in STATE.md |
| O4 | Idea: shard `tests/run_tests.py` across 3-4 processes by `checks_*.py` file to bring the ~90 s gate toward ~35 s. Process-level only: tests mutate `RBFORGE_HOME` and module globals | idea | maintainer | `T` wall time before/after, same pass count |
| O5 | Idea: stop shipping `docs/presentation/*.png` (~600 KB of the 1.5 MB zip); the zip README would then need absolute image links | idea | owner decides | zip size before/after; the unpacked README still renders |
| O6 | Idea: end `rbforge --help` with a one-line start path (`doctor --json -> plan "<task>" -> new/audit -> check`) for small models that never open AI-INTEGRATION.md | idea | maintainer | `rbforge --help` output; cli tests |
| O7 | Live Kimi Code session with the forge's MCP entry enabled: wiring is proven on fixtures and a temp copy of a real `mcp.json` only | waiting on owner | owner (needs a signed-in Kimi Code) | `rbforge agent connect kimi`, set `mcpServers.robloxforge.enabled` true, start Kimi Code and have it call `rb_doctor`; record the run in STATE.md "proven", then `rbforge agent disconnect kimi` |
| O8 | Release 0.26.0 by the path in `AGENTS.md`: push `main`, CI and CodeQL green on that commit with no open alert, tag `v0.26.0`, Release green, then `Update.ps1 -SkipPull` and `rbforge doctor` on this PC | waiting on owner | owner approves the push; maintainer runs it | `gh run list -R SenjuWoo/RobloxForge -c <sha>` all green; `gh release view v0.26.0` has zip + `.sha256` + `.receipt.json`; `rbforge doctor --json` every `skills` entry `current`; commit and asset sha256 in STATE.md |

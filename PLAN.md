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
| O8 | `tools/install-toolchain.ps1` cannot move a global pin that is already in rokit's global manifest: `rokit add --global` refuses an existing tool, and `--force` with the alias reinstalls but leaves the manifest entry unchanged (tried 2026-12-17; this PC's global manifest still names rojo 7.7.1, selene 0.32.0, lune 0.11.1, luau-lsp 1.70.1, so tools run outside a checkout resolve to old versions). `rokit update --global <owner/repo@version>` is the next candidate; it was refused by GitHub's unauthenticated rate limit (403) here | open | maintainer | after `tools/install-toolchain.ps1`, `rojo --version` run outside any checkout reports the `rokit.toml` pin |
| O9 | `typing-luau.md` "optional-read trap": the documented `TypeError: Expected '{ n: number, t: number }', got '{ n: number, t: number }?'` is not reported by luau-lsp 1.70.1 or 1.71.0 with the pinned `globalTypes.d.luau` (both print only `FunctionUnused` for that block, checked 2026-12-17). Re-derive the example or correct the text | open | maintainer | `luau-lsp analyze --platform=roblox --definitions=@roblox=<pinned defs>` on the block prints what the doc says |

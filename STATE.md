# STATE - RobloxForge

Current truth only. Per-release detail is in `CHANGELOG.md`; history through 0.24.0 is in
`docs/archive/STATE-through-0.24.0.md`, finished plans are in `docs/archive/PLAN-*.md`.

## Goal

Take an agent from "has Studio control" to "ships a working vertical slice" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.26.2 (pre-1.0; 1.0.0 is gated on the E2E weak-model benchmark). Shipped knowledge brought to the
0.26.1 pins (Rojo 7.8.0, StyLua 2.7.0, luau-lsp 1.71.0): `knowledge/source-manifest.json`,
`typing-luau.md` (rules re-run on 1.71.0, two over-broad rules narrowed) and the Rojo comments in
`check.py`; a test now fails when either file falls behind `rokit.toml`.

Last known-good release: v0.26.2 (2026-12-17).

- Commit `27040b53bc867559bed1dc6090219291d9114919`; CI (run 50218925625, including `luau-semantics`
  with luau-lsp 1.71.0), CodeQL (run 50218925478) and Release (run 50219861659) green on it; 0 open
  Dependabot, code-scanning and secret-scanning alerts (checked 2026-12-17).
- Asset `RobloxForge-v0.26.2.zip`, 1,536,417 bytes, sha256
  `1e9c3a85361439d7d600c6af585cc52bddb1bd8d433272e579ac69ff3ae4d012` (from the published `.sha256`;
  a local rebuild from the tag gives the same bytes).
- On this PC: `Update.ps1 -SkipPull` under Windows PowerShell 5.1 exit 0, then `rbforge --version`
  0.26.2 and `rbforge doctor --no-probe --json` with `failures` empty and every agent's skills
  `current` by content hash.
- v0.25.2's tag was moved once (a69e92a, then bc30462). Never move a published tag again; a mistake
  gets a new patch version.

NEXT ACTION: PLAN O8 (the toolchain installer cannot move an existing global rokit pin) and O9 (one
`typing-luau.md` example no longer reproduces); the other open rows in `PLAN.md` wait on the owner.

## Build / run

```
python tests/run_tests.py                     # the gate (RBFORGE_TEST_ONLY=<text> for a subset)
python src/rbforge_cli.py doctor [--no-probe] [--json]
python src/rbforge_cli.py check <project> [--json]
python scripts/build_release.py HEAD --out dist
rbforge <command>                             # the same CLI by name (rbforge.cmd; POSIX shells: ./rbforge)
```

Test counts and timings: see the verify output, not this file.

Logs and state: `%LOCALAPPDATA%\RobloxForge` (`RBFORGE_HOME`): `runs/` (test ledger, job logs),
`receipts/`, `backups/`, `config-backups/`, `creator-docs/`.

## Open items

See `PLAN.md`.

## Still unverified (do not claim these)

- Weak-model end-to-end benchmark: no baseline-versus-Forge run yet. This gates 1.0.0.
- Published-place workflow (Open Cloud upload, live server): untested. `rbforge push` ran only against
  an unpublished disposable place.
- Multiplayer behaviour with more than one real client: untested (no multi-client automation by
  decision, DECISIONS #12).
- Mobile device testing (touch UI, memory, thermal): untested.
- Kimi MCP wiring is proven on fixtures and on a temp copy of a real Kimi Code `mcp.json`; a live Kimi
  session with the server enabled has not been run (PLAN O7).

## Dead ends

- One hardcoded Hermes skill root: it updated the wrong profile. Every profile is a root.
- Version stamps as proof of a current install: two patch releases with no skill change called 290
  copies stale. Content hashes decide.
- Specialists nested as `SKILL.md` inside the router: Hermes and Codex scan recursively and would list
  them again. They are `SPECIALIST.md`.

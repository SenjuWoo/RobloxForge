# STATE - RobloxForge

Current truth only. Per-release detail is in `CHANGELOG.md`; history through 0.24.0 is in
`docs/archive/STATE-through-0.24.0.md`, finished plans are in `docs/archive/PLAN-*.md`.

## Goal

Take an agent from "has Studio control" to "ships a working vertical slice" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.26.1 (pre-1.0; 1.0.0 is gated on the E2E weak-model benchmark). Toolchain pins only: Rojo 7.8.0,
StyLua 2.7.0, luau-lsp 1.71.0 (full gate with `RBFORGE_REQUIRE_LUAU_LSP=1` and `rbforge check` on a
fresh scaffold run with the new binaries).

Release v0.26.1: being published; until it is recorded here the last known-good release is v0.26.0.

Last known-good release: v0.26.0 (2026-12-15).

- Commit `5e68833649c46a65613b138e61d7f8c6fbea75c2`; CI (run 49640515283), CodeQL (run 49640513545)
  and Release (run 49640873277) green on it; 0 open Dependabot, code-scanning and secret-scanning
  alerts (checked 2026-12-15).
- Asset `RobloxForge-v0.26.0.zip`, 1,535,555 bytes, sha256
  `c0e3c1d3c68ee3d0d029153f30fffecb9cf748a2b7db31a72e07ba32036c634e` (from the published `.sha256`;
  a local rebuild from the tag gives the same bytes).
- On this PC: `Update.ps1 -SkipPull` under Windows PowerShell 5.1 exit 0, then `rbforge doctor
  --no-probe --json` exit 0, `failures` empty, every agent's skills `current` by content hash. Skill
  listing per agent root: 408 bytes (one router) instead of 9,964 (25 skills), on 15 roots.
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

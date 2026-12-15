# STATE - RobloxForge

Current truth only. Per-release detail is in `CHANGELOG.md`; history through 0.24.0 is in
`docs/archive/STATE-through-0.24.0.md`, finished plans are in `docs/archive/PLAN-*.md`.

## Goal

Take an agent from "has Studio control" to "ships a working vertical slice" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.26.0 (pre-1.0; 1.0.0 is gated on the E2E weak-model benchmark). Committed locally, not yet
released: it goes out by the release path in `AGENTS.md`.

Last known-good release: v0.25.2.

- Commit `bc304621b355f3100cfcfcde371dfeca037f5fbd`; CI (run 48940486179), CodeQL and Release
  (run 48941568758) green on it; 0 open Dependabot and code-scanning alerts (checked 2026-12-15).
- Asset `RobloxForge-v0.25.2.zip`, 1,514,583 bytes, sha256
  `214a91587e850257331bdad6837d45484c51f928d897f6ec06e32c07a95ec3a5` (from the published `.sha256`).
- The tag was moved once: Release first ran on v0.25.2 at a69e92a (run 48929550622), then the tag
  was re-pointed to bc30462 and Release ran again. Never move a published tag again; a mistake gets a
  new patch version.

NEXT ACTION: release 0.26.0 by the path in `AGENTS.md` (push, CI and CodeQL green on the commit, tag,
then `Update.ps1 -SkipPull` and `rbforge doctor` on this PC). Tracked as PLAN O8.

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

# STATE - RobloxForge

Current truth only. Per-release detail is in `CHANGELOG.md` and Git.

## Goal

Take an agent from "has Studio control" to "ships the game that was asked for" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.27.0 (pre-1.0; 1.0.0 is gated on the E2E weak-model benchmark). Committed, not released: release it by
AGENTS.md "Release", then replace the block below.

Last known-good release: v0.26.4 (2026-12-18).

- Commit `d380e274574f81bc38c6e6305cf48f392d741dab`; local gate 387 passed, 0 failed; CI (run
  50412330460), CodeQL (run 50412330687) and Release (run 50412851782, first attempt) green on it;
  0 open Dependabot, code-scanning and secret-scanning alerts (checked 2026-12-18).
- Asset `RobloxForge-v0.26.4.zip`, 1,537,580 bytes, sha256
  `1912d26b5f63923bca8a6b569626e81b307097fe5378b1da6a4d090954bd19d4` (the re-downloaded asset equals
  the published `.sha256` and a local `build_release.py v0.26.4` rebuild).
- On this PC: `Update.ps1 -SkipPull` under Windows PowerShell 5.1 exit 0, then `rbforge --version`
  0.26.4 and `rbforge doctor --no-probe --json` with `failures` empty and every agent's skills
  `current` by content hash.
- v0.25.2's tag was moved once (a69e92a, then bc30462). Never move a published tag again; a mistake
  gets a new patch version.

NEXT ACTION: release 0.27.0. The open rows in `PLAN.md` wait on the owner.

## Build / run

```
python tests/run_tests.py                     # the gate, 4 processes (RBFORGE_TEST_ONLY=<text> for a subset,
                                              # RBFORGE_TEST_JOBS=1 for one process, RBFORGE_TEST_TIMES=1 for timings)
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
- `rokit add --global` (with or without `--force`) on a tool the global manifest already names: it never moves
  the version. `rokit update --global <owner/repo@version>` does; it refuses an id listed under two aliases.
- The Studio MCP handshake as proof that Studio is there: the launcher lists all tools with Studio closed.
- Specialists nested as `SKILL.md` inside the router: Hermes and Codex scan recursively and would list
  them again. They are `SPECIALIST.md`.

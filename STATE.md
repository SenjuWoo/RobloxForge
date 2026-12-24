# STATE - RobloxForge

Current truth only. Per-release detail is in `CHANGELOG.md` and Git.

## Goal

Take an agent from "has Studio control" to "ships the game that was asked for" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.27.2 (pre-1.0; 1.0.0 is gated on the E2E weak-model benchmark). Released.

Last release: v0.27.2 (2026-12-23).

- Commit `f6433365c00398d46dbff2145636d87215311be1`; CI, CodeQL and Release green on it; 0 open Dependabot,
  code-scanning and secret-scanning alerts (checked 2026-12-23).
- Asset `RobloxForge-v0.27.2.zip`, 1,270,048 bytes, sha256
  `48606ab2afc9ffa7daa1d6b4474bf827134114ee20dee316a2ae28527d8d0f24` (the re-downloaded asset equals the
  published `.sha256`).
- On this PC: `Update.ps1 -SkipPull` then `rbforge doctor`: every agent's skills `current`.
- v0.25.2's tag was moved once. Never move a published tag again; a mistake gets a new patch version.

NEXT ACTION: when Studio is free, run `rbforge capture` in Edit and in Play on a disposable place (first row under
"Still unverified"). The open rows in `PLAN.md` wait on the owner.

## Build / run

```
python tests/run_tests.py                     # the gate, up to 8 processes (RBFORGE_TEST_ONLY=<text> for a subset,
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

- 0.27.1 against a live Studio 0.751: `capture`, `collect_evidence`, `push` and `save` during Play are proven on
  doubles and against the installed Studio's own tool schemas only (no live Studio run). What
  `get_studio_state` lists during Play on 0.751 was not observed; both forms are handled.
- The engine facts added in 0.27.2 come from live projects and the creator docs; no Studio run of the forge
  repeated them. The guides mark the ones without a primary source as reported: the 190 ms drawing delay of
  replicated bodies, `VirtualInput` with Studio in the background, the 0.15 s wait after `WriteVoxels`,
  coarse terrain in Edit captures, clicking without the GUI inset.
- Weak-model end-to-end benchmark: no baseline-versus-Forge run yet. This gates 1.0.0.
- Published-place workflow (Open Cloud upload, live server): untested. `rbforge push` ran only against
  an unpublished disposable place.
- Multiplayer behaviour with more than one real client: untested (no multi-client automation by
  decision, DECISIONS #12).
- Mobile device testing (touch UI, memory, thermal): untested.
- Kimi MCP wiring is proven on fixtures and on a temp copy of a real Kimi Code `mcp.json`; a live Kimi
  session with the server enabled has not been run (PLAN O7).

## Dead ends

- An audit rule for `MouseDelta` read without delta time: the key code usually sits on an `InputBinding` in the
  place, not in the script that calls `GetState()`, so a source check cannot see the pair.
- One hardcoded Hermes skill root: it updated the wrong profile. Every profile is a root.
- Version stamps as proof of a current install: two patch releases with no skill change called 290
  copies stale. Content hashes decide.
- `rokit add --global` (with or without `--force`) on a tool the global manifest already names: it never moves
  the version. `rokit update --global <owner/repo@version>` does; it refuses an id listed under two aliases.
- "Edit is available" as proof that no playtest runs: Studio 0.751 keeps Edit usable during Play. Server or
  Client running decides (`live.is_playing`).
- The Studio MCP handshake as proof that Studio is there: the launcher lists all tools with Studio closed.
- Specialists nested as `SKILL.md` inside the router: Hermes and Codex scan recursively and would list
  them again. They are `SPECIALIST.md`.

# STATE - RobloxForge

Current truth only. Per-release detail is in `CHANGELOG.md` and Git.

## Goal

Take an agent from "has Studio control" to "ships the game that was asked for" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.29.0 (pre-1.0; 1.0.0 is gated on the end-to-end benchmark, PLAN O1).

Last release: v0.29.0 (2026-12-25).

- Commit `b0111cbc2b779926497fb8b545492df21bf62593`; CI, CodeQL and Release green on it; 0 open Dependabot,
  code-scanning and secret-scanning alerts (checked 2026-12-25).
- Asset `RobloxForge-v0.29.0.zip`, 1,580,366 bytes, sha256
  `7777e7a7b5a4fba4b71db66f0f5e555dbc0d8dbacc526329a88f18dff06d8c76` (the re-downloaded asset equals the
  published `.sha256`).
- On this PC: `rbforge skills install all` then `rbforge doctor`: every agent's skills `current`.
- v0.25.2's tag was moved once. Never move a published tag again; a mistake gets a new patch version.

NEXT ACTION: when Studio is free, the live pass of 0.28.0 on a disposable place (PLAN O11, list below). The other
open rows in `PLAN.md` wait on the owner.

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

- 0.28.0 has not touched a live Studio. Proven on doubles, under Lune, against the
  tool schemas of Studio 0.751 and against real Rojo 7.8.1 only. To run once on a disposable place:
  - `rbforge capture` in Edit and in Play; what `get_studio_state` lists during Play;
  - `rbforge push ALL` of a project with a Wally package, a `RunContext` script and a folder that became
    `init.luau`; whether text typed in an open script editor escapes the conflict guard (`Script.Source` against
    `ScriptEditorService`);
  - `rbforge save` on a saved, a never-saved and an unchanged place;
  - `servertest --timeout 300` (the polled form) and `exec --timeout`: does Studio stop code at the sent limit;
  - `rbforge evidence` then `receipt --inspected`;
  - the probes in Play: `console`, `perf`, `player-state`, `sound-audit` (with ids in scripts), `ui-audit` and
    `device-layout` under the device simulator, `walk-sweep` and `box-scan` over water and terrain,
    `capture-quality` restored after Stop;
  - the starter: typing an E in chat and in a TextBox must not press the action; one click, tap or ButtonX presses
    it once; `servertest --suite tests/suites.json --only smoke` twice in one Play leaves Coins and Power alone;
  - kit `movement-guard` against a real character; a `@Shared` require (expected to fail); switching devices with
    `StudioDeviceSimulatorService` during Play.
- 0.29.0: a capture with the display really asleep. Reading the display state ran on Windows with the screen on
  (`on`); the `off` answer and the black frame from Studio are doubles. Also from one project each: rays on own terrain
  slots, the colour of grass blades, vertex colours hidden by `SurfaceAppearance`.
- `Install.ps1 -Toolchain` downloading rokit on a machine without it: the hash check ran on a local zip only.
- Studio's Quick connect, and the POSIX launcher on macOS or Linux outside CI.
- The engine facts added in 0.27.2 come from live projects and the creator docs; no Studio run of the forge
  repeated them. The guides mark the ones without a primary source as reported: the 190 ms drawing delay of
  replicated bodies, `VirtualInput` with Studio in the background, the 0.15 s wait after `WriteVoxels`,
  coarse terrain in Edit captures, clicking without the GUI inset.
- End-to-end benchmark: no run with and without the forge yet. This gates 1.0.0.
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
- Holding a step list in the guides to steer an agent ("never skip steps", "build only step 1", "the owner plays:
  that is the gate"): agents followed it into half a game, and it caps better models. Facts, options, traps.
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

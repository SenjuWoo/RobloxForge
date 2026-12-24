# Roblox testing and debugging

## Bugs

Reproduce the exact behaviour, read the first error, inspect the state behind it, change the cause, and re-run
the same scenario. A gameplay fix is done when the failing scenario ran on the final state and the expected
result was seen. Symptoms and their probes: `debugging-playbook.md`.

Roblox's own skills cover breakpoints and call stacks (`rbx-debug`), test frameworks (`rbx-unit-test`), device
presets (`rbx-device-simulator-lua`), the MicroProfiler (`rbx-perf-profiling`) and scene health
(`rbx-scene-analysis`). Discover them with `list_roblox_skills`; routing by need: `assistant-skills.md`.

## What to unit-test and what to play

Use the project's own framework when it has one. Otherwise `rbforge check` runs Lune specs, and jest-lua (the
jsdotlua continuation) runs inside Studio or on Open Cloud. TestEZ is archived.

- Unit-test what is pure: calculations, inventory and economy rules, state machines, validation,
  serialization and migrations.
- Play what needs the engine: character motion, physics, UI interaction, remotes, spawn and respawn, NPCs,
  camera, replication.

## Source-controlled automation

For Rojo projects, `rojo-rbx/run-in-roblox` can run a place, model or script inside Studio and pipe the
output to stdout. It opens a Studio of its own, so it fits a build machine better than a window someone
is working in.

## Five kinds of check (use the cheapest that can catch the bug)

Booting Studio to discover a typo costs 10-30 seconds and thousands of tokens.

| Rung | Cost | Catches | How |
|---|---|---|---|
| 1 static | <1s | syntax, types, API typos, formatting | `rbforge check --scope static` |
| 2 unit | ms | economy/combat/inventory math, state machines | `rbforge check --scope unit` (Lune) |
| 3 structure | ms | missing project paths, unanchored geometry, client-side authority, `loadstring` | `rbforge check --scope structure` |
| 4 playtest | 10-30s | physics, remotes, spawn/respawn, UI interaction, camera | `start_stop_play` + subagent/playtest |
| 5 cloud regression | minutes | the whole suite on a real server build | Open Cloud Luau execution |

Run `rbforge check` (rungs 1-3) after every edit batch. It exits 0 only when every check ran and passed;
`incomplete` means a tool was missing and is not verified.

Only rung 4 proves a game *works*. Rungs 1-3 are how you stop wasting it.

## Rung 5: keep it to one task per run

Open Cloud's Luau execution endpoint creates a *session task*. Creating one per
module is how pipelines stall: the endpoint is rate-limited per account owner,
and a naive suite spends several task creations per run. Treat it as a release
gate, not a dev loop:

1. Build a test place with Rojo from `test.project.json`.
2. Upload it as a saved version of a dedicated test place.
3. Run the entire Jest-Lua / test suite **inside one** task creation:
   `require(ReplicatedStorage.DevPackages.Jest).runCLI(root, { ci = true }, { root })`
   with a generous timeout (up to 300s).
4. Poll the task to a terminal state and read `/logs?view=STRUCTURED`.

If you get `429 RESOURCE_EXHAUSTED`, stop creating tasks, back off, and report
the quota rather than retrying in a loop. Verify current limits in the docs
before designing a pipeline around them - they are not the same as the
documented per-minute figure, and they change.

## Geometry proofs (procedural worlds)

Screenshots miss floating props and blocked doorways. Two cheap Luau checks
catch them; templates live in `templates/studio/`.

- **Connectivity (`connectivity.luau`)** - union-find over every part a query sees
  in a model, joining parts whose boxes touch within a small margin
  (`GetPartBoundsInBox` with an include filter). Everything not in the largest
  component is "floating". Run it after every geometry change; target 0.
  Invisible text carriers are ignored when `CanCollide` and `CanQuery` are both
  false: `CanQuery` does nothing on a part that collides.
- **Route matrix (`route-matrix.luau`)** - `PathfindingService` from every
  entry point to every room/objective with the real agent size, from both
  approach directions. Report failures by label; target 0.
- **Census** - count the things the game depends on (prompts per
  `PromptKind`, gates, spawn pads) after a full server build. A builder that
  silently skips one room shows up here, not in a screenshot.

## Console triage: read the first error, not the loudest

1. `get_console_output` immediately after `start_stop_play`.
2. The **first** error is usually the cause; later ones are cascade. Stack
   traces in Studio show the throw site, not the origin - follow the data.
3. `nil` index errors are almost always a load-order problem. Check whether the
   profile/character actually existed when the code ran (see the
   `SetupPlayer`-after-profile rule in `architecture.md`).
4. "Infinite yield possible on X" means a `WaitForChild` for something the
   server never creates. Do not add a longer timeout; find the missing instance.
5. Re-run the *same* scenario after the fix. A different path proves nothing
   about the one that broke.

## Geometry tests run against a world that does not exist yet

A world built by a script is asynchronous. A route or clearance test fired immediately
after `start_stop_play` can report hundreds of failures that all mean "nothing has
been built yet". Start every geometry test with a bounded wait for the builder's ready
flag (`workspace:GetAttribute("WorldReady")`), then assert it.

Make the assertion carry the detail. `assert(#failures == 0, "6 checks failed")`
costs another whole play cycle to diagnose; embedding the first six failure
strings in the message turned that round trip into a five-second read.

## Prove what you see (no vision, weak vision, or a doubt)

A still image hides depth, scale and time, and vision models misread all three. When you cannot see, or an
image seems to show something odd, settle it with a measurement before you change anything or call it fine:

| Claim or doubt | Measure it with |
|---|---|
| "Something blocks this view", "what is that flat colour?" | `ray-all` from the capture's camera position to the point in question: every surface on the line, in order, including the ones raycasts skip |
| "The doorway is clear", "nothing is stuck in the wall" | `box-scan` on the region; `world-audit` for floating and intersecting pieces |
| "The scale looks right" | `scale-check`: heights as multiples of the avatar the game will use |
| "Players can walk there" | `walk-sweep` (holes, steps, steep ground), `wall-sweep` (visible but not solid) |
| "The UI fits and reads" | `ui-audit` on the running client, `gui-overflow` for world UI, `device-layout` for phone, tablet and console |
| "The animation plays", "it moves smoothly" | sample the part or bone CFrame and the track's `TimePosition` every `Heartbeat` in one `execute_luau`, return the series: a flat line is a frozen pose, a jump over about twice the median step is a hitch |
| "The effect fired" | count: instances before and after, `ParticleEmitter` parents, the sound's `IsPlaying` and `TimeLength` |
| "The fix changed the picture" | the same pinned pose twice (`camera-pin`), then compare the two files' pixels; different bytes alone prove nothing |

`video_capture` returns a file path plus `frame_times`; without video input, sample motion in Luau as above
or compare extracted frames. Report the numbers with the claim. What is left - whether it looks good - is
taste: say it is unjudged rather than guess.

## Count the HUD, do not just photograph it

A screenshot proves the HUD looks right; instance counts prove it finished
building. A HUD that stopped halfway still photographs as a HUD, and a failed
require leaves an empty PlayerGui that photographs as nothing at all. Report both:
`hud=true frames=467 labels=151`. If a count is zero, the module threw or never ran,
no matter how good the picture looks.

Read the errors the same way: `LogService:GetLogHistory()` on the Client
datamodel, filtered to `MessageError`, is the only cheap way to prove a client
script is clean without dumping the whole Studio console into context.

## Server tests must report themselves

`rbforge servertest` (`live.server_test`, and anything built on it) runs your file as a temporary
`Script` in a live Play session and waits for an attribute. The file has to write the verdict, on
`workspace` or on its own Script:

```lua
workspace:SetAttribute("RbforgeTest", ok and ("PASS " .. detail) or ("FAIL " .. detail))
-- or
script:SetAttribute("RbforgeTest", ok and ("PASS " .. detail) or ("FAIL " .. detail))
```

A file that merely `return`s a value reports nothing, and the runner says so at once:
`INVALID: the test never calls SetAttribute`. If you see `TIMEOUT`, check that the attribute name in the
test matches the one the runner passes (`test_attr`, default `RbforgeTest`).

What the runner does (all verified live, 2026-11-16):

- **Play first.** It asks `get_studio_state` before anything else; in Edit mode it refuses with
  `RBF-PLAY-001 start Play first` (exit 4) instead of a datamodel error.
- **Readiness.** `--ready "workspace.BootStage=players-wired"` waits until that attribute on that
  instance equals the value before the test starts, inside the same timeout. Not reached ->
  `NOT_READY ...`, a failure.
- **Long tests.** Up to 240 s the run is one tool call. Above that one call starts the Script, short ones
  ask for its result and the last destroys it, so `execute_luau`'s own limit cannot cut a run in half and
  leave its Script behind (offline against a session double).
- **Client tests.** `--dm Client` runs the file as a `LocalScript` in the local player's
  `PlayerScripts`.
- **Cleanup kills deferred work.** The runner destroys the test Script once the result is set.
  Destroying a Script kills every thread it started - `task.delay`, `task.spawn`, and deferred work
  the test triggered inside game code, such as a delayed body removal after a kill. `Parent = nil`
  and `Disabled = true` kill them too (all checked live). Keep test cleanup synchronous, or pass
  `--grace <seconds>` to wait after the result before destroying, or `--keep` to leave the Script
  (stopping Play discards it).
- **Suites.** `rbforge servertest --suite suites.json` runs every suite in one Studio session, prints
  one line per suite on stderr, emits the JSON report on stdout, and exits with the number of failed
  suites (a refused run, such as Edit mode, still exits with its error code):

```json
{"suites": [
  {"file": "tests/Combat.server.luau", "attr": "CombatTest", "timeout": 60},
  {"file": "tests/Hud.client.luau", "attr": "HudTest", "datamodel": "Client"},
  {"file": "tests/Ragdoll.server.luau", "attr": "RagdollTest", "grace": 3,
   "ready": "workspace.BootStage=players-wired", "name": "ragdoll cleanup"}
]}
```

Paths are relative to the manifest. `datamodel` is `Server` (default) or `Client`; `timeout`
defaults to 120.

## Streaks, flake numbers and failure context

A live suite that drives a bot through a fight is a sample, not a proof: one pass says it can pass.
Close a milestone on a streak, and keep the denominator.

```
rbforge servertest tests/BossKill.client.luau --dm Client --ready workspace.ServerReady=true \
    --timeout 480 --repeat 3 --restart          # three passes in a row, a fresh Play session each
rbforge servertest --suite tests/suites.json --repeat 2 --restart   # the whole manifest, twice
rbforge runs --text                             # every recorded run: rate, current and best streak
```

- **`--repeat N`** runs the test (or the whole `--suite`) N times in one Studio session and exits 0 only
  for N passes in a row. **`--restart`** stops Play, waits for Edit, starts Play and waits for the
  datamodels before every run, the first included (it starts Play from Edit), so no run inherits the
  previous one's enemies, loot or guard state. Without it the runs share one Play session.
- **The first failure ends the streak and leaves that Play session running.** The state that failed is
  the evidence; inspect it (probes, `execute_luau`, a capture) before you stop anything. `--keep-going`
  runs all N anyway and reports the best streak - use it to measure a rate, not to close a gate.
- **Every failed run keeps its console, read before anything stops Play.** Each run prints a marker
  line; on a FAIL, TIMEOUT or error the runner reads `get_console_output` from that marker on and puts
  the error lines and the last lines in the JSON report, with the whole text in a log file named by
  `console_log`. A one-line verdict such as "the chest is empty" is a symptom; the console beside it
  is usually the cause, and it is gone once Play stops.
- **The run ledger is the denominator.** Every CLI `servertest` run (single, suite or streak) appends
  one line per test to `RBFORGE_HOME/runs/<project>.jsonl` with the commit, a dirty flag, the outcome
  and the log path. `rbforge runs` (`--test`, `--last N`, `--text`) prints per test the runs, passes,
  pass rate, current streak and last failure: "cleared in 8 of 12 runs" is a query, not a memory.
  `--no-record` keeps a throwaway run out of it.

### Long runs: detach, snapshot, two sessions (field 2026-11)

- **A full manifest outlives a tool call.** `rbforge servertest --suite tests/suites.json --sessions 2
  --detach` returns a job id at once and runs the same command in the background (stdout, the JSON
  report, to `<job>.out.json`; progress lines to `<job>.log`). Follow it with
  `rbforge runs --job <id>` (running / done / died) or `rbforge runs --job <id> --wait` (blocks up to
  `--wait-timeout`, default 540 s; exit 124 means still running, call it again; otherwise the run's own
  exit code). `rbforge runs --jobs` lists recent jobs.
- **While a detached run holds Studio, everything else waits.** One StudioMCP process owns the
  connection; other `rbforge` live commands refuse with `RBF-STUDIO-004`, and `doctor` skips its probe.
  The forge cannot stop a direct MCP call from an agent: do not make one during the run either.
  A job killed hard can leave a lock whose pid Windows later reuses; `RBFORGE_IGNORE_JOB_LOCK=1`
  gets past it once, and `rbforge runs --jobs` shows whether any job is really running.
- **The run tests what was on disk when it started.** Test sources are read once when the manifest or
  file is loaded, each result carries the `source_sha256` it ran, and the report's `tested` block holds
  the commit, the dirty flag and the manifest digest read before the first run - so merging a branch
  mid-run changes neither what runs nor what the ledger says was tested.
- **Run one suite by name; cut the slow ones.** `--only combat,loot` runs those entries of a manifest (by
  name, file name, or file name without `.server.luau`); an unknown name is an error that lists the real
  ones. Every suite or streak run ends with a time budget on stderr (and `budget` in the JSON), slowest
  first: delete or split what tops it. A run whose timeouts add up past about nine minutes says to use
  `--detach` before it starts.
- **Release proof = two sessions on one save.** `--sessions 2` (the same as `--repeat 2 --restart`):
  the manifest runs, Play restarts on the same save slot, and the manifest runs again; persistence
  tests only prove anything on the second run (a suite that wrote in run 1 reads it back in run 2).
- **End every suite in a neutral state.** A character left holding, climbing or guarding fails the next
  suite. Release grips, guards and held keys in cleanup and assert an idle, standing character at the end;
  a bot exposes one `rest()`/release call the cleanup always makes.
- **Retry the intent, then assert.** An action issued while the last one is still recovering does nothing.
  Re-issue it for up to about 2 s before asserting it began; record a bot fight that runs past its budget
  as partial, not as a failure of the feature.

### Receipts: when someone asks for one

The run ledger (`rbforge runs`, with the tested commit) and the commit itself are the normal record. A receipt
ties a claim to one observation of one build:

```
rbforge evidence --test tests/Smoke.server.luau RbforgeTest --scenario "buy, then rejoin"
rbforge receipt "shop saves purchases" --observation <id> --inspected <sha256>
```

`evidence` collects the console, the test verdict and a screenshot, and returns the observation id, the image
path and its sha256. Open the image; `--inspected` takes the sha256 of the image you looked at.

### Release discipline (field 2026-11)

- The full manifest passes in two consecutive Play sessions on one test slot (`--sessions 2`).
- Never `save_place` while a test slot or a stage's changes are in the place: save with `rbforge save`
  (`--attrs QaSlot,Slot2 --prefixes Stage,Debug,Forge`), which runs the `save-check` probe and refuses
  with one message while anything is listed or Play runs; `--override REASON` saves anyway and puts the
  reason in the output. A direct MCP `save_place` bypasses it: do not use that one.
- Never write the live data store from Studio tests; slot or rename the store (`persistence.md`).
- One Studio instance (`studio-mcp.md`).

## Live-suite patterns (live 2026-11)

- **Suites change the world; order the manifest.** A suite that clears enemies, resets a profile
  or leaves the character in a guard state changes what the next one sees. Put the suite that asserts a
  fresh state (boot) first, and say in the manifest's names which suites leave the place changed:
  enemies a suite removed stay gone until Play restarts.
- **Client auto-behaviour fights server-side tests.** A guard the test raised on the server was
  dropped a frame later because the client controller releases the guard when the key is not
  held; the test timed out "waiting for the blocked hit". Give such controllers a Studio-only
  player attribute (`DebugHandsOff`) that the test sets and the controller honours only when
  `RunService:IsStudio()`, instead of weakening the test.
- **Walk the character the way the engine does.** Replacing an input module's `move` function moves
  nobody: the engine's control script drives the `Humanoid`. A client test that needs
  walking calls `humanoid:Move(direction)` from a `BindToRenderStep` callback bound after the
  input priority, then asserts the distance walked.
- **Prove persistence across a real Play restart.** A save read back in the same session proves
  little (caches, the same server). The manifest lists the persistence suite twice: last ("run 1
  of 2": build a profile through the real services, save, record a checksum and a mark), and first
  ("run 2 of 2": the new session loads it and compares). Stop and start Play between two manifest
  runs. Anything that resets the profile between the runs destroys the mark, so the evidence needs
  two consecutive runs.
- **Stage scenes, then let a bot play them.** A fight driven by MCP keystrokes is lost to tool-call
  latency: the enemies keep acting between two calls. Keep stage scripts in `tools/stage/` (or named
  stages in a dev service) that set the hour, the weather and the character's spot, and say in their
  output when they change difficulty. Then drive the scene with a Pilot (next section), not with
  keystrokes. A stage is a fixture, never proof of the thing it shortcuts. Order matters inside a
  stage too: a reset that wipes the profile must run before the step that marks the tutorial skipped.

## Thin QA: start with three checks

Live suites are slow and need upkeep. Start with three checks per phase and add one wherever it finds real
bugs (`rbforge templates qa-minimal`; the scaffold ships the manifest):

1. pure rules as Lune specs (`rbforge check`, seconds, no Studio) - most bugs belong here;
2. a server smoke run (boots, a character stands on the ground, no errors);
3. one client pilot driving the phase's new action through the player's own input.

The owner's play is the final acceptance and no automated run is reported as that. Do not stop to wait for
it: build the rest of the request and list what the owner has not played yet. A live suite earns its place on
what a spec cannot reach (replication, physics, a real remote round trip); delete one when it stops finding
bugs. Bots and pilots are smoke tests: they prove the path runs, not that it plays well; balance lives in
a Lune model on the game's own config (`rbforge templates balance`) and in telemetry from the owner's
playtests (`rbforge telemetry`).

## Proving it in one Studio instance (live 2026-11)

Multi-client tests (`StudioTestService:ExecuteMultiplayerTestAsync`, Test -> "Server & Clients") open extra
Studio windows on the user's screen, so the forge does not start them; ask before opening windows. Everything
below proves multiplayer, input-driven and long-timer behaviour inside one Play session.

**QA slots: a disposable save that cannot touch the owner's.** A Studio-only attribute set in Edit
before Play (`ServerStorage.QaSlot`) picks the save: `"mem"` reads and writes nothing (an in-memory
store), `"t-<task>"` gives a fresh save that still persists across Play restarts, unset is the owner's
own returning character. The refusal lives in the code every test goes through: with no slot set,
`DataService.wipe` returns false and the dev reset returns nil, so no suite can replace the owner's
save. Slot the shared-world documents the same way (a key suffix `@<slot>`), and refuse `save_place`
while a slot or a stage's Edit changes are in the place.

**Puppets: the second to eighth player.** Make services take a `Who`: a connected `Player` or an actor
table with the same four fields services read (`UserId`, `Parent`, `Character`, how to message it) and
an inbox in place of a client. A puppet then fights, trades, loots and dies through the same code path
as a player, and what a client would have been sent lands in `actor.inbox` for the suite to assert.
Drive a puppet by calling the function a remote handler calls after validation; prove the handler's
validation separately with hostile arguments (wrong types, out of range, stale request id, another
actor's id). Every multi-party feature gets: the happy path, each party cancelling at each step, one
party leaving at each step, the same request twice, and a conserved-totals check (items and currency
across every pack, mailbox and document before and after).

**The Pilot: real input without a person.** A Studio-only client module that reads only what a player
can see (positions, replicated state attributes, prompts) and acts only through the player's own
routes:

- buttons through the authored input actions: `InputBinding:Fire(state)` on a binding whose `Type` is
  `Enum.InputBindingType.Scriptable` (`InputAction:Fire` is marked deprecated in the reference);
- walking through `Player:Move(direction, relativeToCamera)` from a render step bound after the stock
  control script. Measured: firing the `Move` action alone set its state and moved nobody (0.00 studs
  in a second); `Player:Move` walked 19.0 studs;
- looking through the look-stick action the camera already reads;
- raw keys and clicks, where the binding itself is under test, through `VirtualInput` (below).

It never calls a remote, a service or `Humanoid:MoveTo`. Give it policies: a careful one (guards what
is telegraphed, parries what it can see, heals when hurt) and a reckless one (never defends). The two win
rates are a difficulty reading you can repeat at every commit: decide what they should be for this fight (an
early one may let the reckless policy win) and watch them move. Know
its limits (straight-line walking, weaker than a person against several enemies) and write them down.
A client suite requires the Pilot from `PlayerScripts` and asks the server for fixtures through a
Studio-only `RemoteFunction`.

**`VirtualInput`: hardware-like input from a client script.** `UserInputService:CreateVirtualInput()` returns
an object whose events are processed like real ones, for testing only. Every method throws over Roblox's own
UI and while another DataModel owns the input (docs). Whether Studio must be the window in front depends on
the input type:

| Method | With Studio in the background |
|---|---|
| `SendKey`, `SendMouseButton` | reached the game's own controls (reported 2026-12, not reproduced here) |
| `SendMousePosition` | arrived (reported 2026-12, not reproduced here) |
| `SendMouseDelta` | throws "cursor is not locked": it needs a locked cursor (docs), and Studio does not lock it while another window is in front (reported 2026-12). Mouse-look tests need Studio in front |
| `SendPointerAction` (wheel, pan, pinch), `SendTextInput`, `SendTouch` | not tested |

To click a `GuiObject`, set `ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets` and pass a point from its
`AbsolutePosition` as it is (docs). Studio in the background runs at about 15 fps: take no timings there.

**A game Clock for anything longer than a minute.** Weather, respawns, cooldowns, crops, daily
rewards: read `Clock.now()` (server time plus a skip held in a workspace attribute, so clients agree),
not `os.clock()`. A suite calls `Clock.advance(86400)` instead of waiting a day. Keep animation and
sky stamps on raw server time: they are measured in frames and must not jump. Without `game` (under
Lune) the Clock keeps the skip in a local, so pure rules can be specced with time moving.

**Fixtures that outlive the test.** Threads a `servertest` script starts die when it reports (see the
cleanup rule above). A fixture that must keep running (a wave that respawns on a timer, a staged event)
lives in a dev service, driven from a connection the service owns, and the test only
asks for it by name. `rbforge templates dev-bridge` is that service: a Studio-only BindableFunction in
`ServerStorage` whose handler runs in the bridge script. Live 2026-12-02: a loop the test started stopped
at its first tick when the test reported; the same loop started through the bridge kept ticking (3 -> 11
over four seconds).

**The proof ladder, cheapest first:** Lune spec (pure rules, shared state on an in-memory port, the
Clock advanced) -> server suite with puppets -> client suite with the Pilot -> capture inspected ->
the owner plays it. Use the cheapest rung that can actually fail for the thing claimed.

## When a bot-driven suite fails (field 2026-11)

- **Every guarded server handler returns a refusal reason, and Studio can read it.** An interaction
  handler that checks tag, handler, living body and distance and then does nothing on a miss leaves
  "the bot pressed the prompt, nothing happened" a guess between several causes. Make `check` return
  `(ok, reason)` (it already exists for tests), and in Studio only publish the last refusal on the
  player (`player:SetAttribute("LastRefusal", reason .. " " .. kind)`, guarded by
  `RunService:IsStudio()`), or `warn` it. A suite prints that attribute in its FAIL line. A shipped game
  stays quiet; the test gets the reason for free.
- **Assert the design's outcome, not a proxy for it.** Say the design is "opening takes what fits; the
  rest stays in the container". A suite that asserts "the container is gone" is wrong whenever the pack
  cannot hold everything (for example a stack already at its cap for an item the loot rolled). Assert
  what the player received (pack and purse before and after), and treat the container's removal as a
  separate, conditional fact. With random loot such a proxy can pass one run and fail the next for a
  reason that is not a bug.
- **Fixtures rebuild the world a player would have, not a refilled one.** A stage that respawns every
  encounter also brings back ones the player had already cleared, and they join the next fight, which then
  looks "too hard". A stage that jumps the character forward clears what a player would have cleared on
  the way and leaves the rest at its own numbers. Say in the stage's output which encounters it removed.
- **Bot navigation hygiene.** Before backing off, dodging or retreating, probe for ground in that
  direction (a short downward raycast a few studs out); in melee keep solid ground behind it. When a
  ledge or a drop sits between the bot and its target, give up after a few seconds and return
  `unreachable` instead of walking into the drop: a stalemate at a cliff edge is a fixture problem, not
  a fight lost. Heal only when no attacker is within reach. Before pressing a world prompt, release any
  combat lock (it turns the body back toward the old foe) and face the prompt (prompts often need the
  thing in front of the eyes).
- **Tuning without a streak is a design question.** When repeated tuning of one encounter does not give a
  streak, record the numbers (runs, passes, how each failure ended), move the gate's suite past the
  encounter with a named stage, keep the encounter as a measurement suite outside the manifest, and take
  the evidence to the owner. Lowering the enemy or raising the player to make a test pass changes the game
  to fit the bot.
- **Read a clean kill as a clean kill.** When the gate's last step fails after the hard part passed,
  the hard part is not the bug. Diagnose the last step on its own (the console of that run, the
  refusal reason) before running the whole fight again.

## Place test units at their own level

A ground ray cast from high above a spawn point lands on whatever is on top: roofs, beams,
canopies. A unit spawned there walks off the edge and falls out of the map, and the test fails in a
way that looks like an AI bug. Cast a short ray at the unit's own level (start a few studs above the
intended floor, not at the sky) and set `RespectCanCollide = true` so trigger volumes and decorative
non-collidable parts are ignored:

```lua
local params = RaycastParams.new()
params.ExcludeInstances = { unit }
params.RespectCanCollide = true
local hit = workspace:Raycast(spawnPos + Vector3.new(0, 4, 0), Vector3.new(0, -12, 0), params)
```

## The MCP sandbox has its own `require` cache

Code executed through the MCP's Luau sandbox gets a **separate module cache** from the running server.
`require(ServerScriptService.Systems.DataManager)` there returns a fresh copy: it answers an empty
`Profiles` table even while the game's HUD shows a loaded profile, and mutations you make in the
sandbox are invisible to the game. So:

- A test that needs live server state (a profile, an assigned plot, a spawned enemy) must run as a
  real `Script` in `ServerScriptService`, not through the sandbox.
- Do not diagnose "the game is broken" from a sandbox read of module state. Cross-check with
  something the game writes: a `leaderstats` value, a workspace attribute, or the HUD text.
- To read or set live module state without writing a test: `rbforge exec FILE --shared` (Play) runs the
  file as a temporary Script inside the game and prints what it returns (a table is written out); or call the game's own dev
  bridge from a plain exec (`ServerStorage.DevBridge:Invoke("get", "coins")`, kit `dev-bridge`). Live
  2026-12-02: the exec copy of a counter read 0 while the bridge, invoked from the same exec, read the
  game's 2. `rbforge exec` prints a note on stderr whenever the file calls `require`.

Creating a Script and setting its `Source` in the Server datamodel works from the sandbox (live 2026-11-16);
that is how `servertest` injects a test. If a build refuses it (`lacking capability PluginOrOpenCloud`), push
the test from disk with `rbforge push` before Play starts.

## A cold-start `NoPath` can be a navmesh bake - but it is still a failure if it persists

`PathfindingService` bakes asynchronously, so a route computed the instant the world signals ready can
answer `Enum.PathStatus.NoPath` even though the geometry is fine. To keep this honest:

- **Wait for the world's own ready signal first** (an attribute the builder sets after the last part
  exists), then start the clock.
- **Retry a bounded, configurable number of times** (12 attempts x 0.5 s was enough on a mid-size map);
  log the attempt that first succeeded so the budget stays evidence-based.
- **After the window, `NoPath` is a real defect**, reported with the start/end positions and the
  attempt count - never silently downgraded to a pass. A geometry regression and a slow bake look
  identical on the first frame and completely different after the window.

Measure the budget on a cold Play: a server where the route was computed before answers at once.

## A clean static pass is not a working game

`rbforge check` passing means formatting, lint and types are clean. It says nothing about network
ownership, multiplayer authority, mobile layout, or frame time. Evidence for those comes from a played
session: a test that exercises the remotes, a capture at the target resolution, and a MicroProfiler
run when performance is claimed. Report them separately; a green gate does not stand in for one.

# Roblox testing and debugging

## Evidence-first bug loop

1. Reproduce the exact behavior.
2. Read Output / error text.
3. Identify script, line, state, or event path.
4. Inspect the actual source/state.
5. Form one concrete hypothesis.
6. Apply the smallest useful fix.
7. Re-run the same scenario.
8. Remove temporary debug spam.
9. Verify nearby regression risks.

Do not replace three scripts because one nil error appeared.

## Roblox built-in Assistant skills

The current Studio Assistant documents Roblox-maintained skills. If the official
Studio MCP exposes `get_roblox_skill` (list them with `list_roblox_skills`), use these specialized capabilities when they
fit instead of manually reinventing them:

- `rbx-debug` — breakpoints, call stacks, locals/thread state.
- `rbx-unit-test` — framework detection and Luau unit-test workflow.
- `rbx-device-simulator-lua` — device presets/orientation/UI capture.
- `rbx-perf-profiling` — MicroProfiler interpretation.
- `rbx-scene-analysis` — scene/memory/rendering health.
- `rbx-docs-search` — authoritative Roblox docs.

Always discover current availability; names/capabilities can change.

## Unit testing policy

Use existing project framework first.

Current useful options include:
- Roblox/Jest Roblox (Roblox-maintained read-only mirror / internal lineage),
- jsdotlua/jest-lua community continuation,
- a tiny built-in harness for small pure modules.

TestEZ is historically common but archived; do not install it as the automatic modern default.

Unit-test:
- pure calculations,
- inventory/economy rules,
- state machines,
- validation,
- serialization/migrations.

Playtest:
- character motion,
- physics,
- UI interaction,
- remotes,
- spawn/respawn,
- NPC behavior,
- camera,
- networked gameplay.

## Source-controlled automation

For Rojo projects, `rojo-rbx/run-in-roblox` can run a place/model/script inside
Studio and pipe output to stdout/stderr. It is useful for deterministic CI-style
Studio tests when the project shape fits it.

Do not install it for a Studio-native prototype unless automation justifies it.

## Completion

A gameplay fix is complete only when the failing scenario is exercised in the
final state and the expected result is observed.

## The five-rung ladder (cheapest check that can catch the bug)

Booting Studio to discover a typo costs 10-30 seconds and thousands of tokens.
Escalate only as far as you must:

| Rung | Cost | Catches | How |
|---|---|---|---|
| 1 static | <1s | syntax, types, API typos, formatting | `rbforge check --scope static` |
| 2 unit | ms | economy/combat/inventory math, state machines | `rbforge check --scope unit` (Lune) |
| 3 structure | ms | missing project paths, unanchored geometry, client-side authority, `loadstring` | `rbforge check --scope structure` |
| 4 playtest | 10-30s | physics, remotes, spawn/respawn, UI interaction, camera | `start_stop_play` + subagent/playtest |
| 5 cloud regression | minutes | the whole suite on a real server build | Open Cloud Luau execution |

Run `rbforge check` (rungs 1-3) after every edit batch. It exits 0 only when
everything that could run, passed; `incomplete` means a tool was missing, and an
agent must not report that as verified.

Rung 4 is the only rung that proves a game *works*. Rungs 1-3 are how you stop
wasting it.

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
  silently skips one plot shows up here, not in a screenshot.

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

The world builder is asynchronous. A route or clearance test fired immediately
after `start_stop_play` reports hundreds of failures that all mean "nothing has
been built": 126 failures across five plots in one run, zero after the same test
waited for `workspace:GetAttribute("WorldReady")`. Start every geometry test
with a bounded wait for the ready flag, then assert it.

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
building. A third-person HUD that stopped halfway still photographs as a HUD, and
a failed require leaves an empty PlayerGui that photographs as nothing at all.
Report both every time: `hud=true frames=467 labels=151`, `visor panes=6`,
`drone parts=12`. If a count is zero, the module threw or never ran, no matter
how good the picture looks.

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

A file that merely `return`s a value reports nothing: it was silently a 120 s `TIMEOUT`, which reads
as "the test hung" instead of "the test never reported". The runner returns
`INVALID: the test never calls SetAttribute` immediately - if you see `TIMEOUT`, check that the
attribute name in the test matches the one the runner passes (`test_attr`, default `RbforgeTest`).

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
  `console_log`. A one-line verdict such as "the sack is taken" is a symptom; the console beside it
  is usually the cause, and it is gone once Play stops.
- **The run ledger is the denominator.** Every CLI `servertest` run (single, suite or streak) appends
  one line per test to `RBFORGE_HOME/runs/<project>.jsonl` with the commit, a dirty flag, the outcome
  and the log path. `rbforge runs` (`--test`, `--last N`, `--text`) prints per test the runs, passes,
  pass rate, current streak and last failure: "cleared in 8 of 12 runs" is a query, not a memory.
  The ledger is memory, not proof; a receipt (`rb_collect_evidence`) is the proof. `--no-record` keeps
  a throwaway run out of it.

### Long runs: detach, snapshot, two sessions (field 2026-11, 35 live suites)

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
- **End every suite in a neutral state.** A suite that left the hero climbing failed the next one.
  Release grips, guards and held keys in cleanup and assert an idle, standing hero at the end;
  a bot exposes one `rest()`/release call the cleanup always makes.
- **Retry the intent, then assert.** A swing helper asserted "the cut starts" while the attacker was
  still recovering from the last one. Re-issue the action for up to about 2 s before asserting it
  began; record a bot kill that runs past its budget (about 200 s for a boss) as partial, not as a
  failure of the feature.
- **No receipt per task by default.** A production project wrote a receipt file per task and restamped
  them when commits moved; the owner of the abandoned rebuild named that overhead as a reason to stop.
  The run ledger (`rbforge runs`, with the tested commit) and the commit itself are the record; write a
  receipt only when someone asks for one. (0.23.0 shipped a receipt template; 0.24.0 removed it.)

### Release discipline (field 2026-11)

- The full manifest passes in two consecutive Play sessions on one test slot (`--sessions 2`).
- Never `save_place` while a test slot or a stage's changes are in the place: save with `rbforge save`
  (`--attrs QaSlot,Slot2 --prefixes Stage,Debug,Forge`), which runs the `save-check` probe and refuses
  with one message while anything is listed or Play runs; `--override REASON` saves anyway and puts the
  reason in the output. A direct MCP `save_place` bypasses it: do not use that one.
- Never write the live data store from Studio tests; slot or rename the store (`persistence.md`).
- One Studio instance (`studio-mcp.md`).

## Live-suite patterns from a second production project (live 2026-11)

- **Suites change the world; order the manifest.** A suite that clears enemies, resets a profile
  or leaves the hero in a guard state changes what the next one sees. Put the suite that asserts a
  fresh state (boot) first, and say in the manifest's names which suites leave the place changed
  (after a full run the valley was empty of enemies until Play restarted).
- **Client auto-behaviour fights server-side tests.** A guard the test raised on the server was
  dropped a frame later because the client controller releases the guard when the key is not
  held; the test timed out "waiting for the blocked hit". Give such controllers a Studio-only
  player attribute (`DebugHandsOff`) that the test sets and the controller honours only when
  `RunService:IsStudio()`, instead of weakening the test.
- **Walk the character the way the engine does.** Replacing an input module's `move` function did
  not move the hero: the engine's control script drives the `Humanoid`. A client test that needs
  walking calls `humanoid:Move(direction)` from a `BindToRenderStep` callback bound after the
  input priority, then asserts the distance walked.
- **Prove persistence across a real Play restart.** A save read back in the same session proves
  little (caches, the same server). The manifest lists the persistence suite twice: last ("run 1
  of 2": build a profile through the real services, save, record a checksum and a mark), and first
  ("run 2 of 2": the new session loads it and compares). Stop and start Play between two manifest
  runs. Anything that resets the profile between the runs destroys the mark, so the evidence needs
  two consecutive runs.
- **Stage scenes, then let a bot play them.** A fight driven by MCP keystrokes is lost to tool-call
  latency: a hero idling in an enemy camp's sight died in about ten seconds, and every later attempt
  depended on timing the agent does not control. Keep stage scripts in `tools/stage/` (or named
  stages in a dev service) that set the hour, the weather and the hero's spot, and say in their
  output when they change difficulty. Then drive the scene with a Pilot (next section), not with
  keystrokes. A stage is a fixture, never proof of the thing it shortcuts. Order matters inside a
  stage too: a reset that wipes the profile must run before the step that marks the tutorial skipped.

## Thin QA: three checks per phase

The rebuild of a large action game was abandoned partly over test overhead: about thirty live suites,
receipts and restamping for every task. Per phase, keep three checks (`rbforge templates qa-minimal`; the
scaffold ships the manifest):

1. pure rules as Lune specs (`rbforge check`, seconds, no Studio) - most bugs belong here;
2. a server smoke run (boots, a character stands on the ground, no errors);
3. one client pilot driving the phase's new action through the player's own input.

Then the owner plays it; that is the gate, and automation never closes it. Add a live suite only for what
a spec cannot reach (replication, physics, a real remote round trip) and delete one when it stops finding
bugs. Bots and pilots are smoke tests: they prove the path runs, not that it plays well; balance lives in
a Lune model on the game's own config (`rbforge templates balance`) and in telemetry from the owner's
playtests (`rbforge telemetry`).

## Proving it in one Studio instance (second production project, live 2026-11)

The owner of that project works in one Studio window and forbade anything that opens more: no
`StudioTestService:ExecuteMultiplayerTestAsync`, no Test -> "Server & Clients", no second copy of the
place. Everything below makes multiplayer, input-driven and long-timer behaviour provable inside the one
Play session anyway. Ask the owner before opening windows; never assume.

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
is telegraphed, parries what it can see, heals when hurt) and a reckless one (never defends). A fight
only the careful policy wins is tuned right, one the reckless policy wins is too easy, one the careful
policy loses three times in five is too hard - a difficulty oracle you can rerun at every commit. Know
its limits (straight-line walking, weaker than a person against several enemies) and write them down.
A client suite requires the Pilot from `PlayerScripts` and asks the server for fixtures through a
Studio-only `RemoteFunction`.

**`VirtualInput`: hardware-like input from a client script.** `UserInputService:CreateVirtualInput()` returns
an object whose events are processed like real ones, for testing only. Every method throws over Roblox's own
UI and while another DataModel owns the input (docs). Whether Studio must be the window in front depends on
the input type:

| Method | With Studio in the background |
|---|---|
| `SendKey`, `SendMouseButton` | reached the game's own controls: 12 scripted fights in one project (reported 2026-12, not reproduced here) |
| `SendMousePosition` | arrived in a probe of the same project (reported 2026-12, not reproduced here) |
| `SendMouseDelta` | throws "cursor is not locked": it needs a locked cursor (docs), and Studio does not lock it while another window is in front (reported 2026-12). Mouse-look tests need Studio in front |
| `SendPointerAction` (wheel, pan, pinch), `SendTextInput`, `SendTouch` | not tested |

To click a `GuiObject`, set `ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets` and pass a point from its
`AbsolutePosition` as it is (docs). Studio in the background runs at about 15 fps: take no timings there.

**A game Clock for anything longer than a minute.** Weather fronts, respawns, cooldowns, crops, jail
terms: read `Clock.now()` (server time plus a skip held in a workspace attribute, so clients agree),
never `os.clock()`. A suite calls `Clock.advance(86400)` instead of waiting a day. Keep animation and
sky stamps on raw server time: they are measured in frames and must not jump. Without `game` (under
Lune) the Clock keeps the skip in a local, so pure rules can be specced with time moving.

**Fixtures that outlive the test.** Threads a `servertest` script starts die when it reports (see the
cleanup rule above). A fixture that must keep running (enemies thrown down a stair every nine seconds,
a staged event) lives in a dev service, driven from a connection the service owns, and the test only
asks for it by name. `rbforge templates dev-bridge` is that service: a Studio-only BindableFunction in
`ServerStorage` whose handler runs in the bridge script. Live 2026-12-02: a loop the test started stopped
at its first tick when the test reported; the same loop started through the bridge kept ticking (3 -> 11
over four seconds).

**The proof ladder, cheapest first:** Lune spec (pure rules, shared state on an in-memory port, the
Clock advanced) -> server suite with puppets -> client suite with the Pilot -> capture inspected ->
the owner plays it. Use the cheapest rung that can actually fail for the thing claimed. A receipt
names the commit it proved; a small script can refuse a receipt whose `src`/`tests` files differ
between that commit and `HEAD`.

## When a bot-driven suite fails (field 2026-11, a production milestone)

A boss-fight suite needed three passes in a row and cost several sessions. What it taught, in the
order an agent meets it:

- **Every guarded server handler returns a refusal reason, and Studio can read it.** An interaction
  handler that checked tag, handler, living body and distance and then did nothing on a miss left
  "the bot pressed Take, the sack stayed" a guess between several causes. Make `check` return
  `(ok, reason)` (it already exists for tests), and in Studio only publish the last refusal on the
  player (`player:SetAttribute("LastRefusal", reason .. " " .. kind)`, guarded by
  `RunService:IsStudio()`), or `warn` it. A suite prints that attribute in its FAIL line. A shipped game
  stays quiet; the test gets the reason for free.
- **Assert the design's outcome, not a proxy for it.** The design said "opening takes what fits; the
  rest stays in the sack". The suite asserted "the sack is gone", which is false whenever the pack
  cannot hold everything (for example a stack already at its cap for an item the loot rolled). Assert
  what the player received (pack and purse before and after), and treat the container's removal as a
  separate, conditional fact. With random loot such a proxy can pass one run and fail the next for a
  reason that is not a bug.
- **Fixtures rebuild the world a player would have, not a refilled one.** A stage that respawned
  every camp brought back a camp on the road the hero had already cleared; its archers shot the hero in
  the back for the whole next fight, and the fight looked "too hard". A stage that jumps the hero
  forward clears what a player would have cleared on the way and leaves the rest at its own numbers.
  Say in the stage's output which encounters it removed.
- **Bot navigation hygiene.** Before backing off, dodging or retreating, probe for ground in that
  direction (a short downward raycast a few studs out); in melee keep solid ground behind it. When a
  ledge or a drop sits between the bot and its target, give up after a few seconds and return
  `unreachable` instead of walking into the drop: a stalemate at a cliff edge is a fixture problem, not
  a fight lost. Heal only when no attacker is within reach. Before pressing a world prompt, release any
  combat lock (it turns the body back toward the old foe) and face the prompt (prompts often need the
  thing in front of the eyes).
- **Give tuning a budget.** After three tuning attempts on one encounter without a streak, stop
  tuning: record the numbers (runs, passes, how each failure ended), move the gate's suite past the
  encounter with a named stage, keep the encounter as a measurement suite outside the manifest, and
  take it to the owner as a design question with the evidence. Do not lower the enemy or raise the
  hero to make a test pass; that changes the game to fit the bot.
- **Read a clean kill as a clean kill.** When the gate's last step fails after the hard part passed,
  the hard part is not the bug. Diagnose the last step on its own (the console of that run, the
  refusal reason) before running the whole fight again.

## Place test units at their own level

A ground ray cast from high above a spawn point lands on whatever is on top: roofs, crane beams,
canopies. A unit spawned there walks off the edge and falls out of the map, and the test fails in a
way that looks like an AI bug. Cast a short ray at the unit's own level (start a few studs above the
intended floor, not at the sky) and set `RespectCanCollide = true` so trigger volumes and decorative
non-collidable parts are ignored:

```lua
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
params.FilterDescendantsInstances = { unit }
params.RespectCanCollide = true
local hit = workspace:Raycast(spawnPos + Vector3.new(0, 4, 0), Vector3.new(0, -12, 0), params)
```


## The MCP sandbox has its own `require` cache

Code executed through the MCP's Luau sandbox gets a **separate module cache** from the running server.
`require(ServerScriptService.Systems.DataManager)` there returns a fresh copy: it answers an empty
`Profiles` table even while the game's HUD shows a loaded profile, and mutations you make in the
sandbox are invisible to the game. Two consequences:

- A test that needs live server state (a profile, an assigned plot, a spawned enemy) must run as a
  real `Script` in `ServerScriptService`, not through the sandbox.
- Do not diagnose "the game is broken" from a sandbox read of module state. Cross-check with
  something the game writes: a `leaderstats` value, a workspace attribute, or the HUD text.
- To read or set live module state without writing a test: `rbforge exec FILE --shared` (Play) runs the
  file as a temporary Script inside the game and prints what it returns (a table is written out); or call the game's own dev
  bridge from a plain exec (`ServerStorage.DevBridge:Invoke("get", "coins")`, kit `dev-bridge`). Live
  2026-12-02: the exec copy of a counter read 0 while the bridge, invoked from the same exec, read the
  game's 2. `rbforge exec` prints a note on stderr whenever the file calls `require`.

An earlier Studio build refused `Script.Source` from the sandbox in Play mode
(`cannot read 'Source' (lacking capability PluginOrOpenCloud)`). Re-checked 2026-11-16: creating a
Script and reading or setting its `Source` in the Server datamodel works, which is how `servertest`
injects a test. If your build refuses it, push the test from disk (Rojo mapping + `rb_studio_push`)
before Play starts.

## A cold-start `NoPath` can be a navmesh bake - but it is still a failure if it persists

`PathfindingService` bakes asynchronously, so a route computed the instant the world signals ready can
answer `Enum.PathStatus.NoPath` even though the geometry is fine. Two rules keep this honest:

- **Wait for the world's own ready signal first** (an attribute the builder sets after the last part
  exists), then start the clock.
- **Retry a bounded, configurable number of times** - 12 attempts x 0.5 s was measured sufficient for
  six plots on one map; log the attempt that first succeeded so the budget stays evidence-based.
- **After the window, `NoPath` is a real defect**, reported with the start/end positions and the
  attempt count - never silently downgraded to a pass. A geometry regression and a slow bake look
  identical on the first frame and completely different after the window.

Do not assume "it becomes available after a couple of minutes" - that observation came from a warm
server where the route had been computed before. Measure on a cold Play, then set the budget.

## A clean static pass is not a working game

`rbforge check` passing means formatting, lint and types are clean. It says nothing about network
ownership, multiplayer authority, mobile layout, or frame time. Evidence for those comes from a played
session: a test that exercises the remotes, a capture at the target resolution, and a MicroProfiler
run when performance is claimed. Report them separately, and never let a green gate stand in for one.

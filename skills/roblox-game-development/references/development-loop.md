# Roblox development loop: prove a loop, then build the rest on it

The fastest path to a finished Roblox game is proving one complete loop in Studio, then building the
rest of the request on it system by system. The slices below are the **first checkpoint** per genre,
not the size of the game: when the request asks for more, stopping there is unfinished work.

## From one sentence to a proven loop

Inspect the current place (it may not be a blank Baseplate) and state the player loop in one sentence. Pick
the first playable slice that proves it and decide who owns what: server truth, client input and
presentation, shared contracts. Build it, play the actual scenario, read the console and look at the
viewport, and fix the first real failure. When the slice is proven, take the next system from the request.

## Obby slice

Spawn -> 2-3 obstacles -> checkpoint -> die -> respawn at checkpoint -> finish.

Prove checkpoint/respawn before building the other 50 stages.

## Simulator slice

Perform action -> server validates -> server grants reward -> UI reflects truth ->
buy one upgrade -> upgrade changes action/reward -> repeat.

Pets, rebirths and shops go on top once this loop works.

## Tycoon slice

Claim plot -> obtain currency -> buy one button -> one machine appears ->
machine changes income -> UI updates -> reset/rejoin behavior understood.

## Combat/RPG slice

Spawn -> acquire/equip one ability -> attack one NPC -> server validates hit ->
damage applies -> NPC dies -> reward granted -> respawn/reset works.

## Round game slice

Lobby -> minimum players/solo test override -> intermission -> map/round start ->
win condition -> round cleanup -> results -> return to lobby.

## UI-heavy game slice

Open screen -> perform one meaningful action -> server accepts/rejects ->
UI shows authoritative result -> resize/device check -> close/reopen retains expected state.

## Before the next major system

Know what already works and what proves it, what new player loop the system adds, and how it will be tested. A
broken loop under a new system is harder to find later than now.

## Delegating build work

With more than one agent, a long project goes faster when each takes work it can finish from a complete
brief, and slower when they collide (field 2026-11):

| Work | Hand it to | The brief carries |
|---|---|---|
| "Where is X used?", call sites before a refactor | a search agent | the names, the folders, "paths and line numbers only" |
| an API, limit or release note to look up | a research agent | the exact question, the primary sources allowed; the answer is recorded with its source |
| a pure-rules module and its Lune spec from a written spec section | a build agent | the spec section, the file paths, an existing rules module as the shape, the spec command to pass; "do not touch Studio" |
| content tables, Blender pack scripts, changelog text | any agent | the source section, the type or schema it must satisfy, the command that checks it |
| anything that calls Studio: push, Play, suites, captures, builders, saving the place | the session that holds Studio, one call at a time | - |

- Workers get disjoint paths and never the integrator's files (the server and client entry scripts and
  the loader's service list, the remote registry, the profile schema, the suite manifest, the asset id
  table). One integrator makes those edits after the merge.
- Remove a merged agent worktree (`git worktree remove`, then delete the branch): `rbforge check` skips
  nested work trees, but stale copies still confuse editors and searches.
- A suite run snapshots its test sources at start, so a branch merged during it changes only the next run.
- A worker returns a diff plus the command that proves it; the integrator runs that command itself
  before accepting.
- One Studio takes one caller at a time: two agents driving it change the state under each other.
- If delegation fails, do the work inline and move on.

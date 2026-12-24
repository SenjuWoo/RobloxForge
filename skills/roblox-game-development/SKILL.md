---
name: roblox-game-development
description: Use for any Roblox game or Roblox Studio work - building, fixing, testing, reviewing. Luau, obby, tycoon, simulator, UI/HUD, combat, NPCs, pathfinding, DataStore saves, RemoteEvent security, monetization, game passes, physics, vehicles, animation, teleport, matchmaking, text chat, performance, Studio MCP, Open Cloud. Router; carries 24 specialist guides, load the one the task needs.
---

# Roblox Game Development (RobloxForge)

You work on a Roblox game through the **official Roblox Studio MCP** (the live engine) plus RobloxForge
(current docs, an offline gate, probes, live tests). This file routes: find the row, read that guide, build.

Commands are written for the CLI, `rbforge`. The optional MCP server has the same calls as `rb_*` tools.
`rbforge` not found by your shell: `KNOWLEDGE-PATH.txt` next to this file names the checkout and the command
that works without PATH.

## Start here

| Situation | First move |
|---|---|
| New game | `rbforge new <dir> --genre <genre> --premise "<one sentence>"` - writes a **working** starter loop (service loader, named remotes, rate limiter, safe load/save, HUD, tests) and a plan. Change that loop; do not rebuild plumbing. Genres: obby, simulator, tycoon, shooter, round, towerdefense, rpg, horror, survival, generic. |
| One feature or one fix | Its row in the table below: read that guide, read the code and the part of the place it touches, change it, `rbforge check .`, play the scenario. |
| Something looks or behaves wrong | `references/debugging-playbook.md`: symptom -> cause -> probe. |
| Existing game, any origin | `rbforge audit <dir>` before the first edit - a ranked list (player-data loss, exploitable remotes, runtime faults, missing tests, monoliths, cost) and every server remote handler with the guards it shows. Then `references/existing-projects.md`. Existing code is evidence of what was built, not of what works: question a pattern before you copy it forward. |
| A place that exists only in Studio | Inspect with the official MCP (`search_game_tree`, `script_grep`), then the same order of concerns as the audit. |

**Settle scale, collision and balance before content; they are cheap early and expensive late:**

- Scale: `rbforge templates scale-yard`, `rbforge capture`, probe `scale-check` (sizes relative to the avatar).
- Collision after every world rebuild: probes `walk-sweep`, `wall-sweep`, `group-check`, `assembly-check`
  (`references/worldbuilding-lighting.md`).
- Balance offline: `rbforge templates balance` - a Lune model on the game's own config; telemetry from real
  playtests via `rbforge telemetry`. Bots are smoke tests.
- Tests: start with Lune specs, one server smoke run and one client pilot (`rbforge templates qa-minimal`),
  and add a live suite wherever it finds real bugs.

The owner's play is the final acceptance and no automated run is reported as that. Do not stop to wait for
it: build the rest of the request and list what the owner has not played yet.

Two defaults that are often built backwards: **the static world is authored in Edit and saved with the
place** - a server script builds only what differs per session - and **characters are animated by clips
through the Animator**; per-frame procedural rigs are a measured exception (`references/architecture.md`,
`references/animation.md`).

## Where the knowledge is

Twenty-four specialist guides travel inside this skill: read `specialists/<name>/SPECIALIST.md` next to this
file (its own `references/` sit beside it). A full-set install also lists them as separate skills. They are
typechecked against the current API and are the authority on API facts; the references here are workflow,
field evidence and traps.

| Building | Specialist | Also |
|---|---|---|
| Project and module layout, loader, replication, streaming, loading screens | `roblox-architecture` | `references/architecture.md` |
| What to build first, the core loop, game feel, economy numbers | - | `references/development-loop.md`, `references/game-design.md` |
| Currency, XP, rounds, teams, checkpoints, inventory, shops, pets, daily rewards, any other gameplay system | `roblox-game-systems` | `references/game-design.md` |
| Combat, weapons, hit checks at high ping | `roblox-game-systems`, `roblox-physics` (projectiles) | `references/security-networking.md` |
| Remotes, validation, exploits, trading, bans | `roblox-networking`, `roblox-security` | `references/security-networking.md` |
| Saving, sessions, migrations, leaderboards, state shared by servers | `roblox-data-stores` | `references/persistence.md` |
| Characters, avatars, movement, held tools, animation, ragdoll, viewmodels | `roblox-characters-animation` | `references/animation.md` |
| NPCs, enemies, followers, pathfinding, crowds | `roblox-npc-ai` | `references/performance.md` |
| Screens, HUD, menus, phone and console layout | `roblox-ui` | `references/ui-mobile.md`, `references/ui-craft.md` |
| Controls, keybinds, gamepad, VR, cameras, cutscenes | `roblox-input` | `references/sharp-edges.md` (camera focus) |
| Maps, terrain, lighting, day and night, particles, trails, beams, destruction | `roblox-world-building` | `references/worldbuilding-lighting.md` |
| Meshes, textures, Blender import, uploads, Creator Store models | - | `references/assets.md` |
| Moving parts, vehicles, constraints, raycasts, collisions, server authority | `roblox-physics` | `references/sharp-edges.md` |
| Music, sound effects, voice | `roblox-audio` | `references/assets.md` (uploading audio) |
| Robux purchases, passes, subscriptions, ads, private servers | `roblox-monetization` | - |
| Chat, commands, filtering what players type | `roblox-text-chat` | - |
| Lobbies, teleports, parties, matchmaking, reserved servers | `roblox-teleport-matchmaking` | - |
| Lag, frame time, memory, crashes on phones | `roblox-performance` | `references/performance.md`, `references/optimization-levels.md` |
| Analytics, badges, notifications, timed events, live config, launch | `roblox-analytics-liveops` | - |
| Publishing from CI, web APIs, webhooks, bots, admin panels | `roblox-open-cloud` | - |
| Rojo, packages, CI, toolchain | `roblox-tooling` | `references/tooling.md` |
| Luau types and idioms | `roblox-luau` | `references/typing-luau.md`, `references/current-engine.md` |
| Tests | `roblox-testing` | `references/testing-debugging.md` |
| Review before merge or launch | `roblox-code-review` | `rbforge audit`, `rbforge review --kind all` |
| Driving Studio through the MCP | `roblox-studio-mcp` | `references/studio-mcp.md`, `references/live-iteration.md` |
| Localization, or anything without a row | `roblox-docs` | `rbforge docs search "localization"` |

If a specialist and a reference here disagree on an API fact, the specialist and the official docs win;
report the disagreement. A line marked (live) says where the running engine differs from its own page.

## What counts as proof

Say exactly what ran: the offline gate, the `rbforge servertest` run (its ledger is `rbforge runs`), the
console you read, the image you looked at. Anything not run is reported as not verified.

- A successful tool call is not proof of gameplay. Read the console; look at the image.
- **Screenshot captured is not screenshot inspected.**
- Unknown evidence (no console output, no image) means unverified - never "clean".
- **No vision, or unsure what an image shows? Prove it with numbers.** Probes measure what a still only
  suggests - occlusion, clearance, scale, clipping, off-screen UI, motion. The claim -> probe table is
  "Prove what you see" in `references/testing-debugging.md`.
- The run ledger and the commit are the normal record. When someone asks for a receipt, `rbforge evidence`
  records an observation and `rbforge receipt` signs it off (same file, "Receipts").

## The loop (scale it to the change)

A one-line fix needs the offline gate and the scenario it touches; a new system needs all of it.

```
rbforge doctor                 -> is Studio connected, and which place is open?
inspect the current place      -> search_game_tree / inspect_instance / script_read before writing
plan the first playable loop   -> what gets proven first; the request stays the scope
implement                      -> server owns truth; client owns input and presentation
rbforge check .                -> offline gate after every edit batch (types need `rbforge types fetch` once)
rbforge push                   -> sources into the open place, read back
play it                        -> start_stop_play, rbforge servertest, character_navigation and input tools
read the console               -> errors are data, fix them
capture + INSPECT              -> only claim visual success if you actually looked
fix, re-run, keep building     -> system by system until everything the request names is in and played
```

`rbforge push` states: `conflict` = someone edited that script in Studio: read the Studio copy, merge, push
again; `rollback_failed` = stop, the original may be in `ServerStorage.rbforge_backups`. The rest are in
`references/live-iteration.md`.

## Hard rules

1. **Prove the loop, then build the whole request.** Play the first loop before stacking economy, UI,
   inventory and shop on it - then carry on to all of them. A proven slice is a checkpoint, not the
   delivery: a request for a full game ends with the full game, or with the exact list of what is missing.
2. **Server owns truth.** Currency, damage, progression and inventory authority live in
   ServerScriptService. A client request is a *suggestion* the server validates.
   `RemoteEvent != authorization`.
3. **Probe, don't assume.** Tool surface and Studio state come from `list_roblox_studios` and
   `get_studio_state`, never from memory. The surface moves with Studio updates.
4. **Say what could not be tested.** `rbforge capabilities` tells what this machine can do right now; if
   `autonomous_playtest` is not verified, name what you could NOT verify instead of claiming it.
5. **Gate before the engine.** Run `rbforge check .` after every edit batch and before any
   `start_stop_play`: a Studio boot to discover a typo costs 10-30 s and a context window, the gate costs
   seconds. `incomplete` means checks were skipped - never report that as verified.
6. **Every mutation is reversible.** Before a batch of `execute_luau` (Edit) or `multi_edit` calls, record
   what you are about to change and how to undo it. Studio's ChangeHistoryService is the undo; name the
   waypoint. A failed change is rolled back, not patched over.
7. **$0 by default.** Roblox Studio, the official MCP and everything this skill recommends are free. Never
   buy, never ask the user to buy, never require a paid plugin or asset. See `references/free-stack.md`.

**Someone who has never made a game** describes what they want and you operate Studio: plain words, one
instruction at a time with the exact click, never code to paste. `references/beginner-guide.md`.

**Studio's own help:** `get_best_practices` and Roblox's `rbx-*` skills (`list_roblox_skills` shows what this
build has) know current APIs; route by need in `references/assistant-skills.md`. Never claim you used one
without calling it.

## References (load only what the task needs)

Never improvise inspection Luau for a live place: `rbforge probe` lists reviewed probes, `rbforge probe <name>
--run` runs one. Before Studio, `rbforge review --kind traps` finds code that compiles and breaks in Roblox.

- `references/debugging-playbook.md` - START HERE when something looks or behaves wrong: symptom -> cause -> probe
- `references/existing-projects.md` - taking over a codebase: audit order, characterization tests, refactors
- `references/current-engine.md` - what model memory gets wrong: replaced APIs and newer engine features
- `references/studio-mcp.md` - every live tool, exact argument quirks, subagents, video capture
- `references/live-iteration.md` - code loop (`rbforge push` and its states) vs world loop (Edit + save), captures
- `references/development-loop.md` - what to prove first per genre, how to expand from it, delegating work
- `references/architecture.md` - ownership, the explicit loader, lifetimes, authored vs generated worlds
- `references/security-networking.md` - the handler shape, validation layers, when buffers are worth it
- `references/persistence.md` - a failed read is not a new player; ProfileStore, migrations, shared state, test doubles
- `references/ui-mobile.md` - plain-instance UI, safe areas, touch, device checks; Fusion 0.3 if the project uses it
- `references/ui-craft.md` - choosing a look for this game, what makes a UI look unconsidered, legibility facts
- `references/animation.md` - clips vs procedural, joints on current avatars, ragdoll, first-person viewmodels
- `references/sightlines-and-openings.md` - a flat coloured wall seen from one side, and openings that show the world
- `references/testing-debugging.md` - the verification ladder, live suites, one-window multiplayer proof, receipts
- `references/sharp-edges.md` - engine traps, each tagged docs / live / field
- `references/game-design.md` - loop design, game feel, economy checks
- `references/performance.md` - measure first, usual causes, SLIM and streaming
- `references/optimization-levels.md` - which level A/B/C this project has earned; `rbforge optimize`
- `references/typing-luau.md` - a `--!strict` project to zero `luau-lsp` errors
- `references/assets.md` - generators, meshes, textures and audio: import, upload, Creator Store sanitizing
- `references/worldbuilding-lighting.md` - terrain, lighting, dressing a world, auditing it
- `references/free-stack.md` - the $0 rule and what is free
- `references/beginner-guide.md` - zero-experience walkthrough and vocabulary
- `references/tooling.md` - the pinned toolchain and what each tool buys you
- `references/assistant-skills.md` - routing to Roblox's built-in `rbx-*` skills

## When unsure about an API

Do not trust model memory. `rbforge docs search "TweenService:Create"` searches the official creator-docs
cache, `rbforge docs read <path>` opens the hit; `rbforge docs update` fetches the cache once (sparse clone,
~27 MB). Without the CLI, `get_roblox_skill` `rbx-docs-search` reads the live web. Current official
documentation beats your training data every time.

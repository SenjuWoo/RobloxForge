# Obby

What `rbforge plan obby "<premise>"` returns, and what `rbforge new` writes into PLAN.md: a first slice to
prove on top of the starter kit, not the size of the game. Change it where the request asks for something else.

## Core loop
spawn -> clear obstacles -> reach checkpoint -> die -> respawn at checkpoint -> reach the finish

## Who owns the truth
- progression (stage number): server
- death handling: server
- HUD display: client

## Build order
1. SpawnLocation and a flat start area
2. Three obstacles that each ask for something different (gap jump, moving or lava block, narrow beam)
3. Checkpoint parts with Tag 'Checkpoint' and an order attribute; the server's Touched sets the player's stage, CharacterAdded moves the character to the current checkpoint
4. Kill parts (Tag 'Hazard') with debounced Touched -> Humanoid.Health = 0
5. A finish pad that fires completion once
6. HUD: a stage label that follows an attribute on the player

## Prove it
- walk to checkpoint 1: the stage becomes 1
- die on a hazard: respawn AT checkpoint 1, not at spawn
- touching checkpoint 1 again after checkpoint 2 does not move the player back
- reaching the finish fires completion once
- the stage label reads well on a phone-sized screen
- console clean

## After the loop
more stages, timers, leaderboards, cosmetics

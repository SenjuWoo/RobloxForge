# Horror

What `rbforge plan horror "<premise>"` returns, and what `rbforge new` writes into PLAN.md: a first slice to
prove on top of the starter kit, not the size of the game. Change it where the request asks for something else.

## Core loop
enter -> find the key item -> a door unlocks -> one scripted scare -> reach the exit while the threat hunts

## Who owns the truth
- item and door state: server
- the threat's position and kills: server
- flashlight, camera effects, sound: client

## Build order
1. A small authored map with one dark lighting preset and one light the player carries
2. ONE pickup through a ProximityPrompt: the server records that this player has it
3. A locked door that opens only when the server sees the item
4. ONE trigger volume that fires a scare once per player
5. ONE chaser: pathfinding to the player, line of sight, a kill on contact
6. Death -> respawn at a checkpoint with item state as designed

## Prove it
- the door stays shut without the item, including when the prompt is fired from far away
- the scare fires once per player, not once per touch
- the chaser reaches a player who is standing around a corner
- the map is readable at the lowest graphics quality (not pitch black)
- console clean

## After the loop
more rooms and keys, a second threat with different rules, stamina and hiding, chapters, co-op

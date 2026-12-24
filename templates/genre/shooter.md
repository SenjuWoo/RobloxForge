# Shooter

What `rbforge plan shooter "<premise>"` returns, and what `rbforge new` writes into PLAN.md: a first slice to
prove on top of the starter kit, not the size of the game. Change it where the request asks for something else.

## Core loop
spawn with one weapon -> aim and fire -> server validates the shot -> target takes damage -> target dies -> reward -> respawn

## Who owns the truth
- hit validation and damage: server
- ammo and fire rate: server
- aim, recoil, tracers, muzzle flash, viewmodel: client

## Build order
1. Choose the netcode first: it decides where movement and weapon code lives. Competitive or fast -> server authority: Workspace.AuthorityMode = Server, input through InputActions, the simulation in RunService:BindToSimulation, prediction and rollback done by the engine (`rbforge docs read projects/server-authority/index.md`; Tools are not fully supported there yet, so a weapon is a welded model). Co-op or slower -> the remote route in the steps below
2. One weapon as data in a shared config module: damage, range, fire interval, magazine size
3. Client: input -> ray from the camera -> the aim point (what that ray hits, or its point at the weapon's range) -> local tracer and sound at once -> FireServer(aim point), never a damage number or a hit target to trust. The camera's direction alone is not enough: cast from the character it runs parallel to the player's aim, and misses what is under the crosshair or the mouse unless that line passes through the head
4. Server: weapon equipped, fire interval elapsed, ammo left, the aim point a finite Vector3 -> cast from the character's head or muzzle through the aim point, as far as the weapon's range -> Humanoid:TakeDamage on what the server hit
5. One static target with a Humanoid, then one moving target
6. Reload: ammo is a server value published as an attribute
7. Death -> reward once -> respawn

## Prove it
- firing faster than the fire interval is refused (count the shots the server accepted)
- the server hits what is under the crosshair, on a near and on a far target, with the camera the game uses
- a shot through a wall does no damage
- an aim point that is not a finite Vector3 is refused, and a target beyond the weapon's range takes no damage
- ammo never goes below zero; reload restores it
- a kill grants the reward exactly once
- console clean

## After the loop
more weapons, attachments, classes, maps, killstreaks, matchmaking; lag compensation for fast targets on the remote route (roblox-game-systems/references/combat.md)

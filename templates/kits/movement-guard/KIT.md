# movement-guard - a server pace check for player characters that puts an impossible move back where it began

A player's client simulates its own character, so it can teleport or run at any speed. If the game can use
**server authority** (`Workspace.AuthorityMode`, see `roblox-physics`), use that: it removes the whole
class. This kit is for games that cannot.

- `src/server/MovementGuard.luau` - the rule, pure: `new`, `place`, `look`. No services, so the spec runs offline.
- `tests/MovementGuard.spec.luau` - runs with every `rbforge check`: a 180-stud jump, a sprint, a network stall
  and a speed hack, at every phase between two looks and three amounts of smoothing.

Why two positions: the server's copy of a client-owned body glides. A jump arrives over a few tenths of a second,
a look can fall in the middle of it, still inside the lag allowance, and a check that returns the body to the last
place *seen* then hands over half the jump. The guard returns it to the last place that owed nothing.

Wire it (server):

```lua
local tracks: { [Player]: MovementGuard.Track } = {}

local function putBody(player: Player, root: BasePart, position: Vector3)
	(root.Parent :: Model):PivotTo(root.CFrame.Rotation + position)
	root.AssemblyLinearVelocity = Vector3.zero
	MovementGuard.place(tracks[player], position, os.clock())
end

task.spawn(function()
	while task.wait(0.5) do
		for player, track in tracks do
			local character = player.Character
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if root then
				local limits = { speed = topSpeed(player) * 1.1, allowance = topSpeed(player) }
				local back = MovementGuard.look(track, root.Position, os.clock(), limits)
				if back then
					putBody(player, root, back)
				end
			end
		end
	end
end)
```

- Make a track with `MovementGuard.new(root.Position, os.clock())` on every `CharacterAdded`, clear it on
  `PlayerRemoving`.
- **Every move the server makes goes through `place`** (teleporters, respawns, cutscenes, the end of a knockback),
  or the guard undoes it.
- `topSpeed` is the fastest honest speed at that moment: sprint, dash, mount, a seat in a vehicle, a launch pad.
- It looks at horizontal movement only, so falling is free. Flying and walking through walls need their own checks
  (ground below the body; a ray between two clean positions).
- Log a refusal before you punish one: a wrong `topSpeed` looks exactly like a cheat.

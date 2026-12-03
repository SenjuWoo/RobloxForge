--!strict
-- Smoke (live, Server): the place boots, a character spawns and stands on the ground.
--   rbforge servertest --suite tests/suites.json --only smoke
-- Keep it this small. Rules belong in tests/*.spec.luau; behaviour belongs in the pilot.
local Players = game:GetService("Players")

local function report(ok: boolean, detail: string)
	script:SetAttribute("SmokeTest", (if ok then "PASS " else "FAIL ") .. detail)
end

local ok, err = pcall(function()
	local deadline = os.clock() + 30
	local character: Model? = nil
	while not character and os.clock() < deadline do
		local player = Players:GetPlayers()[1]
		character = player and player.Character
		if not character then
			task.wait(0.25)
		end
	end
	assert(character, "no character spawned within 30 s")
	local humanoid = character:WaitForChild("Humanoid", 10) :: Humanoid?
	local root = character:WaitForChild("HumanoidRootPart", 10) :: BasePart?
	assert(humanoid and root, "the character has no Humanoid or HumanoidRootPart")
	assert(humanoid.Health > 0, "the character spawned dead")

	-- Standing: settled on something within a few studs below the root, not falling through the world.
	task.wait(1)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { character }
	local below = workspace:Raycast(root.Position, Vector3.new(0, -(humanoid.HipHeight + root.Size.Y + 2), 0), params)
	assert(below, string.format("nothing under the character at %s", tostring(root.Position)))
	assert(math.abs(root.AssemblyLinearVelocity.Y) < 5, "the character is still falling")
	return string.format("character standing on %s", below.Instance:GetFullName())
end)

report(ok, tostring(err))

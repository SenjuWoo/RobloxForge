--!strict
-- Pilot (live, Client): the player's own input route moves the character.
--   rbforge servertest --suite tests/suites.json --only pilot
-- It acts only through what a player has: Player:Move from a render step (after the stock controls), never a
-- remote, a service or Humanoid:MoveTo. Replace the walk with the action this phase added.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local function report(ok: boolean, detail: string)
	script:SetAttribute("PilotTest", (if ok then "PASS " else "FAIL ") .. detail)
end

local ok, err = pcall(function()
	local player = Players.LocalPlayer
	local character = player.Character or player.CharacterAdded:Wait()
	local root = character:WaitForChild("HumanoidRootPart", 10) :: BasePart?
	assert(root, "no HumanoidRootPart")
	task.wait(1)
	local start = root.Position
	local bound = "PilotWalk"
	RunService:BindToRenderStep(bound, Enum.RenderPriority.Input.Value + 1, function()
		player:Move(Vector3.new(0, 0, -1), true)
	end)
	task.wait(1.5)
	RunService:UnbindFromRenderStep(bound)
	player:Move(Vector3.zero, true)
	local moved = (Vector3.new(root.Position.X, 0, root.Position.Z) - Vector3.new(start.X, 0, start.Z)).Magnitude
	assert(moved > 3, string.format("walked %.1f studs in 1.5 s; expected more than 3", moved))
	return string.format("walked %.1f studs through Player:Move", moved)
end)

report(ok, tostring(err))

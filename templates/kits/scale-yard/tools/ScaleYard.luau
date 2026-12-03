--!strict
-- Scale yard (Edit): a stock R15 mannequin beside the game's reference sizes, so scale is decided before the
-- world is built. Run in the Edit datamodel:
--   rbforge exec tools/ScaleYard.luau
--   rbforge capture --views tools/scale-yard.views.json --out captures/scale-yard
--   rbforge probe scale-check --run --set root=workspace.ScaleYard
-- then remove it: set REMOVE = true and run it again. While it stands, workspace has the attribute
-- StageScaleYard, so `rbforge save` refuses to save the place with the yard in it.
--
-- Edit SIZES to the game's own numbers (studs). Each piece gets the ScaleRef attribute scale-check reads.
local Players = game:GetService("Players")

local REMOVE = false
local ORIGIN = Vector3.new(0, 0, -400) -- an empty spot away from the playable world

local SIZES: { { name: string, kind: string, size: Vector3, color: Color3 } } = {
	{ name = "Door", kind = "door", size = Vector3.new(4, 7.5, 0.6), color = Color3.fromRGB(150, 110, 70) },
	{ name = "Step", kind = "step", size = Vector3.new(4, 1, 2), color = Color3.fromRGB(120, 120, 120) },
	{ name = "Bench", kind = "bench", size = Vector3.new(5, 2, 1.6), color = Color3.fromRGB(110, 80, 50) },
	{ name = "Wall", kind = "wall", size = Vector3.new(8, 9, 1), color = Color3.fromRGB(170, 170, 160) },
	{
		name = "SmallCreature",
		kind = "creature-small",
		size = Vector3.new(2, 2.5, 3),
		color = Color3.fromRGB(90, 140, 90),
	},
	{
		name = "HumanCreature",
		kind = "creature-human",
		size = Vector3.new(2.5, 5.5, 1.5),
		color = Color3.fromRGB(140, 90, 90),
	},
	{
		name = "LargeCreature",
		kind = "creature-large",
		size = Vector3.new(6, 11, 6),
		color = Color3.fromRGB(90, 90, 140),
	},
}

local old = workspace:FindFirstChild("ScaleYard")
if old then
	old:Destroy()
end
if REMOVE then
	workspace:SetAttribute("StageScaleYard", nil)
	return "scale yard removed"
end

local yard = Instance.new("Folder")
yard.Name = "ScaleYard"

local floor = Instance.new("Part")
floor.Name = "Floor"
floor.Anchored = true
floor.Size = Vector3.new(80, 1, 24)
floor.CFrame = CFrame.new(ORIGIN + Vector3.new(30, -0.5, 0))
floor.Color = Color3.fromRGB(60, 62, 66)
floor.Parent = yard

-- The mannequin: the avatar every size is judged against.
local ok, model = pcall(function()
	return Players:CreateHumanoidModelFromDescriptionAsync(
		Instance.new("HumanoidDescription"),
		Enum.HumanoidRigType.R15
	)
end)
local height = 0
if ok and model then
	model.Name = "Mannequin"
	local extents = model:GetExtentsSize()
	height = extents.Y
	model:PivotTo(CFrame.new(ORIGIN + Vector3.new(0, extents.Y / 2, 0)))
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
		end
	end
	model.Parent = yard
end

local x = 6
for _, item in SIZES do
	local p = Instance.new("Part")
	p.Name = item.name
	p.Anchored = true
	p.Size = item.size
	p.Color = item.color
	p.CFrame = CFrame.new(ORIGIN + Vector3.new(x + item.size.X / 2, item.size.Y / 2, 0))
	p:SetAttribute("ScaleRef", item.kind)
	p.Parent = yard
	x += item.size.X + 3
end

yard.Parent = workspace
workspace:SetAttribute("StageScaleYard", true)
return string.format(
	"scale yard at (%.0f, %.0f, %.0f): mannequin %s, %d references; capture it, run scale-check, then REMOVE",
	ORIGIN.X,
	ORIGIN.Y,
	ORIGIN.Z,
	if height > 0 then string.format("%.2f studs tall", height) else "not built (" .. tostring(model) .. ")",
	#SIZES
)

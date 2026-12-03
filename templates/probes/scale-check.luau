-- probe: scale-check
-- datamodel: any
-- params: root=workspace attr="ScaleRef" stepLimit=2 rules={} max=40
-- purpose: Scale first. Measures the avatar the game will use - a player's character in Play, otherwise a stock R15
--   built from an empty HumanoidDescription - (standing height H from its bounding box, HipHeight, part sizes) and
--   reads StarterPlayer's jump height and slope limit. Then checks every instance under root whose attr attribute
--   names a kind (door, step, bench, wall, creature-small, creature-human, creature-large, creature-giant, or your
--   own kinds in rules) against that kind's band. Bands are multiples of H, except step (absolute: at most
--   stepLimit studs, which you set to what your character climbs) and wall (taller than the jump height). The
--   built-in bands are starting points, not engine facts: override with rules={door={ {"height",1.2,1.8} }} (spaces keep the braces apart).
--   The scale-yard kit (rbforge templates scale-yard) places tagged references beside a mannequin for this check.
local Players = game:GetService("Players")
local StarterPlayer = game:GetService("StarterPlayer")
local root = {{root}}
local ATTR, STEP_LIMIT, OVERRIDE, MAX = {{attr}}, {{stepLimit}}, {{rules}}, {{max}}

-- Measure the avatar ------------------------------------------------------------------------------
local avatar, source, built = nil, "", false
for _, p in Players:GetPlayers() do
	if p.Character and p.Character:FindFirstChildOfClass("Humanoid") then
		avatar, source = p.Character, "character of " .. p.Name
		break
	end
end
if not avatar then
	local desc = Instance.new("HumanoidDescription")
	local ok, model = pcall(function()
		return Players:CreateHumanoidModelFromDescriptionAsync(desc, Enum.HumanoidRigType.R15)
	end)
	if not ok then
		ok, model = pcall(function()
			return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15)
		end)
	end
	if not ok or not model then
		return "SCALE-CHECK: could not build a stock R15 (" .. tostring(model) .. "); run in Play with a character"
	end
	avatar, source, built = model, "stock R15 (empty HumanoidDescription)", true
end
local hum = avatar:FindFirstChildOfClass("Humanoid") :: Humanoid
local H = avatar:GetExtentsSize().Y
local hrp = avatar:FindFirstChild("HumanoidRootPart") :: BasePart?
local parts = {}
for _, name in { "Head", "UpperTorso", "LowerTorso", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot" } do
	local p = avatar:FindFirstChild(name)
	if p and p:IsA("BasePart") then
		table.insert(parts, string.format("%s %.2fx%.2fx%.2f", name, p.Size.X, p.Size.Y, p.Size.Z))
	end
end
local jump = if StarterPlayer.CharacterUseJumpPower
	then (StarterPlayer.CharacterJumpPower ^ 2) / (2 * workspace.Gravity)
	else StarterPlayer.CharacterJumpHeight
local rig = tostring(hum.RigType)
local hip = hum.HipHeight
local rootY = if hrp then hrp.Size.Y else 0
if built then
	avatar:Destroy()
end

-- Bands -----------------------------------------------------------------------------------------
-- { measure, low, high } in multiples of H; "abs" bands are studs.
local RULES = {
	door = { { "height", 1.15, 2.0 }, { "width", 0.6, 1.6 } },
	step = { { "height", 0, STEP_LIMIT, "abs" } },
	bench = { { "height", 0.3, 0.55 } },
	wall = { { "height", jump + 0.5, math.huge, "abs" } },
	["creature-small"] = { { "height", 0.25, 0.7 } },
	["creature-human"] = { { "height", 0.8, 1.25 } },
	["creature-large"] = { { "height", 1.5, 3.0 } },
	["creature-giant"] = { { "height", 3.0, 12.0 } },
}
for kind, checks in OVERRIDE do
	RULES[kind] = checks
end

local function sizeOf(inst)
	if inst:IsA("BasePart") then
		return inst.Size
	elseif inst:IsA("Model") then
		return inst:GetExtentsSize()
	end
	return nil
end
local function measure(size, what)
	if what == "height" then
		return size.Y
	elseif what == "width" then
		return math.max(size.X, size.Z)
	elseif what == "depth" then
		return math.min(size.X, size.Z)
	end
	return nil
end

local bad, good, unknown = {}, {}, {}
for _, inst in root:GetDescendants() do
	local kind = inst:GetAttribute(ATTR)
	if type(kind) == "string" then
		local size = sizeOf(inst)
		local checks = RULES[kind]
		if not checks or not size then
			table.insert(unknown, string.format("%s (%s)", inst:GetFullName(), kind))
		else
			for _, c in checks do
				local v = measure(size, c[1])
				if v then
					local abs = c[4] == "abs"
					local lo, hi = if abs then c[2] else c[2] * H, if abs then c[3] else c[3] * H
					local verdict = if v < lo then "LOW" elseif v > hi then "HIGH" else "ok"
					local band = if abs
						then string.format("%.1f-%s studs", lo, if hi == math.huge then "any" else string.format("%.1f", hi))
						else string.format("%.2f-%.2fH", c[2], c[3])
					local line = string.format("%s %s %s %.2f studs = %.2fH (%s) %s", verdict, inst:GetFullName(), c[1], v, v / H, band, kind)
					table.insert(if verdict == "ok" then good else bad, line)
				end
			end
		end
	end
end

local out = {
	string.format("SCALE-CHECK avatar: %s, %s, standing height H = %.2f studs, HipHeight %.2f, root %.2f tall", source, rig, H, hip, rootY),
	"  parts: " .. table.concat(parts, "; "),
	string.format("  StarterPlayer: jump height %.2f studs, max slope %.0f deg; step limit (yours) %.1f studs", jump, StarterPlayer.CharacterMaxSlopeAngle, STEP_LIMIT),
	string.format("references (attribute %s): %d out of band, %d in band, %d unknown kind", ATTR, #bad, #good, #unknown),
}
for i = 1, math.min(#bad, MAX) do
	table.insert(out, "  " .. bad[i])
end
if #bad > MAX then
	table.insert(out, string.format("  %d of %d out-of-band shown (raise max)", MAX, #bad))
end
for i = 1, math.min(#good, math.max(0, MAX - #bad)) do
	table.insert(out, "  " .. good[i])
end
if #unknown > 0 then
	table.insert(out, "  no band for: " .. table.concat(unknown, ", ", 1, math.min(#unknown, 10)) .. " (add it to rules)")
end
if #bad + #good + #unknown == 0 then
	table.insert(out, "  none tagged: set the attribute on a door, step, bench, wall or creature, or build the scale yard")
end
return table.concat(out, "\n")

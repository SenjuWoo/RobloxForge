-- probe: wall-sweep
-- datamodel: any
-- params: root=workspace heights={1.5,3,5} thin=1 minSize=2 group="Default" skip={} max=12
-- purpose: Can a character walk through what it can see? For every visible part under root at least minSize studs
--   tall and wide, casts horizontal rays at knee, waist and head height (heights above the part's bottom) from
--   each side toward its middle, respecting CanCollide and the collision group a character uses. WALK-THROUGH: a
--   visible surface where those rays pass with nothing blocking (no collider of its own and no invisible collider
--   around it). THIN: colliders thinner than thin studs across a body-height face (fast movers and ragdolls tunnel
--   through them). Ranked by face area. Height is measured along the world's up axis whichever way the part is
--   turned; a part that leans more than about 18 degrees (a roof, a ramp) is not judged, only counted. skip takes
--   Luau name patterns (foliage, VFX); every skip is counted.
local Players = game:GetService("Players")
local root = {{root}}
local HEIGHTS, THIN, MIN = {{heights}}, {{thin}}, {{minSize}}
local GROUP, SKIP, MAX = {{group}}, {{skip}}, {{max}}

local last = os.clock()
local function breathe()
	if os.clock() - last > 0.05 then
		task.wait()
		last = os.clock()
	end
end
local function where(p)
	return string.format("(%.0f, %.0f, %.0f)", p.X, p.Y, p.Z)
end
local function skipped(name)
	for _, pattern in SKIP do
		if string.find(name, pattern) then
			return true
		end
	end
	return false
end
local function moving(inst)
	local m = inst:FindFirstAncestorOfClass("Model")
	while m do
		if m:FindFirstChildOfClass("Humanoid") or Players:GetPlayerFromCharacter(m) then
			return true
		end
		m = m:FindFirstAncestorOfClass("Model")
	end
	return false
end

local exclude = {}
for _, p in Players:GetPlayers() do
	if p.Character then
		table.insert(exclude, p.Character)
	end
end
local params = RaycastParams.new()
params.FilterType = Enum.RaycastFilterType.Exclude
params.FilterDescendantsInstances = exclude
params.RespectCanCollide = true
params.CollisionGroup = GROUP

local through, thin, checked, skips, leaning = {}, {}, 0, 0, 0
for _, part in root:GetDescendants() do
	if part:IsA("BasePart") and not part:IsA("Terrain") and part.Transparency < 1 and not moving(part) then
		local cf = part.CFrame
		local axes = { { cf.RightVector, part.Size.X }, { cf.UpVector, part.Size.Y }, { cf.LookVector, part.Size.Z } }
		table.sort(axes, function(a, b)
			return math.abs(a[1].Y) > math.abs(b[1].Y)
		end)
		local up, side, front = axes[1], axes[2], axes[3]
		local tall = 0
		for _, axis in axes do
			tall += math.abs(axis[1].Y) * axis[2]
		end
		-- s: the part as it stands, Y up
		local s = Vector3.new(side[2], tall, front[2])
		if s.Y >= MIN and math.max(s.X, s.Z) >= MIN then
			if skipped(part.Name) then
				skips += 1
			elseif math.abs(up[1].Y) < 0.95 then
				leaning += 1 -- level rays run along it or pass under it: they prove nothing here
			else
				checked += 1
				breathe()
				local bottom = part.Position.Y - s.Y / 2
				local passed, total = 0, 0
				for _, axis in { { side[1], s.X, s.Z }, { front[1], s.Z, s.X } } do
					local dir, depth, width = (axis[1] * Vector3.new(1, 0, 1)).Unit, axis[2], axis[3]
					-- only faces wide enough to be walked into
					if width >= MIN then
						for _, sign in { 1, -1 } do
							for _, h in HEIGHTS do
								if h < s.Y then
									total += 1
									local reach = depth / 2 + 3
									local from = part.Position + dir * (sign * reach)
									from = Vector3.new(from.X, bottom + h, from.Z)
									if not workspace:Raycast(from, dir * (-sign * reach), params) then
										passed += 1
									end
								end
							end
						end
					end
				end
				local area = s.Y * math.max(s.X, s.Z)
				if total > 0 and passed == total then
					table.insert(through, { part = part, area = area, rays = total })
				end
				if part.CanCollide and math.min(s.X, s.Z) < THIN then
					table.insert(thin, { part = part, area = area, t = math.min(s.X, s.Z) })
				end
			end
		end
	end
end
table.sort(through, function(a, b)
	return a.area > b.area
end)
table.sort(thin, function(a, b)
	return a.area > b.area
end)

local out = {
	string.format(
		"WALL-SWEEP under %s, group %s, heights %s: %d surfaces checked, %d skipped by name, %d leaning not judged; %d walk-through, %d thin",
		root:GetFullName(),
		GROUP,
		table.concat(HEIGHTS, "/"),
		checked,
		skips,
		leaning,
		#through,
		#thin
	),
}
local function section(title, list, line)
	if #list == 0 then
		return
	end
	local shown = if MAX > 0 then math.min(#list, MAX) else #list
	table.insert(out, string.format("%s (%d%s):", title, #list, if shown < #list then string.format(", %d shown, max=0 shows all", shown) else ""))
	for i = 1, shown do
		table.insert(out, "  " .. line(list[i]))
	end
end
section("WALK-THROUGH (visible, every ray passed)", through, function(e)
	local p = e.part
	return string.format(
		"%s %.0f sq studs at %s - CanCollide %s, group %s",
		p:GetFullName(),
		e.area,
		where(p.Position),
		tostring(p.CanCollide),
		p.CollisionGroup
	)
end)
section(string.format("THIN collider < %g stud", THIN), thin, function(e)
	return string.format("%s %.2f studs thick, %.0f sq studs at %s", e.part:GetFullName(), e.t, e.area, where(e.part.Position))
end)
return table.concat(out, "\n")

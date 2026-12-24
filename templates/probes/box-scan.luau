-- probe: box-scan
-- datamodel: any
-- params: cx=0 cy=10 cz=0 sx=20 sy=20 sz=20 root=workspace max=40
-- purpose: Everything inside a region: each part whose own (turned) box touches it, INCLUDING the ones
--   workspace:GetPartBoundsInBox leaves out, with the reason, and how much of the region terrain fills. Use it to
--   prove a corridor, doorway or spawn is really clear.
local root = {{root}}
local c, half = Vector3.new({{cx}}, {{cy}}, {{cz}}), Vector3.new({{sx}}, {{sy}}, {{sz}}) / 2
local qmin, qmax = c - half, c + half
local X, Y, Z = Vector3.xAxis, Vector3.yAxis, Vector3.zAxis

local function touches(p)
	-- Separating axes: the two boxes are apart when any face normal or edge pair shows a gap.
	local cf, h, t = p.CFrame, p.Size / 2, p.Position - c
	local r, u, b = cf.RightVector, cf.UpVector, cf.LookVector
	local function gap(axis)
		local reach = half.X * math.abs(axis.X) + half.Y * math.abs(axis.Y) + half.Z * math.abs(axis.Z)
			+ h.X * math.abs(axis:Dot(r)) + h.Y * math.abs(axis:Dot(u)) + h.Z * math.abs(axis:Dot(b))
		return math.abs(t:Dot(axis)) > reach + 1e-4
	end
	for _, axis in { X, Y, Z, r, u, b } do
		if gap(axis) then
			return false
		end
	end
	for _, mine in { X, Y, Z } do
		for _, theirs in { r, u, b } do
			local axis = mine:Cross(theirs)
			if axis.Magnitude > 1e-4 and gap(axis) then
				return false
			end
		end
	end
	return true
end

local seen = {}
for _, p in workspace:GetPartBoundsInBox(CFrame.new(c), half * 2) do
	seen[p] = true
end
local found, unseen = {}, 0
for _, p in root:GetDescendants() do
	if p:IsA("BasePart") and not p:IsA("Terrain") and touches(p) then
		local why = ""
		if not seen[p] then
			unseen += 1
			-- CanQuery only counts on a part that does not collide.
			why = if not p.CanCollide and not p.CanQuery
				then "  NOT IN QUERIES: CanQuery=false"
				elseif not workspace:CollisionGroupsAreCollidable("Default", p.CollisionGroup)
				then "  NOT IN QUERIES: group " .. p.CollisionGroup .. " does not collide with Default"
				else "  not returned by the engine query"
		end
		table.insert(found, { p = p, why = why })
	end
end

local function terrain()
	local GRID, LIMIT = 4, 4194304 -- ReadVoxels: cells of 4 studs, at most this many
	local lo = Vector3.new(qmin.X // GRID, qmin.Y // GRID, qmin.Z // GRID) * GRID
	local hi = -Vector3.new(-qmax.X // GRID, -qmax.Y // GRID, -qmax.Z // GRID) * GRID
	local cells = (hi - lo) / GRID
	if cells.X * cells.Y * cells.Z > LIMIT then
		return "terrain not checked: the box is over " .. LIMIT .. " terrain cells, scan it in parts"
	end
	local materials, occupancy = workspace.Terrain:ReadVoxels(Region3.new(lo, hi), GRID)
	local solid, water = 0, 0
	local function shared(from, a, b)
		return math.max(0, math.min(from + GRID, b) - math.max(from, a))
	end
	for x, plane in ipairs(materials) do
		local dx = shared(lo.X + (x - 1) * GRID, qmin.X, qmax.X)
		for y, row in ipairs(plane) do
			local dy = shared(lo.Y + (y - 1) * GRID, qmin.Y, qmax.Y)
			for z, material in ipairs(row) do
				if material ~= Enum.Material.Air then
					local fill = dx * dy * shared(lo.Z + (z - 1) * GRID, qmin.Z, qmax.Z) * occupancy[x][y][z]
					if material == Enum.Material.Water then
						water += fill
					else
						solid += fill
					end
				end
			end
		end
	end
	if solid + water == 0 then
		return "no terrain in it"
	end
	local all = 8 * half.X * half.Y * half.Z
	return string.format("terrain fills about %.1f%% of it, water %.1f%%", 100 * solid / all, 100 * water / all)
end

local out = { string.format("%d part(s) touch the box, %d of them left out by engine queries; %s", #found, unseen, terrain()) }
if #found > {{max}} then
	table.insert(out, string.format("first {{max}} of %d (raise max to see the rest):", #found))
end
for i = 1, math.min(#found, {{max}}) do
	local p = found[i].p
	table.insert(out, string.format("%s  collide=%s query=%s transp=%.2f%s", p:GetFullName(), tostring(p.CanCollide), tostring(p.CanQuery), p.Transparency, found[i].why))
end
return table.concat(out, "\n")

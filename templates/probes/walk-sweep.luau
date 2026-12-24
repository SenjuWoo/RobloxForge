-- probe: walk-sweep
-- datamodel: any
-- params: center=Vector3.new(0,0,0) size=Vector3.new(256,0,256) step=4 top=300 depth=600 stepLimit=2 wall=8 slope=0 group="Default" max=12
-- purpose: Walkability sweep of an area: a grid of downward rays (every step studs over size, from top above center)
--   that see what a character stands on (CanCollide respected, the collision group a character's ray uses). Reports,
--   largest first: HOLES (no ground within depth), STEPS (neighbouring ground differs by more than stepLimit and at
--   most wall studs after the slope between the two points is taken off: too high to walk up, too low to be a
--   deliberate wall), and STEEP ground (normal over the slope limit; slope=0 reads
--   StarterPlayer.CharacterMaxSlopeAngle, the value Humanoid.MaxSlopeAngle starts from). A smooth slope, however
--   high, is judged by STEEP only. Water is looked through to the ground under it, and those points are counted.
--   Height differences over wall are counted as walls, not listed. Set stepLimit to what your character climbs;
--   the engine documents no step height. Every line is a lead with a position: look at it before you change it.
local Players = game:GetService("Players")
local StarterPlayer = game:GetService("StarterPlayer")
local CENTER, SIZE, STEP = {{center}}, {{size}}, {{step}}
local TOP, DEPTH, STEP_LIMIT, WALL = {{top}}, {{depth}}, {{stepLimit}}, {{wall}}
local SLOPE = {{slope}}
local GROUP, MAX = {{group}}, {{max}}
if SLOPE <= 0 then
	SLOPE = StarterPlayer.CharacterMaxSlopeAngle
end

local last = os.clock()
local function breathe()
	if os.clock() - last > 0.05 then
		task.wait()
		last = os.clock()
	end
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
params.IgnoreWater = false

local nx = math.max(1, math.floor(SIZE.X / STEP) + 1)
local nz = math.max(1, math.floor(SIZE.Z / STEP) + 1)
local x0, z0 = CENTER.X - SIZE.X / 2, CENTER.Z - SIZE.Z / 2
local height, angle, normal = {}, {}, {}
local function key(i, j)
	return i * 100000 + j
end
local hits, wet = 0, 0
for i = 0, nx - 1 do
	for j = 0, nz - 1 do
		breathe()
		local origin = Vector3.new(x0 + i * STEP, CENTER.Y + TOP, z0 + j * STEP)
		local r = workspace:Raycast(origin, Vector3.new(0, -DEPTH, 0), params)
		if r and r.Material == Enum.Material.Water then
			wet += 1
			params.IgnoreWater = true
			r = workspace:Raycast(origin, Vector3.new(0, -DEPTH, 0), params)
			params.IgnoreWater = false
		end
		if r then
			hits += 1
			height[key(i, j)] = r.Position.Y
			normal[key(i, j)] = r.Normal
			angle[key(i, j)] = math.deg(math.acos(math.clamp(r.Normal.Y, -1, 1)))
		end
	end
end

-- Mark cells, then join neighbouring marked cells into regions so the report is a few areas, not a thousand points.
local hole, steep, stepCell = {}, {}, {}
local stepEdges, walls = 0, 0
for i = 0, nx - 1 do
	for j = 0, nz - 1 do
		local k = key(i, j)
		local h = height[k]
		if h == nil then
			hole[k] = true
		else
			if angle[k] > SLOPE then
				steep[k] = true
			end
			for _, d in { { 1, 0 }, { 0, 1 } } do
				local i2, j2 = i + d[1], j + d[2]
				local h2 = (i2 < nx and j2 < nz) and height[key(i2, j2)] or nil
				if h2 ~= nil then
					-- The height change the surface itself does not explain, by the slope at either point: a 45
					-- degree hill rises a full STEP between two samples and is no step.
					local function rest(n)
						return math.abs(h2 - h + (n.X * d[1] + n.Z * d[2]) / math.max(n.Y, 0.02) * STEP)
					end
					local dy = math.min(rest(normal[k]), rest(normal[key(i2, j2)]))
					if dy > WALL then
						walls += 1
					elseif dy > STEP_LIMIT then
						stepEdges += 1
						stepCell[k] = math.max(stepCell[k] or 0, dy)
						stepCell[key(i2, j2)] = math.max(stepCell[key(i2, j2)] or 0, dy)
					end
				end
			end
		end
	end
end

local function regions(marked)
	local seen, out = {}, {}
	for k in marked do
		if not seen[k] then
			local stack, cells = { k }, {}
			seen[k] = true
			while #stack > 0 do
				local c = table.remove(stack)
				table.insert(cells, c)
				local i, j = c // 100000, c % 100000
				for _, d in { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } } do
					local n = key(i + d[1], j + d[2])
					if marked[n] and not seen[n] then
						seen[n] = true
						table.insert(stack, n)
					end
				end
			end
			local sx, sz, worst, lo, hi = 0, 0, 0, Vector2.new(math.huge, math.huge), Vector2.new(-math.huge, -math.huge)
			for _, c in cells do
				local i, j = c // 100000, c % 100000
				local x, z = x0 + i * STEP, z0 + j * STEP
				sx += x
				sz += z
				lo, hi = lo:Min(Vector2.new(x, z)), hi:Max(Vector2.new(x, z))
				local v = marked[c]
				if type(v) == "number" then
					worst = math.max(worst, v)
				elseif angle[c] then
					worst = math.max(worst, angle[c])
				end
			end
			table.insert(out, { n = #cells, x = sx / #cells, z = sz / #cells, lo = lo, hi = hi, worst = worst })
		end
	end
	table.sort(out, function(a, b)
		return a.n > b.n
	end)
	return out
end

local out = {
	string.format(
		"WALK-SWEEP %gx%g studs at (%.0f, %.0f, %.0f), step %g, group %s: %d points, %d with ground (%.0f%%), %d under water; slope limit %.0f, step limit %g, wall %g",
		SIZE.X,
		SIZE.Z,
		CENTER.X,
		CENTER.Y,
		CENTER.Z,
		STEP,
		GROUP,
		nx * nz,
		hits,
		100 * hits / (nx * nz),
		wet,
		SLOPE,
		STEP_LIMIT,
		WALL
	),
}
local function section(title, list, line)
	if #list == 0 then
		return
	end
	local shown = if MAX > 0 then math.min(#list, MAX) else #list
	table.insert(out, string.format("%s: %d region(s)%s", title, #list, if shown < #list then string.format(", %d of %d shown (max=0 shows all)", shown, #list) else ""))
	for i = 1, shown do
		table.insert(out, "  " .. line(list[i]))
	end
end
local function span(r)
	return string.format("x %.0f..%.0f z %.0f..%.0f", r.lo.X, r.hi.X, r.lo.Y, r.hi.Y)
end
section("HOLES (no ground)", regions(hole), function(r)
	return string.format("%d pts (~%.0f sq studs) around (%.0f, %.0f) %s", r.n, r.n * STEP * STEP, r.x, r.z, span(r))
end)
section(string.format("STEPS %g-%g studs (%d edges)", STEP_LIMIT, WALL, stepEdges), regions(stepCell), function(r)
	return string.format("%d pts, up to %.1f studs, around (%.0f, %.0f) %s", r.n, r.worst, r.x, r.z, span(r))
end)
section(string.format("STEEP > %.0f deg", SLOPE), regions(steep), function(r)
	return string.format("%d pts, up to %.0f deg, around (%.0f, %.0f) %s", r.n, r.worst, r.x, r.z, span(r))
end)
table.insert(out, string.format("walls/cliffs over %g studs: %d edges (not listed)", WALL, walls))
return table.concat(out, "\n")

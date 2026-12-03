-- probe: group-check
-- datamodel: any
-- params: root=workspace group="Default" max=8
-- purpose: Which visible parts can gameplay rays not see? A ray whose RaycastParams.CollisionGroup is group (Default
--   when a script sets none) ignores every part in a collision group that does not collide with it, and every
--   spatial query ignores CanQuery=false parts - but CanQuery takes effect only when CanCollide is false too
--   (creator docs, BasePart.CanQuery; a CanCollide=true, CanQuery=false wall still stops rays). Lists the registered collision groups and whether each collides
--   with group, then the visible parts under root that such a ray cannot hit, grouped and largest group first:
--   the hit check, the placement ray and the camera occlusion ray pass through all of them. A group that
--   deliberately ignores Default (characters, debris, VFX) is fine; a wall or floor in that list is the bug.
local PhysicsService = game:GetService("PhysicsService")
local root = {{root}}
local GROUP, MAX = {{group}}, {{max}}

local last = os.clock()
local function breathe()
	if os.clock() - last > 0.05 then
		task.wait()
		last = os.clock()
	end
end

local registered = PhysicsService:GetRegisteredCollisionGroups()
local collides, withDefault, lines = {}, {}, {}
for _, g in registered do
	local ok, yes = pcall(function()
		return PhysicsService:CollisionGroupsAreCollidable(g.name, GROUP)
	end)
	collides[g.name] = ok and yes
	local okD, yesD = pcall(function()
		return PhysicsService:CollisionGroupsAreCollidable(g.name, "Default")
	end)
	withDefault[g.name] = okD and yesD
	table.insert(lines, string.format("%s %s", g.name, if ok and yes then "collides" else "IGNORES " .. GROUP))
end

local unseen = {}
local count, parts = 0, 0
for _, p in root:GetDescendants() do
	breathe()
	if p:IsA("BasePart") and not p:IsA("Terrain") and p.Transparency < 1 then
		parts += 1
		local why = nil
		if not p.CanQuery and not p.CanCollide then
			why = "CanQuery=false"
		elseif collides[p.CollisionGroup] == false then
			why = "group " .. p.CollisionGroup
		end
		if why then
			count += 1
			local bucket = unseen[why]
			if not bucket then
				bucket = { why = why, n = 0, area = 0, names = {} }
				unseen[why] = bucket
			end
			bucket.n += 1
			local s = p.Size
			local area = math.max(s.X * s.Y, s.Y * s.Z, s.X * s.Z)
			bucket.area += area
			-- blocks Default characters only if it collides and its group collides with Default
			local blocks = p.CanCollide and withDefault[p.CollisionGroup] ~= false
			table.insert(bucket.names, { name = p:GetFullName(), area = area, collide = blocks })
		end
	end
end

local list = {}
for _, b in unseen do
	table.sort(b.names, function(x, y)
		return x.area > y.area
	end)
	table.insert(list, b)
end
table.sort(list, function(x, y)
	return x.area > y.area
end)

local out = {
	string.format("GROUP-CHECK vs %s under %s: %d visible parts, %d a %s ray cannot hit", GROUP, root:GetFullName(), parts, count, GROUP),
	"groups: " .. table.concat(lines, "; "),
}
for _, b in list do
	table.insert(out, string.format("UNSEEN (%s): %d parts, %.0f sq studs - largest:", b.why, b.n, b.area))
	local shown = if MAX > 0 then math.min(#b.names, MAX) else #b.names
	for i = 1, shown do
		local e = b.names[i]
		table.insert(out, string.format("  %s (%.0f sq studs%s)", e.name, e.area, if e.collide then ", still blocks Default characters" else ", characters pass through too"))
	end
	if shown < #b.names then
		table.insert(out, string.format("  %d of %d shown (max=0 shows all)", shown, #b.names))
	end
end
return table.concat(out, "\n")

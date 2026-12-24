--!nocheck
-- A small box world for running probes and the Luau that live.py sends, under Lune: turned boxes, rays, box
-- overlap, water, terrain cells, attributes and services. `W.new(class, props)` builds, `W.load(file)` runs a probe.
--
-- The rules it follows are the documented ones, not measurements: CanQuery counts only on a part that does not
-- collide, a ray does not hit the part it starts in, `RespectCanCollide` skips parts without collision, a query
-- skips a part whose group does not collide with its own. There are no meshes and no smooth terrain surface.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local task = require("@lune/task")
local Vector2, Vector3, CFrame, Enum = roblox.Vector2, roblox.Vector3, roblox.CFrame, roblox.Enum

local W = { Vector2 = Vector2, Vector3 = Vector3, CFrame = CFrame, Enum = Enum, clock = 0 }

local PARENTS = {
	Part = { "BasePart" },
	Terrain = { "BasePart" },
	Workspace = { "Model" },
	Script = { "BaseScript", "LuaSourceContainer" },
	LocalScript = { "BaseScript", "LuaSourceContainer" },
	ModuleScript = { "LuaSourceContainer" },
	ScreenGui = { "LayerCollector" },
	Frame = { "GuiObject" },
	ScrollingFrame = { "GuiObject" },
	CanvasGroup = { "GuiObject" },
	TextLabel = { "GuiObject" },
	TextButton = { "GuiObject" },
}
local DEFAULTS = {
	Part = {
		Size = Vector3.new(4, 1, 2),
		CFrame = CFrame.new(),
		Anchored = true,
		Transparency = 0,
		CanCollide = true,
		CanQuery = true,
		CollisionGroup = "Default",
	},
	ScrollingFrame = { ClipsDescendants = true },
}

local children = {}
local methods = {}

local function new(class, props)
	local data = { ClassName = class, Name = class, Attributes = {} }
	for key, value in DEFAULTS[class] or {} do
		data[key] = value
	end
	if PARENTS[class] and PARENTS[class][1] == "GuiObject" then
		data.ClipsDescendants = data.ClipsDescendants or false
	end
	local object
	object = setmetatable({}, {
		__index = function(_, key)
			if methods[key] then
				return methods[key]
			elseif key == "Position" and data.CFrame then
				return data.CFrame.Position
			elseif data[key] ~= nil then
				return data[key]
			end
			return methods.FindFirstChild(object, key)
		end,
		__newindex = function(_, key, value)
			if key == "Parent" then
				local list = data.Parent and children[data.Parent]
				if list then
					table.remove(list, table.find(list, object))
				end
				if value then
					table.insert(children[value], object)
				end
			end
			data[key] = value
		end,
		__tostring = function()
			return data.Name
		end,
	})
	children[object] = {}
	local parent = nil
	for key, value in props or {} do
		if key == "Parent" then
			parent = value
		else
			data[key] = value
		end
	end
	object.Parent = parent
	return object
end
W.new = new

local function find(self, matches)
	for _, child in children[self] do
		if matches(child) then
			return child
		end
	end
	return nil
end
function methods.IsA(self, class)
	return self.ClassName == class or class == "Instance" or table.find(PARENTS[self.ClassName] or {}, class) ~= nil
end
function methods.GetChildren(self)
	return table.clone(children[self])
end
function methods.GetDescendants(self)
	local out = {}
	local function walk(at)
		for _, child in children[at] do
			table.insert(out, child)
			walk(child)
		end
	end
	walk(self)
	return out
end
function methods.FindFirstChild(self, name)
	return find(self, function(child)
		return child.Name == name
	end)
end
function methods.FindFirstChildOfClass(self, class)
	return find(self, function(child)
		return child.ClassName == class
	end)
end
function methods.FindFirstChildWhichIsA(self, class)
	return find(self, function(child)
		return child:IsA(class)
	end)
end
function methods.FindFirstAncestorOfClass(self, class)
	local at = self.Parent
	while at and at.ClassName ~= class do
		at = at.Parent
	end
	return at
end
function methods.IsDescendantOf(self, other)
	local at = self.Parent
	while at and at ~= other do
		at = at.Parent
	end
	return at ~= nil
end
function methods.GetFullName(self)
	local names, at = {}, self
	while at and at.ClassName ~= "DataModel" do
		table.insert(names, 1, at.Name)
		at = at.Parent
	end
	return table.concat(names, ".")
end
function methods.GetAttribute(self, name)
	return self.Attributes[name]
end
function methods.SetAttribute(self, name, value)
	self.Attributes[name] = value
end
function methods.GetAttributes(self)
	return table.clone(self.Attributes)
end
function methods.GetPivot(self)
	return self.CFrame or CFrame.new()
end
function methods.Destroy(self)
	for _, child in table.clone(children[self]) do
		child:Destroy()
	end
	self.Parent = nil
end

local game = new("DataModel", { Name = "Game", PlaceId = 0 })
local workspace = new("Workspace", { Parent = game })
W.game, W.workspace = game, workspace
workspace.Terrain = new("Terrain", { Parent = workspace, Transparency = 0, CanCollide = true, Voxels = {} })

function W.service(name, props)
	local service = methods.FindFirstChild(game, name) or new(name, { Parent = game })
	for key, value in props or {} do
		service[key] = value
	end
	return service
end
function methods.GetService(_, name)
	return W.service(name)
end
W.service("Players", {
	GetPlayers = function()
		return {}
	end,
	GetPlayerFromCharacter = function()
		return nil
	end,
})
W.service("StarterPlayer", { CharacterMaxSlopeAngle = 89 })
W.service("RunService", {
	IsRunning = function()
		return W.playing == true
	end,
	Heartbeat = {
		Wait = function()
			W.clock += 1 / 60
		end,
	},
})

function W.clear()
	for _, child in workspace:GetChildren() do
		if child.ClassName ~= "Terrain" then
			child:Destroy()
		end
	end
end

function workspace.CollisionGroupsAreCollidable(_, a, b)
	return not (W.apart and ((a == W.apart[1] and b == W.apart[2]) or (a == W.apart[2] and b == W.apart[1])))
end
local function skips(part, params)
	params = params or {}
	local listed = false
	for _, named in params.FilterDescendantsInstances or {} do
		listed = listed or part == named or part:IsDescendantOf(named)
	end
	if listed ~= (params.FilterType == Enum.RaycastFilterType.Include) then
		return true
	end
	if not workspace:CollisionGroupsAreCollidable(params.CollisionGroup or "Default", part.CollisionGroup) then
		return true
	end
	if params.RespectCanCollide then
		return not part.CanCollide
	end
	return not part.CanCollide and not part.CanQuery
end

function workspace.Raycast(_, origin, direction, params)
	local length = direction.Magnitude
	local dir = direction / length
	local best = nil
	for _, part in workspace:GetDescendants() do
		if part.ClassName ~= "Part" or (part.Water and params and params.IgnoreWater) then
			continue
		elseif not part.Water and skips(part, params) then
			continue
		end
		local from, along = part.CFrame:PointToObjectSpace(origin), part.CFrame:VectorToObjectSpace(dir)
		local half = part.Size / 2
		local enter, leave, normal = -math.huge, math.huge, nil
		for _, axis in { "X", "Y", "Z" } do
			local a, b, e = from[axis], along[axis], half[axis]
			if math.abs(b) < 1e-9 then
				if math.abs(a) > e then
					leave = -math.huge
				end
			else
				local near, far = (-e - a) / b, (e - a) / b
				if near > far then
					near, far = far, near
				end
				if near > enter then
					enter = near
					local side = if b > 0 then -1 else 1
					normal = Vector3.new(
						if axis == "X" then side else 0,
						if axis == "Y" then side else 0,
						if axis == "Z" then side else 0
					)
				end
				leave = math.min(leave, far)
			end
		end
		if enter <= leave and enter >= 0 and enter <= length and (best == nil or enter < best.Distance) then
			best = {
				Distance = enter,
				Instance = part,
				Position = origin + dir * enter,
				Normal = part.CFrame:VectorToWorldSpace(normal),
				Material = if part.Water then Enum.Material.Water else Enum.Material.Plastic,
			}
		end
	end
	return best
end

local function overlap(ca, sa, cb, sb)
	local A, B = { ca.RightVector, ca.UpVector, ca.LookVector }, { cb.RightVector, cb.UpVector, cb.LookVector }
	local ha, hb = { sa.X / 2, sa.Y / 2, sa.Z / 2 }, { sb.X / 2, sb.Y / 2, sb.Z / 2 }
	local axes = {}
	table.move(A, 1, 3, 1, axes)
	table.move(B, 1, 3, 4, axes)
	for _, a in A do
		for _, b in B do
			local cross = a:Cross(b)
			if cross.Magnitude > 1e-6 then
				table.insert(axes, cross.Unit)
			end
		end
	end
	for _, axis in axes do
		local reach = 0
		for i = 1, 3 do
			reach += ha[i] * math.abs(A[i]:Dot(axis)) + hb[i] * math.abs(B[i]:Dot(axis))
		end
		if math.abs((cb.Position - ca.Position):Dot(axis)) > reach then
			return false
		end
	end
	return true
end
function workspace.GetPartBoundsInBox(_, cframe, size, params)
	local out = {}
	for _, part in workspace:GetDescendants() do
		if part.ClassName == "Part" and not skips(part, params) and overlap(cframe, size, part.CFrame, part.Size) then
			table.insert(out, part)
		end
	end
	return out
end

function methods.GetBoundingBox(self)
	local lo, hi = Vector3.one * math.huge, -Vector3.one * math.huge
	for _, part in self:GetDescendants() do
		if part:IsA("BasePart") then
			for corner = 0, 7 do
				local h = part.Size / 2
				local at = part.CFrame
					* Vector3.new(
						if corner % 2 == 0 then h.X else -h.X,
						if corner // 2 % 2 == 0 then h.Y else -h.Y,
						if corner // 4 == 0 then h.Z else -h.Z
					)
				lo, hi = lo:Min(at), hi:Max(at)
			end
		end
	end
	return CFrame.new((lo + hi) / 2), hi - lo
end

-- `Terrain.Voxels["x,y,z"] = { material, occupancy }`, keyed by the low corner of a 4-stud cell.
function workspace.Terrain.ReadVoxels(terrain, region, resolution)
	assert(resolution == 4, "Resolution has to be equal to 4")
	local lo = region.CFrame.Position - region.Size / 2
	assert(lo.X % 4 == 0 and lo.Y % 4 == 0 and lo.Z % 4 == 0, "Region has to be aligned to the grid")
	local materials, occupancies = {}, {}
	for x = 1, region.Size.X / 4 do
		materials[x], occupancies[x] = {}, {}
		for y = 1, region.Size.Y / 4 do
			materials[x][y], occupancies[x][y] = {}, {}
			for z = 1, region.Size.Z / 4 do
				local key = string.format("%d,%d,%d", lo.X + (x - 1) * 4, lo.Y + (y - 1) * 4, lo.Z + (z - 1) * 4)
				local cell = terrain.Voxels[key] or { Enum.Material.Air, 0 }
				materials[x][y][z], occupancies[x][y][z] = cell[1], cell[2]
			end
		end
	end
	return materials, occupancies
end

W.env = {
	game = game,
	workspace = workspace,
	Vector2 = Vector2,
	Vector3 = Vector3,
	CFrame = CFrame,
	Rect = roblox.Rect,
	Region3 = roblox.Region3,
	Enum = Enum,
	Instance = {
		new = function(class)
			return new(class)
		end,
	},
	RaycastParams = {
		new = function()
			return {}
		end,
	},
	OverlapParams = {
		new = function()
			return {}
		end,
	},
	task = {
		wait = function(seconds)
			W.clock += seconds or 1 / 60
			if W.waited then
				W.waited()
			end
			return seconds
		end,
		spawn = task.spawn,
	},
	os = setmetatable({
		clock = function()
			return W.clock
		end,
	}, { __index = os }),
}

function W.load(file)
	return luau.load(fs.readFile(file .. ".luau"), { debugName = file, environment = W.env, injectGlobals = true })()
end

return W

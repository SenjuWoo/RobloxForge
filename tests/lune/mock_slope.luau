--!nocheck
-- Doubles for the rim test: a rock with a flat round base (radius R) standing on a 20 degree slope.
local R, SLOPE = 6, math.tan(math.rad(20))
local pivot = { X = 100, Y = 100 * SLOPE, Z = 50 }
RaycastParams = {
	new = function()
		return {}
	end,
}
Enum = { RaycastFilterType = { Include = 1 } }
Vector3 = {
	new = function(x, y, z)
		return { X = x, Y = y, Z = z }
	end,
}
workspace = {
	Raycast = function(_, from, dir, _)
		local dx, dz = from.X - pivot.X, from.Z - pivot.Z
		if dx * dx + dz * dz <= R * R and from.Y < pivot.Y and from.Y + dir.Y >= pivot.Y then
			return { Position = { X = from.X, Y = pivot.Y, Z = from.Z } }
		end
		return nil
	end,
}
local piece = {
	GetPivot = function()
		return { Position = pivot }
	end,
}
local function groundAt(x, _z)
	return x * SLOPE
end

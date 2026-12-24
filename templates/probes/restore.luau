-- probe: restore
-- datamodel: Edit
-- params:
-- purpose: Put back everything the hide probe moved, to the exact parent it came from. A piece whose old parent is
--   gone (the area was rebuilt meanwhile) stays in ServerStorage.ProbeHidden and is listed as KEPT.
local bin = game:GetService("ServerStorage"):FindFirstChild("ProbeHidden")
if not bin then return "nothing hidden" end
local n, kept = 0, {}
for _, holder in bin:GetChildren() do
	local origin = holder:FindFirstChild("Origin")
	local home = origin and origin.Value
	local before = #kept
	for _, c in holder:GetChildren() do
		if c == origin then
			continue
		elseif home and home:IsDescendantOf(game) then
			c.Parent = home
			n += 1
		else
			table.insert(kept, "KEPT " .. c.Name .. ": its old parent is gone; move it by hand from " .. c:GetFullName())
		end
	end
	if #kept == before then
		holder:Destroy()
	end
end
if #bin:GetChildren() == 0 then
	bin:Destroy()
end
table.insert(kept, 1, "restored " .. n .. " instance(s)")
return table.concat(kept, "\n")

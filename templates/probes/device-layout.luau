-- probe: device-layout
-- datamodel: Edit
-- params: devices={} forms={"Phone","Tablet","Console"} minTarget=44 keep=false
-- purpose: Edit-mode layout check across real device presets through StudioDeviceSimulatorService (plugin
--   context: execute_luau has it). For each device (names in devices, else the smallest preset of each form in
--   forms) it sets the device, reads the viewport and reports StarterGui elements off-screen or cut off by its edge
--   and buttons smaller than minTarget pixels; what sits in a hidden container is counted, not judged. Then it
--   stops simulation unless keep=true (keep the last device for a screen_capture).
--   UI built at runtime is not in StarterGui: set the device in Edit, then Play and capture (setters error in
--   the Play server). Source: Roblox's rbx-device-simulator-lua skill (get_roblox_skill).
local svc = game:GetService("StudioDeviceSimulatorService")
local StarterGui = game:GetService("StarterGui")
local WANT, FORMS, MIN, KEEP = {{devices}}, {{forms}}, {{minTarget}}, {{keep}}

local infos = {}
for _, id in svc:GetDeviceListAsync() do
	local ok, info = pcall(function()
		return svc:GetDeviceInfoAsync(id)
	end)
	if ok then
		table.insert(infos, info)
	end
end
local chosen = {}
if #WANT > 0 then
	for _, name in WANT do
		for _, info in infos do
			if info.Name == name then
				table.insert(chosen, info)
			end
		end
	end
else
	for _, form in FORMS do
		local best
		for _, info in infos do
			if info.DeviceForm.Name == form and (not best or info.Width * info.Height < best.Width * best.Height) then
				best = info
			end
		end
		if best then
			table.insert(chosen, best)
		end
	end
end

local function standing(g, screenGui)
	-- shown: it and every container above it is Visible. free: no container above it scrolls or clips it.
	local shown, free, a = g.Visible, true, g.Parent
	while a and a ~= screenGui do
		if a:IsA("GuiObject") then
			shown = shown and a.Visible
			free = free and not a.ClipsDescendants
		end
		a = a.Parent
	end
	return shown, free
end
local function lost(g, screen)
	-- pixels outside the screen: left, top, right, bottom. A backdrop wider (or taller) than the screen loses
	-- nothing anyone should see.
	local p, s = g.AbsolutePosition, g.AbsoluteSize
	local l, r = math.max(0, screen.Min.X - p.X), math.max(0, p.X + s.X - screen.Max.X)
	local t, b = math.max(0, screen.Min.Y - p.Y), math.max(0, p.Y + s.Y - screen.Max.Y)
	local gone = l >= s.X or r >= s.X or t >= s.Y or b >= s.Y
	if p.X <= screen.Min.X and p.X + s.X >= screen.Max.X then
		l, r = 0, 0
	end
	if p.Y <= screen.Min.Y and p.Y + s.Y >= screen.Max.Y then
		t, b = 0, 0
	end
	return gone, math.max(l, r), math.max(t, b)
end
local function check()
	-- The whole screen in AbsolutePosition's coordinates, which start below the top bar.
	local screen = game:GetService("GuiService"):GetInsetArea(Enum.ScreenInsets.None)
	local issues, closed = {}, 0
	for _, sg in StarterGui:GetChildren() do
		if sg:IsA("ScreenGui") and sg.Enabled then
			local reported = {}
			for _, obj in sg:GetDescendants() do
				local shown, free = false, true
				if obj:IsA("GuiObject") and obj.Visible then
					shown, free = standing(obj, sg)
					if not shown then
						closed += 1
					end
				end
				if shown then
					local p, s = obj.AbsolutePosition, obj.AbsoluteSize
					local path = sg.Name .. string.sub(obj:GetFullName(), #sg:GetFullName() + 1)
					local gone, x, y = lost(obj, screen)
					if reported[obj.Parent] then
						reported[obj] = true -- its container is outside already: one line for the whole panel
					elseif free and (gone or x > 2 or y > 2) then
						reported[obj] = gone
						table.insert(issues, string.format("  %s %s (%.0f,%.0f)-(%.0f,%.0f)", if gone then "OFF-SCREEN" else "CLIPPED",
							path, p.X, p.Y, p.X + s.X, p.Y + s.Y))
					end
					if (obj:IsA("TextButton") or obj:IsA("ImageButton")) and (s.X < MIN or s.Y < MIN) then
						table.insert(issues, string.format("  SMALL TARGET %s %.0fx%.0f", path, s.X, s.Y))
					end
				end
			end
		end
	end
	return issues, closed, screen
end

local out = { string.format("device-layout: %d preset(s) available, %d checked", #infos, #chosen) }
for i, info in chosen do
	local ok, err = pcall(function()
		svc:SetDeviceAsync(info.DeviceId)
	end)
	task.wait(0.3)
	if not ok then
		table.insert(out, string.format("%s: could not set (%s)", info.Name, tostring(err)))
	else
		local vp = workspace.CurrentCamera.ViewportSize
		-- pcall: an error here must not leave Studio in the simulated device.
		local judged, issues, closed, screen = pcall(check)
		if judged then
			table.insert(out, string.format("%s (%s %dx%d): viewport %.0fx%.0f, screen (%.0f,%.0f)-(%.0f,%.0f), %d issue(s), %d element(s) in hidden containers not judged",
				info.Name, info.DeviceForm.Name, info.Width, info.Height, vp.X, vp.Y,
				screen.Min.X, screen.Min.Y, screen.Max.X, screen.Max.Y, #issues, closed))
			for j = 1, math.min(#issues, 15) do
				table.insert(out, issues[j])
			end
			if #issues > 15 then
				table.insert(out, string.format("  ... %d more", #issues - 15))
			end
		else
			table.insert(out, string.format("%s: not judged (%s)", info.Name, tostring(issues)))
		end
	end
	if i < #chosen or not KEEP then
		pcall(function()
			svc:StopSimulationAsync()
		end)
		task.wait(0.2)
	end
end
table.insert(out, KEEP and "kept the last device active: capture now, then StopSimulationAsync()" or "simulation stopped: Studio back to its own viewport")
return table.concat(out, "\n")

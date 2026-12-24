-- probe: ui-audit
-- datamodel: Client
-- params: minText=11
-- purpose: Objective UI checks on the live client: text too small to read, elements outside the window (OFFSCREEN)
--   or cut off by its edge (CLIPPED), borders a clipping container cuts (STROKECUT), ScreenGuis that reset on respawn (state lost), duplicates of one HUD. What
--   sits in a closed menu is counted, not judged: open the menu and run again. Run it at the target resolution;
--   then still LOOK at a capture - these checks cannot judge taste.
local player = game:GetService("Players").LocalPlayer
local vp = workspace.CurrentCamera.ViewportSize
-- The whole window in AbsolutePosition's coordinates, which start below the top bar.
local screen = game:GetService("GuiService"):GetInsetArea(Enum.ScreenInsets.None)
local out, names = {}, {}
local small, off, cut, closed, total, edges = 0, 0, 0, 0, 0, 0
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
local function strokeCut(g, screenGui)
	-- The first ancestor that contains g but not the border drawn around it, and how far the border reaches out.
	local stroke = g:FindFirstChildOfClass("UIStroke")
	if not stroke or not stroke.Enabled or stroke.Transparency >= 1 then return nil end
	local isText = g:IsA("TextLabel") or g:IsA("TextButton") or g:IsA("TextBox")
	if isText and stroke.ApplyStrokeMode ~= Enum.ApplyStrokeMode.Border then return nil end -- outlines the letters
	local p, s = g.AbsolutePosition, g.AbsoluteSize
	local least = math.min(s.X, s.Y)
	local wide = if stroke.StrokeSizingMode == Enum.StrokeSizingMode.ScaledSize then stroke.Thickness * least else stroke.Thickness
	local where = stroke.BorderStrokePosition
	local reach = 0
	if where == Enum.BorderStrokePosition.Outer then reach = wide elseif where == Enum.BorderStrokePosition.Center then reach = wide / 2 end
	reach += stroke.BorderOffset.Scale * least + stroke.BorderOffset.Offset
	if reach < 0.5 then return nil end
	local a = g.Parent
	while a and a ~= screenGui do
		if a:IsA("GuiObject") and (a.ClipsDescendants or a:IsA("CanvasGroup")) then
			local ap, as = a.AbsolutePosition, a.AbsoluteSize
			for _, room in { p.X - ap.X, p.Y - ap.Y, ap.X + as.X - p.X - s.X, ap.Y + as.Y - p.Y - s.Y } do
				if room >= -0.01 and room < reach - 0.25 then return a, reach end -- below 0: g itself is scrolled out
			end
		end
		a = a.Parent
	end
	return nil
end
for _, sg in player.PlayerGui:GetChildren() do
	if sg:IsA("ScreenGui") and sg.Enabled then
		names[sg.Name] = (names[sg.Name] or 0) + 1
		if sg.ResetOnSpawn and #sg:GetDescendants() > 20 then
			table.insert(out, "RESET " .. sg.Name .. " has ResetOnSpawn = true: rebuilt (and state lost) on every respawn")
		end
		local reported = {}
		for _, g in sg:GetDescendants() do
			local shown, free = false, true
			if g:IsA("GuiObject") and g.Visible then
				shown, free = standing(g, sg)
				if not shown then closed += 1 end
			end
			if shown and g.AbsoluteSize.X > 0 then
				total += 1
				local gone, x, y = lost(g, screen)
				if reported[g.Parent] then
					reported[g] = true -- its container is outside already: one line for the whole panel
				elseif free and gone then
					off += 1
					reported[g] = true
					if off <= 10 then table.insert(out, "OFFSCREEN " .. g:GetFullName()) end
				elseif free and (x > 2 or y > 2) then
					cut += 1
					if cut <= 10 then
						table.insert(out, string.format("CLIPPED %s loses %.0f of %.0f px across, %.0f of %.0f px down", g:GetFullName(), x, g.AbsoluteSize.X, y, g.AbsoluteSize.Y))
					end
				end
				local by, reach = strokeCut(g, sg)
				if by then
					edges += 1
					if edges <= 8 then
						table.insert(out, string.format("STROKECUT %s: its border reaches %.1f px out and %s clips it (BorderStrokePosition = Inner, or padding)", g:GetFullName(), reach, by.Name))
					end
				end
				if (g:IsA("TextLabel") or g:IsA("TextButton")) and not g.TextScaled and g.Text ~= "" and g.TextTransparency < 0.9 then
					-- effective size: multiply every UIScale on the way up to the ScreenGui
					local scale, a = 1, g
					while a and a:IsA("GuiObject") do
						local u = a:FindFirstChildOfClass("UIScale")
						if u then scale *= u.Scale end
						a = a.Parent
					end
					if g.TextSize * scale < {{minText}} then
						small += 1
						if small <= 8 then table.insert(out, string.format("SMALLTEXT %.0fpx %s %q", g.TextSize * scale, g:GetFullName(), g.Text:sub(1, 30))) end
					end
				end
			end
		end
	end
end
for n, c in names do
	if c > 1 then table.insert(out, "DUPLICATE ScreenGui " .. n .. " x" .. c .. " (a script runs twice or the gui is not cleaned up)") end
end
if closed > 0 then
	table.insert(out, 1, string.format("%d element(s) in hidden containers not judged: open the menu and run again", closed))
end
table.insert(out, 1, string.format("viewport %dx%d | visible gui objects %d | small text %d | off-screen %d | clipped %d | cut borders %d", vp.X, vp.Y, total, small, off, cut, edges))
return table.concat(out, "\n")

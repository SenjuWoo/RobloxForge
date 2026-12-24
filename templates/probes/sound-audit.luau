-- probe: sound-audit
-- datamodel: Client
-- params: seconds=30 listen=2 extra="" lookups=60
-- purpose: Which sounds will actually play? Collects the sound ids the place refers to: Sound and AudioPlayer
--   instances, rbxasset:// files and rbxassetid:// ids written in scripts, and `extra` (a comma-separated string or
--   a table of ids, e.g. extra=require(game.ReplicatedStorage.Shared.Ids).Audio; bare numbers in a config are only
--   found this way). An id in a script can be any asset, so each is looked up once on the web, lines that mention
--   sound first, at most `lookups` of them; the rest is counted as not classified. The probe waits up to `seconds`
--   for the sounds to load, plays each very quietly for `listen` seconds and reports the ones that never load, with
--   the engine's reason, and the ones that load but give no sound. A missing sound raises no error in the game - it
--   is just silent - and an upload can be refused by moderation hours after it succeeded, so run this in Play before
--   every release: uploaded sounds do not load in Edit. It also flags rbxasset:// files that are not stock Roblox
--   content: those live in the versioned Studio install folder, vanish on every Studio update and never exist for
--   real players.
local SoundService = game:GetService("SoundService")
local LogService = game:GetService("LogService")
local running = game:GetService("RunService"):IsRunning()
local EXTRA = {{extra}}
local ids, order = {}, {}
local from = { instances = 0, scripts = 0, extra = 0 }
local function add(id, source)
	if type(id) == "number" then
		id = "rbxassetid://" .. string.format("%.0f", id)
	end
	if type(id) ~= "string" then
		return
	end
	id = id:gsub("^%s+", ""):gsub("%s+$", "")
	if id:match("^%d+$") then
		id = "rbxassetid://" .. id
	end
	if id ~= "" and not ids[id] then
		ids[id] = true
		order[#order + 1] = id
		from[source] += 1
	end
end
local likely, other, noted = {}, {}, {} -- rbxassetid:// ids written in scripts
local roots = { workspace, SoundService, game:GetService("ReplicatedStorage"), game:GetService("ReplicatedFirst"),
	game:GetService("StarterGui"), game:GetService("StarterPack"), game:GetService("StarterPlayer") }
for _, root in roots do
	for _, d in root:GetDescendants() do
		if d:IsA("Sound") then
			add(d.SoundId, "instances")
		elseif d:IsA("AudioPlayer") then
			add(d.Asset, "instances")
		elseif d:IsA("LuaSourceContainer") then
			local ok, src = pcall(function()
				return d.Source
			end)
			if ok and type(src) == "string" then
				for _, ext in { "wav", "mp3", "ogg" } do
					for id in src:gmatch("rbxasset://[%w_/%.%- ]+%." .. ext) do
						add(id, "scripts")
					end
				end
				for line in src:gmatch("[^\n]+") do
					local words = line:lower()
					local sounds = words:find("sound") or words:find("audio") or words:find("music") or words:find("sfx")
					for id in line:gmatch("rbxassetid://%d+") do
						if not noted[id] then
							noted[id] = true
							table.insert(if sounds then likely else other, id)
						end
					end
				end
			end
		end
	end
end
if type(EXTRA) == "table" then
	for _, id in EXTRA do
		add(id, "extra")
	end
else
	for id in string.gmatch(EXTRA, "[^,]+") do
		add(id, "extra")
	end
end
local asked, unsure = 0, 0
for _, list in { likely, other } do
	for _, id in list do
		if ids[id] then
			continue
		end
		local ok, info = false, nil
		if asked < {{lookups}} then
			asked += 1
			ok, info = pcall(function()
				return game:GetService("MarketplaceService"):GetProductInfoAsync(tonumber(id:match("%d+")))
			end)
		end
		if not ok then
			unsure += 1
		elseif info.AssetTypeId == Enum.AssetType.Audio.Value then
			add(id, "scripts")
		end
	end
end
local unclassified = string.format(
	"%d id(s) in scripts not classified (over lookups={{lookups}}, or the lookup failed): raise lookups or pass the sounds in extra",
	unsure)
if #order == 0 then
	return "NO SOUND IDS FOUND, so nothing was checked: run where the sounds exist, or pass them, e.g. extra=require(path.to.config).Audio"
		.. (if unsure > 0 then "\n" .. unclassified else "")
end

local probes, loudest = {}, {}
for _, id in order do
	local s = Instance.new("Sound")
	s.Name, s.SoundId, s.Volume = "ForgeSoundAudit", id, 0.02
	s.Parent = SoundService
	probes[id], loudest[id] = s, 0
end
local function loaded(id)
	return probes[id].IsLoaded and probes[id].TimeLength > 0
end
local function reason(id)
	-- the engine names the asset and the cause in the log, e.g. "Asset is not approved for the requester"
	local digits = id:match("%d%d%d%d%d+")
	local needle = digits or id
	for _, entry in LogService:GetLogHistory() do
		if entry.message:find(needle, 1, true) and entry.message:lower():find("fail") then
			return "  (" .. entry.message:sub(1, 160) .. ")"
		end
	end
	return ""
end
-- Wait until every sound has loaded or the engine has said why it will not: one refused id must not cost the
-- full wait, and a slow one must not be called missing.
local started, checked = os.clock(), os.clock()
local refused = {}
while os.clock() - started < {{seconds}} do
	if os.clock() - checked > 2 then
		checked = os.clock()
		for _, id in order do
			refused[id] = not loaded(id) and reason(id) ~= ""
		end
	end
	local waiting = false
	for _, id in order do
		if not loaded(id) and not refused[id] then
			waiting = true
			break
		end
	end
	if not waiting then
		break
	end
	task.wait(0.2)
end
local took = os.clock() - started

for _, id in order do
	if loaded(id) then
		probes[id]:Play()
	end
end
local listening = os.clock()
while #order > 0 and os.clock() - listening < {{listen}} do
	task.wait(0.05)
	for _, id in order do
		loudest[id] = math.max(loudest[id], probes[id].PlaybackLoudness)
	end
end

local missing, silent, localOnly, count, heard = {}, {}, {}, 0, 0
for _, id in order do
	if not loaded(id) then
		missing[#missing + 1] = id .. reason(id)
	else
		count += 1
		if loudest[id] > 0 then
			heard += 1
		else
			silent[#silent + 1] = id
		end
	end
	-- Stock content sits directly in sounds/; a subfolder is something a tool copied into this install.
	if id:match("^rbxasset://sounds/[^/]+/") then
		localOnly[#localOnly + 1] = id
	end
	probes[id]:Destroy()
end
local out = { string.format("%d sound ids after %.1f s: %d load, %d do NOT load, %d heard", #order, took, count, #missing, heard) }
out[#out + 1] = string.format("found on Sound/AudioPlayer instances %d, in scripts %d, in extra %d", from.instances, from.scripts, from.extra)
if unsure > 0 then
	out[#out + 1] = unclassified
end
if not running then
	out[#out + 1] = "NOT IN PLAY: uploaded sounds do not load in Edit, so nothing below proves one is broken. Start Play and run this on the Client."
end
for _, id in missing do
	out[#out + 1] = "NOT LOADED  " .. id
end
if count > 0 and heard == 0 then
	out[#out + 1] = "Nothing was heard at all: the audio output is muted or suspended, so loudness proves nothing here."
else
	for _, id in silent do
		out[#out + 1] = string.format("SILENT  %s  (loaded, no level in its first %s s: a quiet start, or an empty file)", id, tostring({{listen}}))
	end
end
if #localOnly > 0 then
	out[#out + 1] = string.format(
		"%d id(s) are local Studio content (rbxasset://sounds/<folder>/...): wiped by a Studio update and absent for players; upload them as audio assets before shipping. First: %s",
		#localOnly, localOnly[1])
end
return table.concat(out, "\n")

--!nocheck
-- Engine doubles for the sound-audit probe: a clock that task.wait advances, sounds that load after a delay.
-- `SOUNDS[id] = { after = seconds or nil, level = loudness }` is set by the test before the probe text, and so are
-- `SCRIPTS` (sources of scripts in the place) and `ASSETS` (asset id -> type id for the web lookup), both optional.
local clock = 0
local realOs = os
os = setmetatable({ clock = function() return clock end }, { __index = realOs })
task = { wait = function(s) clock += s or 1 / 60 return s end }

local log = {}
local live = 0
local function sound()
	live += 1
	local data = { born = clock, playing = false }
	return setmetatable({}, {
		__index = function(_, key)
			local spec = SOUNDS[data.SoundId] or {}
			local ready = spec.after ~= nil and clock - data.born >= spec.after
			if key == "IsLoaded" then
				return ready
			elseif key == "TimeLength" then
				return if ready then 3 else 0
			elseif key == "PlaybackLoudness" then
				return if ready and data.playing then (if MUTED then 0 else spec.level or 0) else 0
			elseif key == "Play" then
				return function() data.playing = true end
			elseif key == "Destroy" then
				return function() live -= 1 end
			end
			return data[key]
		end,
		__newindex = function(_, key, value)
			data[key] = value
			if key == "SoundId" and SOUNDS[value] and SOUNDS[value].refused then
				table.insert(log, { message = "Failed to load sound " .. value .. ": " .. SOUNDS[value].refused })
			end
		end,
	})
end
Instance = { new = sound }

local function inst(class, props)
	return setmetatable({ IsA = function(_, c) return c == class end }, { __index = props })
end
local place = {}
for id, spec in SOUNDS do
	if spec.at then
		table.insert(place, inst(spec.at, if spec.at == "Sound" then { SoundId = id } else { Asset = id }))
	end
end
for _, source in SCRIPTS or {} do
	table.insert(place, inst("LuaSourceContainer", { Source = source }))
end
Enum = { AssetType = { Audio = { Value = 3 } } }
LOOKUPS = 0
local function container(list)
	return { GetDescendants = function() return list end }
end
workspace = container(place)
game = { GetService = function(_, name)
	if name == "LogService" then
		return { GetLogHistory = function() return log end }
	elseif name == "RunService" then
		return { IsRunning = function() return not EDIT end }
	elseif name == "MarketplaceService" then
		return { GetProductInfoAsync = function(_, id)
			LOOKUPS += 1
			return { AssetTypeId = (ASSETS or {})[id] or error("no such asset") }
		end }
	end
	return container({})
end }
function __left() return live end

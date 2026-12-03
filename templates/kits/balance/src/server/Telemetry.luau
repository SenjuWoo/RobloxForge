--!strict
-- Playtest telemetry to the Studio console: one line per event, `TELEMETRY {"event":...}`.
-- `rbforge telemetry --live --out fights.csv` turns the console into a CSV. Studio only: a live server prints
-- nothing, sends nothing and writes no data store.
--   Telemetry.event("fight_end", { enemy = "Wolf", weapon = "Sword", seconds = 7.2, damage_taken = 31 })
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")

local Telemetry = {}

local enabled = RunService:IsStudio()
local started = os.clock()

function Telemetry.event(name: string, fields: { [string]: any }?)
	if not enabled then
		return
	end
	local row: { [string]: any } = { event = name, t = math.floor((os.clock() - started) * 100) / 100 }
	local extra: { [string]: any } = fields or {}
	for k, v in pairs(extra) do
		row[k] = v
	end
	local ok, line = pcall(HttpService.JSONEncode, HttpService, row)
	if ok then
		print("TELEMETRY " .. line)
	end
end

return Telemetry

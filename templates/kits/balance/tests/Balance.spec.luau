--!strict
-- Balance model (offline, Lune): reads the SAME table the game reads and prints what a fight and an hour look
-- like at each skill level. `rbforge check` runs it with the other specs; a tuning change that leaves the
-- design targets fails the gate before anyone opens Studio.
--
-- Bots are smoke tests only: a bot plays the code, not the balance. Real numbers come from playtests
-- (`rbforge telemetry --live --out fights.csv`); put what they show back into Combat.Skills.
local Combat = require("../src/shared/Combat")

local function timeToKill(w: Combat.Weapon, e: Combat.Enemy, s: Combat.Skill): number
	local hits = math.ceil(e.Health / w.Damage)
	return hits / s.HitRate * w.Cooldown
end

local function damageTaken(seconds: number, e: Combat.Enemy, s: Combat.Skill): number
	return seconds / e.AttackInterval * e.Damage * (1 - s.DodgeRate)
end

local function goldPerHour(seconds: number, e: Combat.Enemy): number
	return 3600 / (seconds + Combat.TravelSecondsPerKill) * e.Gold
end

local function sorted(t: { [string]: any }): { string }
	local keys = {}
	for k in t do
		table.insert(keys, k)
	end
	table.sort(keys)
	return keys
end

print("weapon,enemy,skill,ttk_s,damage_taken,share_of_health,gold_per_hour")
local failures = {}
for _, wName in sorted(Combat.Weapons) do
	for _, eName in sorted(Combat.Enemies) do
		local w, e = Combat.Weapons[wName], Combat.Enemies[eName]
		local last = math.huge
		for _, sName in { "Novice", "Average", "Expert" } do
			local s = Combat.Skills[sName]
			local ttk = timeToKill(w, e, s)
			local taken = damageTaken(ttk, e, s)
			local share = taken / Combat.PlayerHealth
			local gph = goldPerHour(ttk, e)
			print(string.format("%s,%s,%s,%.1f,%.1f,%.2f,%.0f", wName, eName, sName, ttk, taken, share, gph))
			if ttk > last then
				table.insert(failures, `{wName} vs {eName}: {sName} kills slower than the skill below`)
			end
			last = ttk
			if sName == "Average" then
				local t = Combat.Targets
				if ttk < t.TimeToKill.Min or ttk > t.TimeToKill.Max then
					table.insert(
						failures,
						string.format(
							"%s vs %s: time to kill %.1f s outside %g-%g",
							wName,
							eName,
							ttk,
							t.TimeToKill.Min,
							t.TimeToKill.Max
						)
					)
				end
				if share > t.DamageTakenShare.Max then
					table.insert(
						failures,
						string.format(
							"%s vs %s: takes %.0f%% of health, over %.0f%%",
							wName,
							eName,
							share * 100,
							t.DamageTakenShare.Max * 100
						)
					)
				end
			end
		end
	end
end
for _, eName in sorted(Combat.Enemies) do
	local best = 0
	for _, wName in sorted(Combat.Weapons) do
		local ttk = timeToKill(Combat.Weapons[wName], Combat.Enemies[eName], Combat.Skills.Average)
		best = math.max(best, goldPerHour(ttk, Combat.Enemies[eName]))
	end
	local g = Combat.Targets.GoldPerHour
	if best < g.Min or best > g.Max then
		table.insert(failures, string.format("%s: %.0f gold/hour outside %g-%g", eName, best, g.Min, g.Max))
	end
end

assert(#failures == 0, "balance targets missed:\n  " .. table.concat(failures, "\n  "))
print("Balance.spec: ok")

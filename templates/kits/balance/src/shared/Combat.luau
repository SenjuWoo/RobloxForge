--!strict
-- Combat and economy numbers: the ONE table the game and the balance model both read.
-- Pure data: no game:GetService, no require of game code, so Lune can load it offline
-- (tests/Balance.spec.luau) and the server can require it unchanged.

export type Weapon = { Damage: number, Cooldown: number }
export type Enemy = { Health: number, Damage: number, AttackInterval: number, Gold: number }
export type Skill = { HitRate: number, DodgeRate: number }

local Combat = {
	PlayerHealth = 100,
	TravelSecondsPerKill = 6, -- walking to the next enemy, looting

	Weapons = {
		Sword = { Damage = 18, Cooldown = 0.8 },
		Bow = { Damage = 11, Cooldown = 0.55 },
	} :: { [string]: Weapon },

	Enemies = {
		Wolf = { Health = 60, Damage = 7, AttackInterval = 1.6, Gold = 4 },
		Brute = { Health = 220, Damage = 11, AttackInterval = 2.2, Gold = 15 },
	} :: { [string]: Enemy },

	-- How players of different skill play the same fight. A model, not a promise: playtest telemetry corrects it.
	Skills = {
		Novice = { HitRate = 0.5, DodgeRate = 0.1 },
		Average = { HitRate = 0.7, DodgeRate = 0.3 },
		Expert = { HitRate = 0.9, DodgeRate = 0.6 },
	} :: { [string]: Skill },

	-- Design targets the model must stay inside. Change these on purpose, never to make a red spec green.
	Targets = {
		TimeToKill = { Min = 2, Max = 20 }, -- seconds, Average skill, every weapon x enemy
		DamageTakenShare = { Max = 0.6 }, -- of PlayerHealth per fight, Average skill
		GoldPerHour = { Min = 600, Max = 6000 }, -- Average skill, best weapon, per enemy type
	},
}

return Combat

--!strict
-- Runs under Lune with every `rbforge check`. Drives the guard with the picture a server really gets of a
-- client-owned body: smoothed, looked at twice a second, at every phase between a jump and a look.
local MovementGuard = require("../src/server/MovementGuard")

local LIMITS: MovementGuard.Limits = { speed = 24, allowance = 24 } -- a sprint, one second of stall forgiven
local FRAME = 1 / 60
local LOOK = 0.5

local function at(x: number, z: number?): Vector3
	return { X = x, Y = 3, Z = z or 0 } :: any -- the guard only reads X and Z; Lune has no Vector3
end

-- Runs `path(t)` (where the client says it is) for `seconds`; the server sees it glide `glide` seconds behind.
-- Returns the final x and how many moves were refused.
local function drive(path: (number) -> number, seconds: number, phase: number, glide: number): (number, number)
	local shown, offset, refused = path(0), 0, 0
	local track = MovementGuard.new(at(shown), 0)
	local nextLook = phase
	for i = 1, math.floor(seconds / FRAME) do
		local now = i * FRAME
		local goal = path(now) - offset
		shown += (goal - shown) * math.min(1, FRAME / glide * 3)
		if now >= nextLook then
			nextLook += LOOK
			local back = MovementGuard.look(track, at(shown), now, LIMITS)
			if back then
				refused += 1
				offset += goal - back.X -- the client goes on from where the server put it
				shown = back.X
				MovementGuard.place(track, back, now)
			end
		end
	end
	return shown, refused
end

local worstGain = 0
for frame = 0, 29 do
	for _, glide in { 0.05, 0.2, 0.4 } do
		local phase = frame * FRAME
		-- One 180-stud teleport while standing still.
		local x, refused = drive(function(t)
			return if t < 2 then 0 else 180
		end, 6, phase, glide)
		assert(refused >= 1, `a 180-stud jump passed (look phase {frame}, glide {glide})`)
		worstGain = math.max(worstGain, x)

		-- A steady sprint at the limit is nobody's cheat.
		local _, sprint = drive(function(t)
			return 24 * t
		end, 6, phase, glide)
		assert(sprint == 0, `an honest sprint was refused {sprint} times (look phase {frame}, glide {glide})`)

		-- A client that stalls for 0.8 s and then catches up is not one either.
		local _, stall = drive(function(t)
			return 24 * (if t > 2 and t < 2.8 then 2 else t)
		end, 6, phase, glide)
		assert(stall == 0, `a network stall was refused {stall} times (look phase {frame}, glide {glide})`)

		-- Half again as fast as allowed is caught once the allowance is used up.
		local _, fast = drive(function(t)
			return 36 * t
		end, 8, phase, glide)
		assert(fast >= 1, `a speed hack passed (look phase {frame}, glide {glide})`)
	end
end
assert(worstGain < 1, `a refused jump still gained {worstGain} studs: it went back to a point inside the jump`)

-- The server's own teleport is not a violation, and the late old position after it is ignored.
local track = MovementGuard.new(at(0), 0)
MovementGuard.place(track, at(500), 1)
assert(MovementGuard.look(track, at(0), 1.2, LIMITS) == nil, "the old position arrives late: wait for it")
assert(MovementGuard.look(track, at(500), 1.8, LIMITS) == nil, "standing where the server put it")

-- NaN passes every comparison, so it has to be refused by name.
local back = MovementGuard.look(track, at(0 / 0), 2.3, LIMITS)
assert(back and back.X == 500, "NaN coordinates were accepted")

print("MovementGuard.spec: ok")

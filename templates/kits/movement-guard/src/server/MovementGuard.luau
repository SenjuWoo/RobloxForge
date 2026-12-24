--!strict
-- Pace check for bodies their own client simulates (player characters). Pure rules: no services, no
-- instances, so the spec runs it offline. The server looks at each body a few times a second and calls
-- `look`; a returned position means "that move was impossible, put the body there".
--
-- The server's copy of a client-owned body is smoothed: a teleport arrives as a glide over a few tenths of a
-- second. A look can fall halfway through it, still inside the lag allowance. So the guard keeps two
-- positions: the last one seen, and the last one that owed nothing. A refused body goes back to the second.
export type Track = {
	seen: Vector3,
	at: number,
	clean: Vector3,
	debt: number, -- studs travelled beyond what the speed allows, paid back by slower movement
	quietUntil: number,
}

export type Limits = {
	speed: number, -- fastest honest horizontal speed right now, studs per second (sprint, dash, vehicle)
	allowance: number, -- studs a body may be ahead: speed x the longest network stall you forgive
}

local MovementGuard = {}

-- After the server moves a body, its old position can still arrive for a moment.
MovementGuard.SETTLE_SECONDS = 0.6

function MovementGuard.new(position: Vector3, now: number): Track
	return { seen = position, at = now, clean = position, debt = 0, quietUntil = now }
end

-- Call whenever the server itself moves the body: spawn, teleporter, knockback end, or a refused move.
function MovementGuard.place(track: Track, position: Vector3, now: number)
	track.seen, track.clean, track.at, track.debt = position, position, now, 0
	track.quietUntil = now + MovementGuard.SETTLE_SECONDS
end

-- nil: fine. A position: refuse the move, PivotTo there, then call `place` with it.
function MovementGuard.look(track: Track, position: Vector3, now: number, limits: Limits): Vector3?
	local elapsed = now - track.at
	if now < track.quietUntil or elapsed <= 0 then
		return nil
	end
	local dx, dz = position.X - track.seen.X, position.Z - track.seen.Z
	local moved = math.sqrt(dx * dx + dz * dz)
	if moved ~= moved or moved == math.huge then
		return track.clean -- NaN or infinite coordinates pass every comparison below
	end
	local debt = math.max(0, track.debt + moved - limits.speed * elapsed)
	if debt > limits.allowance then
		return track.clean
	end
	track.seen, track.at, track.debt = position, now, debt
	if debt == 0 then
		track.clean = position
	end
	return nil
end

return MovementGuard

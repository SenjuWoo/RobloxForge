# Player data with raw DataStoreService (session-locked)

Use this when a project can't use ProfileStore. It shows every moving part: session lock, retries,
autosave with jitter, and shutdown flushing. Keep it in `ServerScriptService`.

The lock belongs to one session (one player's visit), not to a server, and a save writes only while the
record still carries that session's lock. So whatever arrives after the leave save (an autosave already in
flight, a late retry) changes nothing.

```luau
--!strict
local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")

local STORE = DataStoreService:GetDataStore("PlayerData")
local AUTOSAVE_INTERVAL = 180
local LOCK_EXPIRY = 600 -- a lock older than this is considered abandoned (crashed server)

type PlayerData = { version: number, coins: number, inventory: { [string]: number } }
type Record = { data: PlayerData, lock: { id: string, time: number }? }
type Session = { id: string, data: PlayerData }

local function defaultData(): PlayerData
	return { version = 1, coins = 0, inventory = {} }
end

local sessions: { [Player]: Session } = {}
local openWork = 0 -- loads and leave saves in progress; the server stays open for them

local function withRetries<T>(label: string, fn: () -> T): (boolean, T?)
	local waitTime = 1
	for attempt = 1, 5 do
		local ok, result = pcall(fn)
		if ok then
			return true, result
		end
		warn(`{label} failed (attempt {attempt}): {result}`)
		task.wait(waitTime + math.random())
		waitTime = math.min(waitTime * 2, 16)
	end
	return false, nil
end

local function keyFor(player: Player): string
	return `User_{player.UserId}`
end

-- Take the lock for this session and return the data, or nil while another session still holds it.
local function load(player: Player, id: string): PlayerData?
	local loaded: PlayerData? = nil
	local ok = withRetries("load", function()
		STORE:UpdateAsync(keyFor(player), function(record: Record?): (Record?, { number }?)
			local now = os.time()
			local current: Record = record or { data = defaultData(), lock = nil }
			local lock = current.lock
			if lock and lock.id ~= id and now - lock.time < LOCK_EXPIRY then
				loaded = nil
				return nil, nil -- cancel the write: another session owns this data
			end
			current.lock = { id = id, time = now }
			loaded = current.data
			return current, { player.UserId } -- links the key to its player; a write without the IDs clears them
		end)
		return true
	end)
	return if ok then loaded else nil
end

local function save(player: Player, session: Session, release: boolean)
	withRetries("save", function()
		STORE:UpdateAsync(keyFor(player), function(record: Record?): (Record?, { number }?)
			if not record or not record.lock or record.lock.id ~= session.id then
				return nil, nil -- released already, or taken over: this copy is no longer the newest
			end
			record.data = session.data
			record.lock = if release then nil else { id = session.id, time = os.time() }
			return record, { player.UserId }
		end)
		return true
	end)
end

local function startSession(player: Player)
	local id = HttpService:GenerateGUID(false)
	local data: PlayerData? = nil
	for _ = 1, 3 do -- the previous session may still be releasing the lock after a teleport or a quick rejoin
		data = load(player, id)
		if data or player.Parent ~= Players then
			break
		end
		task.wait(5)
	end
	if player.Parent ~= Players then
		if data then -- left while loading: PlayerRemoving found no session, so the lock is released here
			save(player, { id = id, data = data }, true)
		end
	elseif data then
		sessions[player] = { id = id, data = data }
	else
		player:Kick("Your data could not be loaded. Please rejoin shortly.")
	end
end

local function endSession(player: Player)
	local session = sessions[player]
	if session then
		sessions[player] = nil -- PlayerRemoving and BindToClose both come here; the first one saves
		save(player, session, true)
	end
end

local function track(work: (Player) -> (), player: Player)
	openWork += 1
	work(player)
	openWork -= 1
end

Players.PlayerAdded:Connect(function(player)
	track(startSession, player)
end)
for _, player in Players:GetPlayers() do
	task.spawn(track, startSession, player)
end

Players.PlayerRemoving:Connect(function(player)
	track(endSession, player)
end)

task.spawn(function()
	task.wait(math.random() * AUTOSAVE_INTERVAL) -- stagger servers
	while true do
		for player, session in sessions do
			task.spawn(save, player, session, false)
		end
		task.wait(AUTOSAVE_INTERVAL)
	end
end)

game:BindToClose(function()
	repeat -- again each frame: a load that finishes now opens a session that has to be closed too
		for player in sessions do
			task.spawn(track, endSession, player)
		end
		task.wait()
	until openWork == 0 and next(sessions) == nil
end)
```

## Notes

- `UpdateAsync`'s transform can run more than once (on conflicts); keep it side-effect free apart from
  capturing the result as above.
- `BindToClose` has about 30 seconds in total. Save all players in parallel, not sequentially.
- A crashed server leaves a stale lock; `LOCK_EXPIRY` recovers after 10 minutes. ProfileStore
  resolves conflicts faster by messaging the lock holder.
- A save that finds another lock while its player is still here means another server took the data over
  (this one stalled past `LOCK_EXPIRY`). Nothing the player does from then on is kept, so kick them.
- In Studio, use a separate data store name (e.g. `PlayerData_Studio`) or a separate test universe.
- Log failures to analytics; if a save ultimately fails on leave, the next server loads the last
  good version — never write partial or default data over a failed load.

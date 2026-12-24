# Checks for guide samples that can be run: the code a reader copies out of a guide, against engine doubles.
# Executed by run_tests.py in its own namespace (`check`, `tempdir`, `os`, ... are in scope).
import re as _gre
import shutil as _gsh
import subprocess as _gsp


def _guide_lune(text):
    """Run Luau under Lune and return stdout; None when Lune is absent (an error in CI)."""
    if not _gsh.which("lune"):
        if os.environ.get("CI"):
            raise AssertionError("lune is required in CI (scripts/install_ci_tools.py lune)")
        return None
    with tempdir() as d:
        path = os.path.join(d, "t.luau")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("--!nocheck\n" + text)
        done = _gsp.run(["lune", "run", path], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def _guide_sample(*path):
    """The first Luau block of a guide, unchanged."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "skills", *path), encoding="utf-8") as fh:
        return _gre.search(r"```luau\n(.*?)```", fh.read(), _gre.S).group(1)


# Virtual time, one shared store and as many servers as a case needs, so every race runs in the same order
# each time. The store hands out copies, transforms half way through a call, writes at its end (also when the
# server has closed since) and runs the transform again when another write came in between.
_DATASTORE_WORLD = r'''
local now, queue, serial = 0, {}, 0
local task = {}
function task.wait(t)
	serial += 1
	table.insert(queue, { at = now + math.max(t or 0, 0.02), serial = serial, thread = coroutine.running() })
	return coroutine.yield()
end
local function landAfter(t, fn)
	serial += 1
	table.insert(queue, { at = now + t, serial = serial, land = fn })
end
local function resume(thread, ...)
	local ok, err = coroutine.resume(thread, ...)
	if not ok then
		error(debug.traceback(thread, tostring(err)), 0)
	end
end
function task.spawn(fn, ...)
	resume(coroutine.create(fn), ...)
end
local function run(untilTime)
	while true do
		table.sort(queue, function(a, b)
			return if a.at == b.at then a.serial < b.serial else a.at < b.at
		end)
		if not queue[1] or queue[1].at > untilTime then
			now = untilTime
			return
		end
		local nextUp = table.remove(queue, 1)
		now = nextUp.at
		if nextUp.land then
			nextUp.land()
		else
			resume(nextUp.thread)
		end
	end
end
local os = { time = function() return math.floor(now) end }
local math = setmetatable({ random = function() return 0.5 end }, { __index = math })
local warn = function() end

local function copy(value)
	if type(value) ~= "table" then
		return value
	end
	local out = {}
	for key, child in value do
		out[key] = copy(child)
	end
	return out
end

local stored, storedIds, version, plan, calls = nil, nil, 0, {}, 0
local function reset(newPlan)
	now, queue, stored, storedIds, version, plan, calls = 0, {}, nil, nil, 0, newPlan or {}, 0
end
local store = {}
function store:UpdateAsync(_key, transform)
	calls += 1
	local step = plan[calls] or {}
	local half = (step.takes or plan.takes or 0.1) / 2
	while true do
		task.wait(half)
		if step.fails then
			error("502: the service is unavailable")
		end
		local seen, landed = version, false
		local value, ids = transform(copy(stored))
		if value == nil then
			return nil
		end
		value, ids = copy(value), copy(ids)
		landAfter(half, function()
			if version == seen then
				stored, storedIds, version, landed = value, ids, version + 1, true
			end
		end)
		task.wait(half)
		if landed then
			return copy(value)
		end
	end
end

local guids = 0
local function newServer(name)
	local onAdded, onRemoving, onClose, server = nil, nil, nil, {}
	local Players = { GetPlayers = function() return {} end }
	Players.PlayerAdded = { Connect = function(_, fn) onAdded = fn end }
	Players.PlayerRemoving = { Connect = function(_, fn) onRemoving = fn end }
	local services = {
		DataStoreService = { GetDataStore = function() return store end },
		HttpService = { GenerateGUID = function() guids += 1 return "guid-" .. guids end },
		Players = Players,
		RunService = { IsStudio = function() return false end },
	}
	local game = {
		JobId = name,
		GetService = function(_, service) return services[service] end,
		BindToClose = function(_, fn) onClose = fn end,
	}
	local sessions = (function()
__SAMPLE__
return sessions
	end)()
	function server.join()
		local player = { UserId = 7, Parent = Players }
		player.Kick = function() player.kicked = true end
		task.spawn(onAdded, player)
		return player
	end
	function server.leave(player)
		player.Parent = nil
		task.spawn(onRemoving, player)
	end
	-- The server is gone once the bound function returns: only a write already on its way still lands.
	function server.close()
		task.spawn(function()
			onClose()
			server.closedAt = now
			for index = #queue, 1, -1 do
				if queue[index].thread then
					table.remove(queue, index)
				end
			end
		end)
	end
	function server.data(player)
		local session = sessions[player]
		return session and (session.data or session)
	end
	return server
end
local function lock()
	return if stored and stored.lock then "HELD" else "free"
end
'''


def _datastore_cases(cases):
    sample = _guide_sample("roblox-data-stores", "references", "raw-datastore.md")
    return _guide_lune(_DATASTORE_WORLD.replace("__SAMPLE__", sample) + cases)


@check("guides: the raw DataStore sample frees the session lock when the player leaves while loading")
def _():
    out = _datastore_cases(r'''
reset({ takes = 1 })
local a, b = newServer("a"), newServer("b")
local early = a.join()
run(0.1)
a.leave(early)
run(30)
print("left while loading: " .. lock())
local again = b.join()
run(60)
print("next server: " .. (if b.data(again) and not again.kicked then "loaded" else "refused"))
b.leave(again)
run(70)

-- The only player of a server leaves while loading, so the server closes at once.
for _, moment in { 0.1, 0.6 } do
	reset({ takes = 1 })
	local c = newServer("c")
	local only = c.join()
	run(moment)
	c.leave(only)
	c.close()
	run(40)
	print(`closed at {moment}: ` .. lock() .. (if c.closedAt and c.closedAt < 30 then " in time" else " LATE"))
end
''')
    if out is None:
        return "skip: lune not installed"
    assert "left while loading: free" in out and "next server: loaded" in out, out
    assert "closed at 0.1: free in time" in out and "closed at 0.6: free in time" in out, out


@check("guides: in the raw DataStore sample no autosave or retry writes after the leave save")
def _():
    out = _datastore_cases(r'''
-- The first autosave pass is at t = 90. Leave at every moment around it, with either save the slower one.
local held, lost, tried = 0, 0, 0
for _, takes in { { 1.5, 0.5 }, { 0.5, 1.5 } } do
	for step = 0, 40 do
		reset({ [2] = { takes = takes[1] }, [3] = { takes = takes[2] }, takes = 0.5 })
		local a = newServer("a")
		local player = a.join()
		run(80)
		a.data(player).coins = 5
		run(88 + step * 0.1)
		a.data(player).coins = 9
		a.leave(player)
		run(130)
		tried += 1
		held += if stored.lock then 1 else 0
		lost += if stored.data.coins ~= 9 then 1 else 0
	end
end
print(`race: {tried} tried, {held} held, {lost} lost`)

-- An autosave that keeps failing on server a lands after server b has loaded, saved and released.
reset({ [2] = { fails = true }, [4] = { fails = true }, [5] = { fails = true }, [6] = { fails = true } })
local a, b = newServer("a"), newServer("b")
local player = a.join()
run(90.05)
a.leave(player)
run(91)
local moved = b.join()
run(120)
b.data(moved).coins = 50
b.leave(moved)
run(170)
print("late retry: coins " .. stored.data.coins .. " lock " .. lock())

-- Back on the same server while the leave save is still retrying.
reset({ [2] = { fails = true }, [3] = { fails = true } })
local c = newServer("c")
local first = c.join()
run(10)
c.data(first).coins = 3
c.leave(first)
run(11)
local second = c.join()
run(60)
print("same server: coins " .. c.data(second).coins)
c.data(second).coins = 8
c.leave(second)
run(80)
print("same server after: coins " .. stored.data.coins .. " lock " .. lock())

-- The ids that link the key to its player survive every write.
reset()
local d = newServer("d")
local linked = d.join()
run(1)
print("linked on load: " .. tostring(storedIds and storedIds[1]))
d.data(linked).coins = 4
d.close()
run(40)
print("closed: coins " .. stored.data.coins .. " lock " .. lock() .. " linked " .. tostring(storedIds and storedIds[1]))
''')
    if out is None:
        return "skip: lune not installed"
    assert "race: 82 tried, 0 held, 0 lost" in out, out
    assert "late retry: coins 50 lock free" in out, out
    assert "same server: coins 3" in out and "same server after: coins 8 lock free" in out, out
    assert "linked on load: 7" in out and "closed: coins 4 lock free linked 7" in out, out


@check("guides: every Luau sample in the specialist guides parses")
def _():
    if not _gsh.which("stylua"):
        if os.environ.get("CI"):
            raise AssertionError("stylua is required in CI (scripts/install_ci_tools.py stylua)")
        return "skip: stylua not installed"
    skills = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills")
    with tempdir() as d:
        count = 0
        for folder, _dirs, files in os.walk(skills):
            for name in files:
                guide = os.path.relpath(os.path.join(folder, name), skills).replace(os.sep, "/")
                # The router's own references have the same check in run_tests.py ("docs: reference samples").
                if not name.endswith(".md") or guide.startswith("roblox-game-development/"):
                    continue
                with open(os.path.join(folder, name), encoding="utf-8") as fh:
                    blocks = _luau_blocks(fh.read())
                for line, code in blocks:
                    count += 1
                    target = os.path.join(d, "%s__%d.luau" % (guide.replace("/", "__"), line))
                    with open(target, "w", encoding="utf-8", newline="\n") as fh:
                        fh.write(code)
        assert count > 50, "only %d samples found" % count
        # One process for all of them. Exit 1 = formatting only, 2 = at least one file does not parse.
        done = _gsp.run(["stylua", "--check", "--output-format", "summary", d], capture_output=True, text=True,
                        encoding="utf-8")
    assert done.returncode in (0, 1), done.stderr[-2000:]

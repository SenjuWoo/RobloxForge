--!strict
-- Studio-only dev bridge: the game exposes named state and fixtures here, and a test or `rbforge exec` reaches
-- them through ServerStorage.DevBridge (a BindableFunction made by Bridge.server.luau).
--
-- Why: execute_luau keeps its own module cache, so `require` there sees a fresh copy of a module, not the
-- game's state; and threads a servertest script starts die when it reports. A BindableFunction invoked from
-- either one runs its handler in the bridge script, inside the game's own module cache, and a thread the
-- handler starts belongs to the bridge script, so it keeps running (both checked live, 2026-12-02).
--
-- In game code (server side):
--   local DevBridge = require(ServerScriptService.Server.Dev.DevBridge)
--   DevBridge.expose("coins", function(arg) return Economy.coinsOf(arg) end, function(arg, v) Economy.set(arg, v) end)
--   DevBridge.fixture("wave", function(isStopped, size) while not isStopped() do Spawner.spawn(size) task.wait(9) end end)
-- From exec or a test:
--   game:GetService("ServerStorage").DevBridge:Invoke("get", "coins", "Player1")
--   game:GetService("ServerStorage").DevBridge:Invoke("fixture", "wave", 3)   -- keeps running after the test
--   game:GetService("ServerStorage").DevBridge:Invoke("stop", "wave")
-- Everything is a no-op outside Studio: a live server never registers or answers anything.
local RunService = game:GetService("RunService")

export type Getter = (arg: any) -> any
export type Setter = (arg: any, value: any) -> ()
export type Fixture = (isStopped: () -> boolean, ...any) -> ()

local DevBridge = {}

local enabled = RunService:IsStudio()
local values: { [string]: { get: Getter, set: Setter? } } = {}
local fixtures: { [string]: Fixture } = {}
local running: { [string]: { stopped: boolean } } = {}

function DevBridge.expose(name: string, get: Getter, set: Setter?)
	if enabled then
		values[name] = { get = get, set = set }
	end
end

function DevBridge.fixture(name: string, run: Fixture)
	if enabled then
		fixtures[name] = run
	end
end

-- Called by Bridge.server.luau OnInvoke, in the bridge script's thread.
function DevBridge.handle(op: string, name: string?, ...: any): any
	if not enabled then
		return nil
	end
	if op == "list" then
		local out = { values = {}, fixtures = {}, running = {} }
		for k in values do
			table.insert(out.values, k)
		end
		for k in fixtures do
			table.insert(out.fixtures, k)
		end
		for k in running do
			table.insert(out.running, k)
		end
		return out
	end
	assert(type(name) == "string", "DevBridge: " .. op .. " needs a name")
	if op == "get" then
		local v = values[name]
		assert(v, "DevBridge: nothing exposed as " .. name)
		return v.get((...))
	elseif op == "set" then
		local v = values[name]
		assert(v and v.set, "DevBridge: " .. name .. " is not settable")
		local arg, value = ...
		v.set(arg, value)
		return v.get(arg)
	elseif op == "fixture" then
		local run = fixtures[name]
		assert(run, "DevBridge: no fixture " .. name)
		if running[name] then
			running[name].stopped = true
		end
		local token = { stopped = false }
		running[name] = token
		local args = table.pack(...)
		task.spawn(function()
			run(function()
				return token.stopped
			end, table.unpack(args, 1, args.n))
			if running[name] == token then
				running[name] = nil
			end
		end)
		return "started " .. name
	elseif op == "stop" then
		local token = running[name]
		if token then
			token.stopped = true
			running[name] = nil
			return "stopped " .. name
		end
		return "not running " .. name
	end
	error("DevBridge: unknown op " .. op)
end

return DevBridge

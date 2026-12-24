--!nocheck
-- A small fake engine that runs a scaffolded project's own files under Lune: its server scripts, its
-- client script and its live tests, unchanged, read from the project folder.
--
-- It models what the starter touches and nothing else: an instance tree, attributes, signals, remotes,
-- a data store shared between sessions, input, and a virtual clock (`task.wait` costs no real time).
-- Where the docs do not say what the engine does it takes the worse case, so code that passes here does not
-- lean on a guess: an InputAction fires while the player types, and the default chat bar is not among the
-- text boxes UserInputService knows.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local EVENTS = {
	"Activated",
	"Pressed",
	"Released",
	"InputBegan",
	"PlayerAdded",
	"PlayerRemoving",
	"OnServerEvent",
	"OnClientEvent",
}

local Engine = {}

-- `side` is "server" or "client"; `store` is the saved data, passed again to start the next session.
function Engine.new(root: string, side: string, store: { [string]: any })
	local engine = { root = root, side = side, now = 0, warnings = {} }

	-- ---- time: a cooperative scheduler on a clock that only `advance` moves
	local sleeping = {}
	local function resume(thread, ...)
		local ok, err = coroutine.resume(thread, ...)
		if not ok then
			error(debug.traceback(thread, tostring(err)), 0)
		end
	end
	local task = {}
	function task.spawn(fn, ...)
		local thread = if type(fn) == "thread" then fn else coroutine.create(fn)
		resume(thread, ...)
		return thread
	end
	function task.wait(seconds)
		table.insert(sleeping, { at = engine.now + (seconds or 0), thread = coroutine.running() })
		return coroutine.yield()
	end
	function engine.advance(seconds: number)
		local target = engine.now + seconds
		while true do
			local first = nil
			for index, entry in sleeping do
				if entry.at <= target and (not first or entry.at < sleeping[first].at) then
					first = index
				end
			end
			if not first then
				break
			end
			local entry = table.remove(sleeping, first)
			engine.now = math.max(engine.now, entry.at)
			resume(entry.thread, 0)
		end
		engine.now = target
	end

	-- ---- instances
	local function signal()
		local handlers = {}
		return {
			Connect = function(_, fn)
				table.insert(handlers, fn)
				return { Disconnect = function() end }
			end,
			fire = function(...)
				for _, fn in table.clone(handlers) do
					task.spawn(fn, ...)
				end
			end,
		}
	end

	local data = setmetatable({}, { __mode = "k" })
	local methods = {}
	local function signalOf(self, name)
		local signals = data[self].signals
		signals[name] = signals[name] or signal()
		return signals[name]
	end
	local function new(className: string, name: string?)
		local self = setmetatable({}, {
			__index = function(self, key)
				local own = data[self]
				if own.props[key] ~= nil then
					return own.props[key]
				elseif methods[key] then
					return methods[key]
				elseif table.find(EVENTS, key) then
					return signalOf(self, key)
				end
				return methods.FindFirstChild(self, key)
			end,
			__newindex = function(self, key, value)
				local own = data[self]
				if key == "Parent" then
					local old = own.props.Parent
					if old then
						table.remove(data[old].children, table.find(data[old].children, self))
					end
					if value then
						table.insert(data[value].children, self)
					end
				end
				own.props[key] = value
				signalOf(self, "property " .. key).fire()
			end,
		})
		data[self] =
			{ props = { ClassName = className, Name = name or className }, children = {}, attributes = {}, signals = {} }
		return self
	end
	function methods.FindFirstChild(self, name)
		for _, child in data[self].children do
			if child.Name == name then
				return child
			end
		end
		return nil
	end
	function methods.FindFirstChildOfClass(self, className)
		for _, child in data[self].children do
			if child.ClassName == className then
				return child
			end
		end
		return nil
	end
	function methods.WaitForChild(self, name)
		return methods.FindFirstChild(self, name) or error(`{self.Name} has no child {name}`)
	end
	function methods.GetAttribute(self, name)
		return data[self].attributes[name]
	end
	function methods.SetAttribute(self, name, value)
		if data[self].attributes[name] ~= value then
			data[self].attributes[name] = value
			signalOf(self, "attribute " .. name).fire()
		end
	end
	function methods.GetAttributeChangedSignal(self, name)
		return signalOf(self, "attribute " .. name)
	end
	function methods.GetPropertyChangedSignal(self, name)
		return signalOf(self, "property " .. name)
	end
	function methods.descendants(self, className, out)
		out = out or {}
		for _, child in data[self].children do
			if child.ClassName == className then
				table.insert(out, child)
			end
			methods.descendants(child, className, out)
		end
		return out
	end
	engine.new = new

	-- ---- datatypes: only what is compared or measured keeps its fields
	local function interned(path)
		return setmetatable({}, {
			__index = function(self, key)
				local item = if path then { Name = key } else interned(key)
				rawset(self, key, item)
				return item
			end,
		})
	end
	local Enum = interned(nil)
	engine.Enum = Enum
	local function udim2(xs, xo, ys, yo)
		return { X = { Scale = xs, Offset = xo }, Y = { Scale = ys, Offset = yo } }
	end
	local colour = function()
		return {}
	end

	-- ---- services
	local game = new("DataModel", "Game")
	engine.game = game
	local function service(name)
		local found = methods.FindFirstChild(game, name)
		if not found then
			found = new(name)
			found.Parent = game
		end
		return found
	end
	function methods.GetService(_, name)
		return service(name)
	end
	function methods.BindToClose() end

	local run = service("RunService")
	run.IsServer = function()
		return side == "server"
	end
	run.IsStudio = function()
		return true
	end

	local players = service("Players")
	players.GetPlayers = function()
		return table.clone(data[players].children)
	end
	function engine.join(userId: number)
		local player = new("Player", "Player" .. userId)
		player.UserId = userId
		player.Kick = function(_, why)
			error("kicked: " .. why)
		end
		new("Folder", "PlayerGui").Parent = player
		new("Folder", "PlayerScripts").Parent = player
		player.Parent = players
		players.LocalPlayer = player
		players.PlayerAdded.fire(player)
		return player
	end
	function engine.leave(player)
		players.PlayerRemoving.fire(player)
		player.Parent = nil
	end

	local http = require("@lune/serde")
	local function copy(value)
		return if value == nil then nil else http.decode("json", http.encode("json", value))
	end
	service("DataStoreService").GetDataStore = function()
		return {
			GetAsync = function(_, key)
				return copy(store[key])
			end,
			UpdateAsync = function(_, key, transform)
				store[key] = copy((transform(copy(store[key]))))
			end,
		}
	end

	local input = service("UserInputService")
	input.PreferredInput = Enum.PreferredInput.KeyboardAndMouse
	local chatBar = new("ChatInputBarConfiguration")
	chatBar.IsFocused = false
	chatBar.Parent = service("TextChatService")
	local focused = nil
	input.GetFocusedTextBox = function()
		return focused
	end
	-- Where the player is typing: "chat", "game" (a TextBox of the game's own UI) or nil.
	function engine.type_into(where: string?)
		chatBar.IsFocused = where == "chat"
		focused = if where == "game" then new("TextBox") else nil
	end
	input.GetStringForKeyCode = function(_, key)
		return key.Name
	end
	-- One press of a key or of a GUI button, sent down every route the engine has for it.
	function engine.press(source)
		local isButton = data[source] ~= nil
		for _, binding in methods.descendants(game, "InputBinding") do
			if (if isButton then binding.UIButton else binding.KeyCode) == source then
				binding.Parent.Pressed.fire()
			end
		end
		if isButton then
			source.Activated.fire()
		else
			input.InputBegan.fire({ KeyCode = source }, focused ~= nil or chatBar.IsFocused)
		end
	end

	-- ---- running files. Every file is read up front: Lune's fs yields, and a yield inside the scheduler
	-- above would park a script for good.
	local environment
	local loaded = {}
	local function run_file(instance)
		local env = table.clone(environment)
		env.script = instance
		return luau.load(data[instance].source, { debugName = data[instance].path, environment = env })
	end
	environment = {
		game = game,
		workspace = service("Workspace"),
		task = task,
		os = {
			clock = function()
				return engine.now
			end,
		},
		warn = function(...)
			table.insert(engine.warnings, table.concat({ ... }, " "))
		end,
		require = function(instance)
			if loaded[instance] == nil then
				loaded[instance] = run_file(instance)()
			end
			return loaded[instance]
		end,
		Instance = { new = new },
		Enum = Enum,
		UDim2 = {
			new = udim2,
			fromOffset = function(x, y)
				return udim2(0, x, 0, y)
			end,
		},
		UDim = { new = colour },
		Vector2 = {
			new = function(x, y)
				return { X = x, Y = y }
			end,
		},
		Color3 = { new = colour, fromRGB = colour },
	}

	local function mount(folder, parent, name)
		local node = new("Folder", name)
		node.Parent = parent
		for _, entry in fs.readDir(folder) do
			local path = `{folder}/{entry}`
			if fs.isDir(path) then
				mount(path, node, entry)
			elseif entry:match("%.luau$") then
				local module = new("ModuleScript", (entry:gsub("%.luau$", "")))
				data[module].path, data[module].source = path, fs.readFile(path)
				module.Parent = node
			end
		end
		return node
	end
	mount(`{root}/src/shared`, service("ReplicatedStorage"), "Shared")
	mount(`{root}/src/server`, service("ServerScriptService"), "Server")
	mount(`{root}/src/client`, service("StarterPlayer"), "Client")

	-- Runs a file of the project as a script; returns the script, whose attributes a live test sets.
	function engine.run(path: string)
		local instance = nil
		for _, module in methods.descendants(game, "ModuleScript") do
			if data[module].path == `{root}/{path}` then
				instance = module -- in the tree, so `script.Parent` works
			end
		end
		if not instance then
			instance = new("Script", path)
			data[instance].path, data[instance].source = path, fs.readFile(`{root}/{path}`)
			instance.Parent = service("ServerScriptService")
		end
		task.spawn(run_file(instance))
		return instance
	end
	return engine
end

return Engine

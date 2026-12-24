--!nocheck
-- Runs a scaffolded project's client script under the fake engine and reports what each input sends to
-- the server, what the button says per device, and how wide the panel gets on small and large screens.
--   lune run starter_client.luau <project>      prints one JSON object
local process = require("@lune/process")
local serde = require("@lune/serde")

local Engine = require("./mock_engine")

local engine = Engine.new(process.args[1], "client", {})
local Enum = engine.Enum
local input = engine.game:GetService("UserInputService")

local sent = {}
local remotes = engine.new("Folder", "Remotes")
for _, name in { "DoAction", "BuyUpgrade" } do
	local remote = engine.new("RemoteEvent", name)
	remote.FireServer = function(_, ...)
		table.insert(sent, table.concat({ name, ... }, " "))
	end
	remote.Parent = remotes
end
remotes.Parent = engine.game:GetService("ReplicatedStorage")

local player = engine.join(1)
engine.run("src/client/Main.client.luau")
engine.advance(1)
local panel = player.PlayerGui.Hud.Panel

local function press(source): { string }
	table.clear(sent)
	engine.press(source)
	return table.clone(sent)
end

local out = {
	key = press(Enum.KeyCode.E),
	gamepad = press(Enum.KeyCode.ButtonX),
	button = press(panel.Action),
	upgrade = press(panel.Upgrade),
	typing = {},
	labels = {},
	widths = {},
}
for _, where in { "chat", "game" } do
	engine.type_into(where)
	out.typing[where] = #press(Enum.KeyCode.E)
end
engine.type_into(nil)
out.after_typing = press(Enum.KeyCode.E)

for _, device in { "KeyboardAndMouse", "Gamepad", "Touch" } do
	input.PreferredInput = Enum.PreferredInput[device]
	out.labels[device] = panel.Action.Text
end

local limit = engine.game.descendants(panel, "UISizeConstraint")[1]
for _, screen in { 320, 375, 1920 } do
	local width = panel.Size.X.Scale * screen + panel.Size.X.Offset
	table.insert(out.widths, { screen = screen, panel = math.min(width, limit.MaxSize.X) })
end

print(serde.encode("json", out))

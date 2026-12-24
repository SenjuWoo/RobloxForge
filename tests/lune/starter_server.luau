--!nocheck
-- Boots a scaffolded project's server under the fake engine and runs its own live test the way a
-- developer does: again and again in one Play session, then in the next one, on a profile they care about.
--   lune run starter_server.luau <project>      prints one JSON object
local process = require("@lune/process")
local serde = require("@lune/serde")

local Engine = require("./mock_engine")

local root = process.args[1]
local store = { Player_1 = { Schema = 1, Coins = 7, Upgrades = { Power = 3 } } }
local results, attributes = {}, {}

for _, runs in { 3, 1 } do
	local engine = Engine.new(root, "server", store)
	engine.run("src/server/Main.server.luau")
	local player = engine.join(1)
	for _ = 1, runs do
		local test = engine.run("tests/Starter.server.luau")
		engine.advance(30)
		table.insert(results, tostring(test:GetAttribute("RbforgeTest")))
		table.insert(attributes, { coins = player:GetAttribute("Coins"), power = player:GetAttribute("Power") })
	end
	engine.leave(player)
	engine.advance(30)
end

print(serde.encode("json", { results = results, attributes = attributes, saved = store.Player_1 }))

---
name: roblox-testing
description: Testing Roblox code - testable modules with dependency injection, the engine's own TestService (RegisterTest, RunTestsAsync), Jest Lua (runCLI, .spec files), legacy TestEZ, running tests in Studio, via Studio MCP, the Studio command line, or CI with Open Cloud Luau Execution, Lune for pure Luau, multi-client playtests, QA checklist. Use when adding tests, setting up a test runner or CI, or verifying a gameplay change works.
enabled: true
---
# Testing Roblox games

## Make code testable first

- Keep game rules in **pure ModuleScripts** (inputs → outputs, no services, no yields): damage formulas,
  inventory operations, shop pricing, state machines, serialization, validation. These are trivially testable.
- Services take their dependencies as parameters (**dependency injection**) so tests can pass fakes
  instead of real DataStores, remotes, or `Players`.

```luau
--!strict
-- ReplicatedStorage/Shared/Inventory.luau — pure logic, no Roblox services.
export type Inventory = { [string]: number }

local Inventory = {}

function Inventory.add(inventory: Inventory, itemId: string, amount: number, maxStack: number): (boolean, string?)
	if amount <= 0 or amount ~= math.floor(amount) then
		return false, "invalid amount"
	end
	local current = inventory[itemId] or 0
	if current + amount > maxStack then
		return false, "stack full"
	end
	inventory[itemId] = current + amount
	return true, nil
end

return Inventory
```

```luau
--!strict
-- A service that receives its data store, so tests can inject an in-memory fake.
type Store = {
	UpdateAsync: (self: Store, key: string, change: (old: any) -> any) -> any,
}

local function newCurrencyService(store: Store)
	local service = {}
	-- The new balance, or nil when the store refused: the caller decides what the player sees.
	function service.award(userId: number, amount: number): number?
		local ok, balance = pcall(function()
			return store:UpdateAsync(`User_{userId}`, function(old)
				return (old or 0) + amount
			end)
		end)
		return if ok then balance else nil
	end
	return service
end

-- In tests: a fake store backed by a table.
local fakeData: { [string]: any } = {}
local fakeStore: Store = {
	UpdateAsync = function(_self, key, change)
		fakeData[key] = change(fakeData[key])
		return fakeData[key]
	end,
}
print(newCurrencyService(fakeStore).award(1, 50))

return newCurrencyService
```

## TestService (built into the engine)

`TestService` registers and runs tests inside a live playtest, against the same scripts, physics and
replication players get. No package to install. (Docs of 2026-12-24; not run live by this project yet.)

```luau
-- ServerScriptService/Tests/Door.server.luau
local TestService = game:GetService("TestService")

if not TestService.Enabled then
	return -- true only in a Studio playtest and on a Team Test server; elsewhere every call below errors
end

local door = TestService:RegisterSuite("Door", { Tags = { "gameplay" }, TimeoutSec = 10 })
door:RegisterTest("opens when triggered", function(test)
	local part = workspace:FindFirstChild("Door")
	test:Require(part ~= nil, true, "Workspace.Door should exist") -- a mismatch stops this test
	part:SetAttribute("Open", true)
	task.wait(0.5)
	test:Check(part.CanCollide, false, "an open door should not block players") -- a mismatch is recorded
end)

local result = TestService:RunTestsAsync({ Suite = "Door" }) -- no filter runs every registered test
print(result.Status == Enum.TestRunStatus.Pass, result.Summary)
```

`result:GetTests()` gives each test's `Status`, `UncaughtError` and `GetFailures()` with line and message.
Use it for what needs a running game; pure rules run faster outside it (Lune, below).

## Jest Lua (community framework)

Port of Jest (`describe`/`it`/`expect`): pick it for matchers, mocks and snapshots, or when the project
already uses it. TestEZ is legacy; Jest Lua 3 includes a migration guide.

```toml
# wally.toml
[dev-dependencies]
Jest = "jsdotlua/jest@3.10.0"
JestGlobals = "jsdotlua/jest-globals@3.10.0"
```

```luau
-- src/shared/Inventory.spec.luau
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local JestGlobals = require(ReplicatedStorage.DevPackages.JestGlobals)
local Inventory = require(ReplicatedStorage.Shared.Inventory)

local describe, it, expect = JestGlobals.describe, JestGlobals.it, JestGlobals.expect

describe("Inventory.add", function()
	it("stacks items up to the limit", function()
		local inventory = {}
		expect(Inventory.add(inventory, "Apple", 3, 5)).toBe(true)
		expect(inventory.Apple).toBe(3)
		local ok, reason = Inventory.add(inventory, "Apple", 3, 5)
		expect(ok).toBe(false)
		expect(reason).toBe("stack full")
	end)

	it("rejects fractional amounts", function()
		expect(Inventory.add({}, "Apple", 0.5, 5)).toBe(false)
	end)
end)
```

- Put a `jest.config.luau` (`return { testMatch = { "**/*.spec" } }`) in each test root.
- Runner script (Studio command bar, a test place Script, or cloud task):
  `require(ReplicatedStorage.DevPackages.Jest).runCLI(root, { ci = true }, { root }):awaitStatus()` →
  inspect `result.results.numFailedTests`.
- Jest Lua 3 needs the fast flag `FFlagEnableLoadModule = true` in Studio's `ClientAppSettings.json`
  when run locally.
- Map `DevPackages` into the DataModel only for test builds (separate Rojo project, e.g. `test.project.json`).

## Where tests run

| Runner | Use |
| --- | --- |
| Studio (command bar / test Script) | Local development. |
| Studio MCP (`execute_luau`, `start_stop_play`, `get_console_output`) | Agents running tests and playtests against the open place — see `roblox-studio-mcp`. |
| Studio command line | `RobloxStudioBeta.exe --task RunScript --localPlaceFile test.rbxl --runScriptFile <absolute path>.luau --outputFile out.log --quitAfterExecution` (macOS binary: `RobloxStudio`; `--placeId` + `--universeId` for a cloud place). Runs with command-bar permissions. It starts another Studio, so it belongs on a CI runner, or on a PC whose owner agreed. |
| `run-in-roblox` | Community CLI that does the same from outside: opens Studio, runs a script, pipes the output. |
| **Open Cloud Luau Execution** | Headless CI: runs a script in a real Roblox server for a published place version. |
| Lune | Pure-Luau modules with no Roblox API dependencies (fast, runs anywhere). |

Open Cloud Luau Execution flow (details and a script: [references/cloud-test-runner.md](#reference-references-cloud-test-runner-md)):
1. Build the test place (`rojo build test.project.json -o test.rbxl`) and upload it as a **Saved** version
   of a dedicated test place.
2. `POST /cloud/v2/universes/{u}/places/{p}/versions/{v}/luau-execution-session-tasks` with `{ "script": ... }`
   (API key scope `universe.place.luau-execution-session:write`; rate limit ≈ 5 tasks/min per key owner).
3. Poll the task `path` until `state` is `COMPLETE`/`FAILED`; read `output.results` and `.../logs`.

## Playtesting in Studio

- The testing-mode menu has **Test** (you + server), **Run** (server only, no character) and **Server &
  Clients**, which tests replication, trading and PvP with up to eight simulated clients.
  `StudioTestService:ExecuteMultiplayerTestAsync` starts the same thing from a plugin.
- Each simulated client is one more Studio session on the owner's PC. RobloxForge leaves multi-client runs to
  the owner (one Studio window per project is its working rule): start one when they ask for it, and
  otherwise report multiplayer with real clients as unverified. Much of it can be proven in one session: see
  "Proving it in one Studio instance" in the router's `testing-debugging.md`.
- **Device Simulator**: switch phone/tablet/console mid-playtest, with touch-control hints; its
  **Network Simulator** applies 3G/4G/Wi-Fi/wired or custom
  inbound/outbound latency, jitter, and packet loss to test lag compensation and loading/retry UX.
  Controller Emulator for gamepad input.
- Streaming: test with `StreamingTargetRadius = 64`.
- DataStores in Studio: enable API access and use a separate test universe or data store names, because Studio
  reads and writes the live stores. From an agent's `execute_luau` they also need the owner's MCP permission
  for data stores (`roblox-studio-mcp`): an "Access forbidden" there is not a bug in the save code.

## QA checklist before shipping a feature

- [ ] Works for a player who joins **after** the feature started (late joiners), and after respawn.
- [ ] Works with 2+ clients, or is reported as unverified; server state is authoritative; UI updates on all clients.
- [ ] Player leaving mid-action (trade, purchase, round) leaves no broken state or leaked tables.
- [ ] Remotes rejected when spammed or sent malformed arguments.
- [ ] Data saves and reloads (rejoin), including teleports between places.
- [ ] Mobile, gamepad, and keyboard all work; UI readable on a phone.
- [ ] No errors/warnings in Output (server and client).

## Related skills

`roblox-tooling` (CI, Rojo), `roblox-studio-mcp` (agent-driven playtests), `roblox-open-cloud`,
`roblox-code-review`.

---

<a id="reference-references-cloud-test-runner-md"></a>

## Appendix: references/cloud-test-runner.md

### Running tests in the cloud with Open Cloud Luau Execution

Runs a Luau script inside a real Roblox server for a specific place version. Good for CI of code that
needs the engine (instances, services, physics). Not available: players/characters, and DataStores
behave like a live server of that universe (use a dedicated test universe).

## One-time setup

1. Create a **test universe** with a test place (never run tests against production data).
2. Creator Dashboard → Open Cloud → API Keys: create a key with
   `universe.place.luau-execution-session:write` for the test universe (plus `universe-places` write
   to upload versions). Store it as a CI secret.

## Test script executed by the task

```luau
--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Jest = require(ReplicatedStorage.DevPackages.Jest) :: any
local root = ReplicatedStorage.Shared

local status, result = Jest.runCLI(root, { ci = true, verbose = true }, { root }):awaitStatus()
if status ~= "Resolved" then
	error(`Jest failed to run: {result}`)
end
local failed = result.results.numFailedTests + result.results.numFailedTestSuites
if failed > 0 then
	error(`{failed} failing tests/suites`) -- makes the task FAILED
end
return result.results.numPassedTests
```

## Driver (bash + curl + jq)

```bash
#!/usr/bin/env bash
set -euo pipefail
: "${ROBLOX_API_KEY:?}" "${UNIVERSE_ID:?}" "${PLACE_ID:?}"
API=https://apis.roblox.com

# 1. Upload the built test place as a new saved version.
VERSION=$(curl -sf -X POST \
  "$API/universes/v1/$UNIVERSE_ID/places/$PLACE_ID/versions?versionType=Saved" \
  -H "x-api-key: $ROBLOX_API_KEY" -H "Content-Type: application/octet-stream" \
  --data-binary @test.rbxl | jq -r .versionNumber)

# 2. Start the task.
TASK=$(jq -n --rawfile script scripts/run-tests.luau '{script: $script, timeout: "300s"}' |
  curl -sf -X POST \
    "$API/cloud/v2/universes/$UNIVERSE_ID/places/$PLACE_ID/versions/$VERSION/luau-execution-session-tasks" \
    -H "x-api-key: $ROBLOX_API_KEY" -H "Content-Type: application/json" --data @- | jq -r .path)

# 3. Poll until done.
while true; do
  RESPONSE=$(curl -sf "$API/cloud/v2/$TASK" -H "x-api-key: $ROBLOX_API_KEY")
  STATE=$(echo "$RESPONSE" | jq -r .state)
  case "$STATE" in
    COMPLETE) echo "$RESPONSE" | jq .output; break ;;
    FAILED|CANCELLED) echo "$RESPONSE" | jq .error; FAILED=1; break ;;
    *) sleep 5 ;;
  esac
done

# 4. Print the script's log output.
curl -sf "$API/cloud/v2/$TASK/logs" -H "x-api-key: $ROBLOX_API_KEY" | jq -r '.luauExecutionSessionTaskLogs[]?.messages[]?'
exit "${FAILED:-0}"
```

- Tasks default to a 5-minute timeout; the rate limit is about 5 task creations per minute per API key owner.
- Check the Open Cloud reference for the current response field names if `jq` paths return null.

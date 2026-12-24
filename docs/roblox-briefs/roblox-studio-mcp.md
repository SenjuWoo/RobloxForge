---
name: roblox-studio-mcp
description: Drive Roblox Studio from an AI agent via the built-in Studio MCP server - connecting Claude Code, Codex, Cursor, OpenCode, Gemini CLI; tools to explore the DataModel, read/edit scripts, run Luau in edit/server/client, playtest, read output, capture screenshots, simulate input, insert assets. Use when an agent should inspect, modify, or playtest an open Studio place, or to set up the connection.
enabled: true
---
# Working in Roblox Studio through MCP

Roblox Studio ships a **built-in MCP server** (stdio). With it, an agent can explore the open place,
edit scripts, run Luau in edit/server/client contexts, playtest, read the Output, capture the viewport,
and simulate player input. It is the fastest way to **verify** Roblox changes instead of guessing.

## Setup

1. Latest Studio → open **Assistant** → **…** → **Manage MCP Servers** → enable **Enable Studio as MCP server**.
2. **Assistant Settings** → **MCP Servers** → **Quick connect**: turn on your client (Claude Code, Claude
   Desktop, Codex CLI, Cursor, Gemini CLI, VS Code, Antigravity). It lists only clients installed on this
   computer; after installing one, restart Studio. Any other client is configured manually with this command:

| OS | Command |
| --- | --- |
| macOS | `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP` |
| Windows | `cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat` |

```bash
# Claude Code
claude mcp add Roblox_Studio -- /Applications/RobloxStudio.app/Contents/MacOS/StudioMCP
# Windows, from PowerShell or cmd (Git Bash rewrites /c to a path: write //c there)
claude mcp add Roblox_Studio -- cmd.exe /c "%LOCALAPPDATA%\Roblox\mcp.bat"
```

```json
{ "mcpServers": { "Roblox_Studio": { "command": "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP" } } }
```

Client-specific config (Codex and Grok `config.toml`, Hermes, Kimi, OpenCode, Cursor/VS Code `mcp.json`):
[references/client-setup.md](#reference-references-client-setup-md). A green indicator in **Manage MCP Servers**
confirms the connection, and `rbforge doctor` says which agents have it registered. Only connect clients you trust: they can read and modify your places.

## Tools

| Group | Tools |
| --- | --- |
| Session | `list_roblox_studios` (every call takes a `studio_id`), `get_studio_state` (play state, available DataModels) |
| Places | `list_place` (only while no place is open), `open_place`, `save_place` (saves a version, never publishes), `close_place` (only a place you opened; can change the `studio_id`) |
| Explore | `search_game_tree` (filter by path/class/keyword, depth), `inspect_instance` (properties, attributes, children), `script_search` (fuzzy by name), `script_grep` (text across scripts, ≤ 50 hits), `script_read` (dot path like `game.ServerScriptService.Main`, line ranges) |
| Edit | `multi_edit` (several edits to one script, creates it if missing; `datamodel_type = Edit`) |
| Run | `execute_luau` (`datamodel_type` = `Edit`, `Server`, or `Client`; returns the result or error) |
| Playtest | `start_stop_play`, `get_console_output`, `screen_capture` (needs `capture_id` and `datamodel_type`: `Edit`, or `Client` in Play; optional camera position/look-at), `video_capture` (motion: stutter, flicker, animation timing), `character_navigation`, `user_keyboard_input`, `user_mouse_input` |
| Assets | `search_asset` (Creator Store / inventory), `insert_asset`, `upload_image`, `store_image`, `generate_mesh`, `generate_material`, `generate_procedural_model`, `generate_avatar`, `generate_animation` + `wait_job_finished` |
| Open Cloud | `open_cloud_invoke` (Open Cloud requests with the scopes the owner granted; no API key) |
| Permissions | `get_permissions`, `request_permission_change` (asks the owner in a Studio dialog) |
| Delegation | `subagent` (`explore` or `playtest` types for multi-step investigations) |
| Knowledge | `http_get` (Roblox docs, API reference, Cloud docs), `list_roblox_skills` + `get_roblox_skill` (Roblox-authored skills: debugging, device simulation, docs search, profiling, scene analysis, unit tests, Open Cloud, permissions, asset import) |
| Studio UI | `list_plugin_actions` + `open_plugin` (open or close a built-in plugin window or toggle by its label) |

## What a change usually takes

- **Orient**: `list_roblox_studios` → pick `studio_id`; `get_studio_state`. Map the project with
  `search_game_tree` (depth-limited: services first), then `script_grep`/`script_search` for the feature.
- **Read**: `script_read` the scripts you'll touch and what requires them. Check for a Rojo/Script Sync
  setup (see below) before editing in Studio.
- **Edit** with `multi_edit` (keep existing style). Create instances/attributes/tags with `execute_luau` in
  `Edit` context; changes made this way are **real edits to the place**.
- **Check without playing**: for pure modules, `require` the module through `execute_luau` in `Edit` and call it.
- **Playtest**: `start_stop_play` (start) → wait → `get_console_output` for errors → drive the scenario
  with `character_navigation` / input tools → `execute_luau` in `Server`/`Client` to assert state →
  `screen_capture` for visual checks → `start_stop_play` (stop). A playtest left running blocks saving.
- **Report** what changed, what was verified and what wasn't.

```luau
-- Example execute_luau (Server context during play): assert game state instead of eyeballing.
local Players = game:GetService("Players")
local results = {}
for _, player in Players:GetPlayers() do
	local leaderstats = player:FindFirstChild("leaderstats")
	local coins = leaderstats and leaderstats:FindFirstChild("Coins")
	table.insert(results, `{player.Name}: {if coins and coins:IsA("IntValue") then coins.Value else "missing"}`)
end
return table.concat(results, "\n")
```

## Rules of thumb

- `execute_luau` in `Edit` mutates the place: prefer read-only queries while exploring, and batch
  intentional changes into one clear script. Use `ChangeHistoryService` recording (`TryBeginRecording`/
  `FinishRecording`) so the user can undo your edit as one step.
- In a RobloxForge project save with `rbforge save`: it refuses while test state is still in the place.
- Changes made during play (Server/Client contexts) are discarded when play stops — edit in `Edit`.
  Newer Studio builds accept `Edit` during play too; the running playtest only sees it after a restart.
- **Rojo projects**: the file system is the source of truth — edit files on disk, let Rojo sync, and use
  MCP to playtest/inspect. Editing synced scripts via `multi_edit` gets overwritten. **Script Sync**
  projects sync both ways, so either side works, but don't edit the same script in both at once.
- Keep `search_game_tree` queries narrow (path + depth); large places produce huge outputs.
- Multiple Studio windows: the `studio_id` decides which place you change; tell the user which one it was.
- **Data stores from `execute_luau`** need two switches: the scope under MCP Permissions → **Save & load data**
  (`universe-datastores.objects:read` to read, `:update` to write, `memory-store.*` for memory stores) and
  **Game Settings → Security → Enable Studio Access to API Services**. Studio uses the live data stores, so a
  write changes real player data: test in a separate game.
- **HTTP from `execute_luau`** needs **Connect to the internet** and the domain on the HTTP allow list.
- Permissions are granted per game, and a place that was never published has none. "Scope ... has not been
  granted", `502 ... Access forbidden` or a domain "not in the Assistant HTTP allowlist" is a missing
  permission, not a bug in the code. A few scopes cannot be granted at all (`universe-datastores.control:*`,
  `universe-datastores.objects:create`): those need the Creator Dashboard or an API key.
- Inserted assets from the Creator Store can contain scripts: inspect them (`search_game_tree` +
  `script_read`) before keeping them; remove unexpected scripts (backdoors are common in free models).
- Typing: `user_keyboard_input` with `{action: "textInput", text_inputs: "some text"}` in `actions`;
  `key_code` is only for `keyDown`, `keyUp` and `keyPress`.
- Clicking a control: give `user_mouse_input` its `instance_path`, or `x`, `y` =
  `AbsolutePosition + AbsoluteSize / 2` without adding the GUI inset (reported by one project, 2026-12).
- Judge terrain by raycasts or a `Client` capture in Play: an `Edit` capture can draw it at a coarse level of
  detail, with holes, steps and floating rocks that do not exist (reported by one project, 2026-12).
- Back a claim of success with evidence: console output, assertion results, or screenshots.

## Roblox-authored skills and conversions

Studio exposes Roblox-authored skills through `list_roblox_skills` and `get_roblox_skill` (e.g. `rbx-debug`,
`rbx-perf-profiling`, `rbx-scene-analysis`, `rbx-unit-test`, `rbx-docs-search`, `rbx-device-simulator-lua`,
`rbx-permissions`, `rbx-open-cloud-usage`). Roblox also publishes an official **streaming conversion** skill
(`/rbx-convert-to-streaming`, downloadable from the "Techniques and conversion" streaming docs) that runs
through this MCP server; back up the place first.

## Related skills

`roblox-testing` (test runners), `roblox-performance` (profiling), `roblox-tooling` (Rojo/Script Sync),
`roblox-architecture` (where things belong), `roblox-code-review`.

---

<a id="reference-references-client-setup-md"></a>

## Appendix: references/client-setup.md

### Connecting MCP clients to Roblox Studio

Server command:
- macOS: `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP`
- Windows: `cmd.exe` with args `/c %LOCALAPPDATA%\Roblox\mcp.bat`

Enable it first in Studio: **Assistant → … → Manage MCP Servers → Enable Studio as MCP server**.

## Quick connect (start here)

**Assistant Settings → MCP Servers → Quick connect** writes the registration for Antigravity, Claude Code,
Claude Desktop, Codex CLI, Cursor, Gemini CLI and Visual Studio Code. The list shows the supported clients
installed on this computer: when one is missing, install it and restart Studio. Restart the client afterwards.

**On demand is better than always on.** A registered server puts all its tools into every chat, also the ones that
have nothing to do with Roblox. If the client has a tool gateway (one server that lists, starts and calls other
servers when asked), give this server to the gateway and do not register it a second time.

The sections below are for other clients, and for writing the entry by hand. Client config formats change
over time; if one doesn't load, check that client's MCP docs.

`rbforge doctor` shows per agent whether this server is registered. `rbforge agent connect` is a different
thing: it adds RobloxForge's own optional server, not this one.

**Windows shells:** PowerShell and cmd pass `/c` as it is. Git Bash rewrites it to a folder path, which
registers a command that cannot start: write `cmd.exe //c` there.

## Claude Code

```bash
claude mcp add --scope user Roblox_Studio -- /Applications/RobloxStudio.app/Contents/MacOS/StudioMCP
# Windows (PowerShell/cmd):
claude mcp add --scope user Roblox_Studio -- cmd.exe /c "%LOCALAPPDATA%\Roblox\mcp.bat"
```

Without `--scope user` the entry exists only for the folder you ran it in.

Or project-scoped `.mcp.json` at the repo root:

```json
{
  "mcpServers": {
    "Roblox_Studio": {
      "command": "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP"
    }
  }
}
```

## Claude Desktop / Cursor / VS Code (mcp.json-style)

```json
{
  "mcpServers": {
    "Roblox_Studio": {
      "command": "cmd.exe",
      "args": ["/c", "%LOCALAPPDATA%\\Roblox\\mcp.bat"]
    }
  }
}
```

(VS Code's `.vscode/mcp.json` uses a top-level `"servers"` key instead of `"mcpServers"`.)

## Codex CLI (`~/.codex/config.toml`) and Grok CLI (`~/.grok/config.toml`)

```toml
[mcp_servers.Roblox_Studio]
command = "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP"
# Windows (single quotes: a TOML literal string keeps the backslashes):
# command = "cmd.exe"
# args = ["/c", '%LOCALAPPDATA%\Roblox\mcp.bat']
```

## Hermes

```bash
hermes mcp add Roblox_Studio --command /Applications/RobloxStudio.app/Contents/MacOS/StudioMCP
# Windows (PowerShell/cmd):
hermes mcp add Roblox_Studio --command cmd.exe --args /c "%LOCALAPPDATA%\Roblox\mcp.bat"
```

It asks whether to enable all tools; answer yes, or it saves nothing.

## Kimi Code (`~/.kimi-code/mcp.json`)

The same `mcpServers` object as the mcp.json-style clients above.

## OpenCode (`opencode.json`)

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "roblox_studio": {
      "type": "local",
      "command": ["/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP"],
      "enabled": true
    }
  }
}
```

## Gemini CLI (`~/.gemini/settings.json`)

```json
{
  "mcpServers": {
    "Roblox_Studio": { "command": "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP" }
  }
}
```

## Troubleshooting

- Restart both Studio and the client after changing config.
- Verify the binary path exists (Studio updates can move it; re-copy from **Manage MCP Servers**).
- JSON syntax errors (missing commas) silently prevent loading.
- Remote/cloud agents (running on another machine or in a container) can't reach a local Studio over
  stdio; run the agent on the machine where Studio runs.
- Older setups used the standalone open-source `Roblox/studio-rust-mcp-server` + plugin; the built-in
  server supersedes it.

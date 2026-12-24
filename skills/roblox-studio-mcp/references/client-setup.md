# Connecting MCP clients to Roblox Studio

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

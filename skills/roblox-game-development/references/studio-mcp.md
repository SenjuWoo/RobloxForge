# Studio MCP reference (official built-in server)

Checked against the tool schemas Studio 0.751 serves on Windows 11, 2026-12-22:
**50 tools**. Older builds call `get_roblox_skill` `skill` and `list_roblox_skills` `list_skills`, and
lack `video_capture`, `list_plugin_actions`, `open_plugin`, and (added after
2026-11-24) `list_place`, `list_plugin_guis`, `capture_plugin_gui`, and (new in
0.751) `open_place`, `close_place`, `get_best_practices`, `get_permissions`,
`request_permission_change`, `generate_animation_from_video`. The launcher
answers the handshake and lists every tool with Studio closed: a tool list is not a
connected Studio, `list_roblox_studios` is. The surface moves with
Studio updates - always confirm via `tools/list`, `list_roblox_studios` and
`rb_capabilities`, never from memory. A tool named here that is absent is
absent; say so instead of pretending.

`rbforge doctor --no-probe` compares the calls RobloxForge makes with the schemas
the installed Studio serves (`studio_tools`: `ok`, `drift` or `unknown`). It reads
the launcher's `tools-cache.json`, so it is safe beside another agent's session.
"Missing required argument" from a tool that used to work means Studio updated:
read that tool's schema again instead of retrying.

## Tool map

| Group | Tools |
|---|---|
| Scripts | `script_read`, `multi_edit` (creates scripts too), `script_search`, `script_grep` |
| Data model | `search_game_tree`, `inspect_instance` |
| Luau execution | `execute_luau` (datamodel_type: Edit / Client / Server) |
| Playtest | `get_studio_state`, `start_stop_play`, `get_console_output`, `screen_capture`, `video_capture` |
| Input | `character_navigation`, `user_keyboard_input`, `user_mouse_input` |
| Generative | `generate_procedural_model`, `generate_mesh`, `generate_texture`, `generate_material`, `generate_scene`, `generate_avatar`, `generate_animation`, `generate_animation_from_video`, `auto_setup_avatar`, `segment_mesh` |
| Assets | `search_asset`, `insert_asset`, `store_image`, `upload_image` |
| Open Cloud | `open_cloud_invoke` (authenticated Open Cloud requests, multipart file upload) |
| Saving | `save_place` |
| Async | `wait_job_finished` |
| Permissions | `get_permissions`, `request_permission_change` (asks the owner in Studio) |
| Docs/skills | `get_best_practices`, `http_get`, `get_roblox_skill`, `list_roblox_skills`, `create_skill`, `edit_skill` |
| Studio UI | `list_plugin_actions`, `open_plugin`, `list_plugin_guis`, `capture_plugin_gui` |
| Delegation | `subagent` (`explore`, `playtest`; the argument also accepts `screen_capture`, `unit_test`) |
| Feedback | `submit_feedback` |
| Sessions | `list_roblox_studios`, `list_place`, `open_place`, `close_place` |

## `video_capture`: motion, not stills

`video_capture(is_start=true, datamodel_type="Client")` during Play, do the
actions, then `is_start=false`. The stop call returns JSON: `recording_id`,
`status` (`completed` or `partial`), artifact paths (video, manifest,
frame_times) and capture warnings. `partial` means capture ended early (a
duration limit), not that gameplay ended. Media is not inlined: open the file
only when needed. Use it for what still frames miss - animation smoothness,
stutter, flicker, a ragdoll's fall - and `screen_capture` for everything else; a
recording costs far more to inspect than three framed stills.

## `list_plugin_actions` / `open_plugin`: Studio windows and toggles

`list_plugin_actions` lists toggle actions (plugin windows, settings, tools)
with `dataModel`, `pluginType`, `pluginId`, `itemId`, the Studio label and
on/off state. Pick a row by its label, pass its four ids to `open_plugin`
(`open: false` closes). Built-in plugins only; a cloud or local plugin opens by
setting its `PluginGuiService` widget's `Enabled` through `execute_luau`. These
change the owner's Studio layout: open what the task needs, close it after.

`list_plugin_guis(studio_id)` lists the plugin windows visible now with a `plugin_gui_id`;
`capture_plugin_gui(plugin_gui_id, studio_id)` returns an image of one, which `screen_capture` does not
show. `list_place(source, studio_id)` lists what the start page can open (`recent`, `local`, `mine`,
`group`, `shared`, `groups`, `templates`, `universe_places`) and works only while no place is open.
`open_place` opens one of its results; `close_place` returns to the start page and can change the
`studio_id`. Unsaved changes bring up a dialog for the person at the PC. Close only a place you opened,
or one the owner told you to close.

## `get_best_practices`: what to build on

`get_best_practices(area?, query?, studio_id)` returns the engine features Roblox recommends now, the
APIs they use and what they replace. Ask it once per system before choosing an API (`query` with the
API you were about to use), then read the matching guide or `rbx-*` skill for the how. Where it
disagrees with a guide in this skill, it is newer: follow it.

## Permissions

`get_permissions` lists what the owner allows (Open Cloud scopes, script capabilities, HTTP domains,
upload folders). `request_permission_change` asks them in one Studio dialog: request the narrowest
change with a one-sentence `reason`, and never repeat a request they declined.

## Which place is this?

`list_roblox_studios` tells a cloud place from a local file. Check it before
editing: agents have worked in a stale local `.rbxl` while the owner's real
place was the cloud one.

| Opened as | Entry fields |
|---|---|
| cloud place (incl. Team Create) | `id`, `mode`, `name` ("Name (placeId: N)"), `persistedToCloud: true`, `placeId`, `universeId` |
| local `.rbxl` / `.rbxlx` | `id`, `mode`, `name`, `file`, `persistedToCloud: false`, `state` (no `placeId`) |

`rbforge doctor` prints this as `Name - cloud place N` or
`name.rbxl - local file, not a cloud place`. The first entry after Studio
registers can arrive without `name` for a moment; ask again.

`get_studio_state` answers in text, for example
`- Current Studio Mode: Play` / `- Available DataModels: Client, Server`.
`Server` is only listed during a playtest.

## `save_place`: Ctrl+S, never publish

Saves the open place the way File > Save does. A cloud place gets a new place
version in version history; a local file is written back to disk. It never
publishes, so players see nothing until the owner publishes.

| status | Meaning / what to do |
|---|---|
| `Saved` | done; `version` (cloud) or `filePath` (local) |
| `NotNeeded` | no unsaved changes; nothing written |
| `NeedsUserAction` | Studio needs a dialog (never saved, Save As, script changes from a playtest); relay the message, the owner saves once by hand |
| `Busy` | a playtest, save or publish is running; retry after it ends (stop the playtest first) |
| `Failed` | `message` says why |

A reply is not a save: only the first two leave the place written. `rbforge save` exits 5 on the others.

Call it when the owner asks to save, or at the end of a change they asked to
have saved. Not after every edit: each cloud save adds a version. `notes` labels
the version only when asked; `notesSaved: false` does not mean the save failed,
so do not save again to retry the notes.

## `open_cloud_invoke`: Open Cloud with the Assistant's permissions

Sends an authenticated request to `https://apis.roblox.com` + `endpoint` (a
path starting with `/`, never a full URL). Auth is automatic, limited to the
scopes the creator granted in Assistant Settings -> MCP Permissions; never pass
an API key or auth header. Pass `scopes` so a missing grant fails with a precise
error. A 403 or a denied scope is the creator's decision: ask them to grant it,
do not work around it. A 401: retry once.

`files` turns the request into multipart/form-data: an **array** of
`{name, path, contentType?}` with absolute paths, at most 5 files of 20 MB.
With `files`, `body` is a JSON object whose keys become form fields. Files must
sit in a directory the creator approved in MCP Permissions; if one is
rejected, ask for the directory to be approved, never copy the file somewhere
else to get around the gate. The asset upload route is in `assets.md`.

## `submit_feedback`

Sends feedback about Studio and its MCP tools to the team that builds them: one
specific issue per call (tool, what you tried, what happened, what would have
worked). Never about the user's game or the user; no source code, personal data
or credentials. Do not call it if the user has opted out, and after a send tell
them in one sentence what it was about and that they can ask you to stop.

## `generate_animation`

Makes an R15 animation from `textPrompt` (pass the user's words unchanged) or
upscales an R6 clip from `inputAssetId`. `instance_path` picks the rig;
without it the selected rig is used, or a default rig is inserted.

## Argument quirks (these cost real retries)

- **Every call needs `studio_id`** from `list_roblox_studios`. Two open places =
  two ids; pick deliberately. `list_roblox_studios` is the only exception.
- **`datamodel_type` is required, not defaulted**, on every tool that reads, edits, runs,
  captures or sends input: `execute_luau`, `search_game_tree`, `inspect_instance`, `script_read`,
  `script_search`, `script_grep`, `multi_edit`, `insert_asset`, `screen_capture`, `video_capture`,
  `character_navigation`, `generate_animation`, `generate_animation_from_video`,
  `user_keyboard_input`, `user_mouse_input`.
- **`Edit` can be used during a playtest since Studio 0.751** by `execute_luau`, `multi_edit`,
  `insert_asset` and the read tools. It is the place itself: the change is kept after Stop, and the
  running playtest does not see it until the next Play. So `Edit` being available no longer means Play
  has stopped; `Server` or `Client` being available means it is running. Older builds reject `Edit`
  during Play: `start_stop_play(is_start: false)` first.
- **Compound assignment (`+=`) is ordinary Luau and runs.** An earlier note here said the tool
  rejected it; the shipped probes use it and have been run live.
- **`execute_luau` returns only the script's return value.** A script with no `return` comes back as
  the text `nil`, and `print()` output goes to Studio's console, not to the caller (live 2026-11-26).
  End a diagnostic with `return <value>`; `rbforge exec` notes a missing return on stderr.
- **`execute_luau` stops its code after 300 s unless `timeout` says otherwise, and 900 s is the most it
  takes** (tool schema). A client that gives up earlier leaves the code running in Studio: look at the place
  before you send the same build again. `rbforge exec` sends the limit itself (`--timeout`, default 300) and
  waits a little longer than Studio does. Longer work: several files, or a Script in Play that many short
  calls ask about, which is what `rbforge servertest` and `rbforge exec --shared` do above 240 s.
- **During a playtest, `Edit` answers with the editor's own state.** Its frame time, player list and
  interface are not the running game's. Read those in `Client` or `Server`; `rbforge probe NAME --run` picks
  the running game during Play and names the datamodel it used on stderr.
- **`PivotTo` takes a CFrame**, not a Vector3:
  `part:PivotTo(CFrame.new(Vector3.new(x, y, z)))`.
- **`multi_edit` with a nonexistent path CREATES the script**; pass `className`
  (`Script` / `LocalScript` / `ModuleScript`) and start with an empty
  `old_string` to set initial content. Edits apply in sequence and the call is
  atomic - if one `old_string` fails to match, nothing is applied.
- **`multi_edit` is Edit-only.** It never changes a running server's scripts:
  restart Play to run the edit.
- **`execute_luau` freezes Studio's main thread until it yields.** For bulk
  instance creation or terrain work, build a chunk in a container outside the
  DataModel, parent it, then `task.wait()` once per chunk (~1000 instances).
  Parenting a huge subtree is itself one unyielding operation and can drop the
  MCP connection. Any `while not ready do` loop must `task.wait()` inside it.
- **`screen_capture` requires `capture_id`** (`"ScreenCapture_1"`, increment per
  capture) **and, since Studio 0.751, `datamodel_type`**: `Edit` for the editor
  viewport, `Client` for what the player sees in a running playtest. Only the view
  Studio is showing can be captured, so in Play it is `Client`. Pass `camera_position` + `look_at_position` (arrays of 3 numbers) or
  you get whatever the user's viewport happens to show - useless as evidence.
- **`generate_*` accepts `async: true`** (not the two animation tools) and returns a `jobId`; poll with
  `wait_job_finished(jobId, timeout)`. Do not busy-loop other tools while a job
  runs, and do not call `wait_job_finished` for a job whose result you do not need.

## Framing a screenshot as evidence

Compute the slice's bounds first, then frame the camera on the subject instead
of the default viewport:

```lua
-- execute_luau, datamodel_type = "Edit"
local part = workspace:FindFirstChild("CourseStart", true)
local cf = part:GetPivot()
local size = part:GetExtentsSize()
local focus = cf.Position
local dist = math.max(size.X, size.Y, size.Z) * 2.2
return {
    pos = {focus.X + dist, focus.Y + dist * 0.6, focus.Z + dist},
    look = {focus.X, focus.Y, focus.Z},
}
```

Then `screen_capture(capture_id = "ScreenCapture_1", datamodel_type = "Edit",
camera_position = pos, look_at_position = look)`. A screenshot you did not look at is not evidence.

## Session behaviour that costs time (second production project, live 2026-11)

- **Bring Studio to the front before `screen_capture`.** With another window over Studio's 3D view the
  capture times out, and a timed-out capture can drop the Studio connection for about half a minute;
  `list_roblox_studios` brings it back. A background Studio also renders at reduced rate and quality.
  A **minimized** Studio does not time out: it returns a near-blank frame with no error (live 2026-12-02,
  Studio 0.749: mean brightness 26/255, 21 KB against 340 KB for a real frame at 1691x1074).
  `rbforge capture --views views.json --out captures/` does the whole routine: fronts Studio's window,
  forces render quality, places the camera, waits `--settle` (2.5 s), captures each named view to
  `<name>.jpg`, flags blank frames, stops the batch at a timeout, and restores quality and the editor
  camera whatever happened.
- **Let the view settle before capturing.** Move the camera (`execute_luau` or a Studio-only camera
  attribute your client reads), wait about 2.5 s, then capture. Captured straight after a move, distant
  terrain shows LOD seams that look like geometry faults but are not.
- **Several StudioMCP clients share Studio now.** Re-checked live 2026-12-02 (Studio 0.749): a direct
  `execute_luau` worked right after `rbforge exec`, and during an 8 s `rbforge` call, with two StudioMCP
  processes connected. An older build displaced the agent's connection; if a direct call ever answers
  that Studio is not connected, `list_roblox_studios` once and retry. A detached `servertest` still holds
  `rbforge`'s own lock: do not Play/Stop or edit the place while it runs.
- **Input Actions need a held key.** An instant `keyPress` may not register with an `InputAction`; send
  `keyDown`, wait 150-200 ms, `keyUp` in one call. Keys still queued in a macro keep firing after the
  character dies and respawns. `character_navigation` walks the character to a point; `W` moves relative
  to the camera, not the character.
- **The person at the PC is an input source too.** Play locks their mouse; their clicks and key presses
  reach the game during an automated run. Before calling a stray stamina drain or attack a bug, read
  `UserInputService` input events in the log, and keep automated Play sessions short.
- **GPU-heavy jobs on the same machine starve Studio.** A Blender render or an image model running
  alongside made MCP calls time out. Run one heavy job at a time and render previews only when needed.
- **Read the console filtered.** `get_console_output` can return thousands of asset-load lines; in Play,
  `LogService:GetLogHistory()` filtered by message type or text (probe `console`) is the usable view.
- **`execute_luau` in Edit runs with plugin rights.** `StudioTestService` methods are callable from it:
  `ExecuteMultiplayerTestAsync(2, ...)` returned `ok=true` and opened a server window plus one window per
  client. That is the owner's screen: do not start a multi-client test, a Team Test or a second Studio
  without asking. Puppets and QA slots (`testing-debugging.md`) prove multi-party behaviour in one window.
- **A scripted camera ignores `screen_capture`'s camera arguments in Play.** A game that sets the camera
  every frame overwrites them. With the stock camera they are honoured in Play too (live 2026-12-02). In
  Play, stage the character where the game's own camera sees the subject, pin it (probe `camera-pin`), or
  give the camera controller a Studio-only override attribute it honours; camera arguments work in Edit,
  and `rbforge capture` warns in Play and names a Scriptable camera.
- **One Studio, one operator.** When another agent or the owner is working in the place, a live call from
  you takes their MCP connection, and Play/Stop changes their session. Verify offline instead, or wait;
  never kill a Studio process you did not start. Select the instance by place id from
  `list_roblox_studios`, not by a remembered session id: session ids change between launches.

## Subagents

| Type | Use it for |
|---|---|
| `explore` | map an unfamiliar place, find scripts, query live state - without flooding your context with `search_game_tree` JSON |
| `playtest` | run a gameplay scenario start to finish; it drives `start_stop_play` itself |
| `screen_capture` | visual verification loops |
| `unit_test` | run Luau unit tests (pairs with `get_roblox_skill` `rbx-unit-test`) |

Subagents are one-shot: they return a final text summary, cannot be asked
follow-ups, and cannot nest. Give the whole task and the exact evidence you want
back in one prompt. Do NOT delegate a single `script_read` - direct is cheaper.

## Enable / connect facts

- Toggle lives in Studio: Assistant -> "..." -> Manage MCP Servers ->
  "Enable Studio as MCP server". Editor-side setting; no tool flips it.
- Launcher: `%LOCALAPPDATA%\Roblox\mcp.bat` (Windows) /
  `/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP` (macOS).
- Green indicator under Manage MCP Servers confirms clients connected.
- Security warning from Roblox applies: connected clients can read AND modify
  your open place. Only connect trusted agents.

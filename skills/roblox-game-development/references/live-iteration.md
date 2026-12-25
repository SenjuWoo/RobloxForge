# Live iteration: source on disk, slice checked in Studio

How to move code and world changes into Studio through the official MCP without wasting round
trips. Verified on Studio 0.735-0.74x, Windows 11 (live 2026-11).

## Two kinds of content, two loops

**Code** lives in `src/` on disk and is pushed into Studio. **Static world and UI** are authored in
the place (in Edit) and saved with it. A server script builds only what is dynamic. See "Authored or
generated" in `architecture.md`; mixing the two up costs more than anything else here.

### Code loop

1. Edit files on disk.
2. `rbforge check .` (seconds).
3. `rbforge push <files> --project default.project.json` - sets each script's `Source`, reads it
   back, and refuses to overwrite a script someone edited in Studio (`conflict`). `ALL` pushes every
   mapped file. No Rojo server and no HTTP setting changes are needed.
4. Play only for runtime proof: `start_stop_play`, then `rbforge servertest`, console, capture.

`rojo serve` with the Studio plugin is the alternative when a human keeps Studio open all day; do not
run both against the same place.

What `rbforge push` says per file:

- `synced` - the bytes match what Studio stored.
- `conflict` - someone edited that script in Studio after the last push; nothing was written. Read the
  Studio source (`script_read`), carry the change into the file, push again. `--force` discards the Studio
  edit; its copy is cloned into `ServerStorage.rbforge_backups` first.
- `backed_up` - push replaced a source it had not written (a first push, or `--force`) and kept the old one.
- `hierarchy` - the project declares a class the place does not have. Fix the project or the place;
  `--force` does not apply.
- `rolled_back` / `rollback_failed` - the write failed and the previous source was, or was not, restored.
  After `rollback_failed` stop: the original may sit in `ServerStorage.rbforge_backups`.
- `error` / `not_attempted` - the push died on that file; the files before it landed and are listed, the ones
  after it were not tried. `ledger_error` means the push worked but its history row was not saved.

A batch can be partly applied: look at the files that failed before you push anything else.

### World loop (authored content)

1. Change the place in **Edit**: `execute_luau` with `datamodel_type = "Edit"` for scripted builds,
   the generators, or hand edits by the owner.
2. Frame a capture on what changed and look at it.
3. `save_place` when the owner asked for the change to be kept. Nothing done in Play survives Stop.

A builder you run once in Edit is a tool: keep it in `tools/`, not in server start-up.

### World loop (generated at runtime)

Only for worlds that really are procedural. Then the builder modules are code (loop one), and:

- never hand-edit parts a builder regenerates - Play throws them away;
- rebuild one slice in Edit from **fresh module clones** to preview (below);
- gate tests and spawning on a readiness attribute the builder sets last.

## `require` caches in Edit: rebuild from clones

In Edit, `require(moduleScript)` returns the first result for that instance for the rest of the
session. Changing `.Source` does **not** invalidate it - a rebuild silently runs the old code
(symptom: the error you just fixed comes back verbatim, or a generator places things from yesterday's data
table). Clone the module tree into a scratch folder
and require the clones; sibling `require(script.Parent.X)` calls resolve inside the folder.

```lua
local SS = game:GetService("ServerStorage")
local sys = game:GetService("ServerScriptService").Server.Services
local old = SS:FindFirstChild("DevRebuild")
if old then
	old:Destroy()
end
local f = Instance.new("Folder")
f.Name = "DevRebuild"
f.Parent = SS
for _, n in { "MapKit", "MapBuilder" } do
	sys[n]:Clone().Parent = f
end
local Builder = require(f.MapBuilder) -- fresh code every time
```

Delete the scratch folder before saving.

## Runtime state in Play is a different module instance

In Play, a command-bar or `execute_luau` `require` of a service returns a **separate copy** from the
one the game loaded - its tables are empty. To test against live server state use
`rbforge servertest` (it runs your file as a real Script and reads an attribute back), or assert on
replicated facts: attributes, instance counts, HUD text.

To exercise a real remote path, fire it from the **Client** datamodel and read the outcome from the
Server datamodel:

```lua
-- execute_luau, datamodel_type = "Client"
game.ReplicatedStorage.Remotes.DoAction:FireServer()
```

## Captures: what they can and cannot show

- Edit captures render ordinary SurfaceGuis, signs and lettering.
- **Terrain in an Edit capture can be a coarse level of detail.** Holes, steps, floating rocks and trees with
  bare roots seen there may not exist (field 2026-12, Edit and `Client` captures of the same views side by side;
  another project's rays found no root of 52 cliff trees outside the rock, while fresh captures of six showed four
  bare). The shape changes while the camera stands still: the same view 5 s later had other rock faces. Confirm
  with raycasts, or in Play: hold the camera at the spot with the `camera-pin` probe, wait some seconds, then capture
  (in Play `--settle` waits before the camera moves, so it does not help here). Only then repair terrain or move
  props. A camera that stands inside rock sees out through its back faces, which looks like a hole too.
- **Studio draws nothing while the display sleeps**: captures come back black, with no error (field 2026-12,
  Windows 11). Before an unattended run wake the screen (move the mouse), then keep it awake: a thread that called
  `SetThreadExecutionState(0x80000002)` (`ES_CONTINUOUS | ES_DISPLAY_REQUIRED`) holds an awake display on until it
  calls it again with `0x80000000` or ends, so it must live as long as the run; a one-line command does not. On a blank frame `rbforge capture` and `rbforge evidence` ask Windows and say
  when the display was the cause.
- **An `ImageLabel` at `ImageTransparency = 1` never reports `IsLoaded`.** Start a fade-in at 0.99,
  or accept `ContentProvider:GetAssetFetchStatus(id) == Enum.AssetFetchStatus.Success`.
- **A Play capture (`datamodel_type = "Client"`) with no camera arguments shows the client viewport**,
  ScreenGuis included - this is how to review a HUD.
- Pass `camera_position` + `look_at_position` for world evidence, and keep the camera out of
  geometry: a camera inside a shelf shows a wall of texture that looks like a rendering bug.
- Lighting at capture time is whatever the clock says. Set `ClockTime` for review captures and
  restore it.
- Streaming shows what is near the **character**, not near a pinned camera: use the `goto` probe
  first.

## The editor camera after `execute_luau`

The MCP restores `Camera.CameraType` after each command, which can leave the owner's editor camera
stuck. A plain assignment is overwritten; a delayed one survives:

```lua
local cam = workspace.CurrentCamera
task.delay(1, function()
	cam.CameraType = Enum.CameraType.Custom
end)
```

## Saving

- `save_place` saves like File > Save: a new version for a cloud place, the file for a local one. It
  never publishes. Statuses and what to do with each are in `studio-mcp.md`.
- Save when the owner asked for it or at the end of a change they wanted kept - not after every edit.
- Remove probes (`DevRebuild`, temp Scripts, test parts) before any save.
- A change made in Edit that is not saved is gone at the next reopen. Say so in the report.

## Debug switches

A `Debug*` attribute a test can set is useful; in a shipped build it is a switch any client can flip.
Gate every one: `RunService:IsStudio() and player:GetAttribute("DebugX")`.

## Ready-made snippets

`templates/studio/` in the RobloxForge checkout: `dev-rebuild.luau` (clone-and-rebuild one slice),
`connectivity.luau` (floating-part proof), `route-matrix.luau` (walkability proof).

## Keeping a session short

- Batch independent captures into one message; they are read-only.
- After a fix, re-run the check that failed, then the full gate once.
- Rebuild or re-test the area that changed before the whole world.

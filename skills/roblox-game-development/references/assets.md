# Assets & Creator Store safety

## Pick the source by what the player sees

Plain parts are the fastest way to prove a loop. For the finished game, use what the look needs:
generated or Blender meshes (contracts below), procedural kits, or a sanitized Creator Store model. The
engine limit is per mesh, not per scene: `rbforge assets check` measures an export against it.

Before importing a mesh, run `eyeproof model FILE.glb` (optional tool; `eyeproof --help` lists `model` where
it is there): it measures twelve sides for holes, smeared texture and clipping, which `assets check` does not see.

## Before using any inserted asset

1. `inspect_instance` / `search_game_tree` the hierarchy - unexpected
   folders, huge Part counts?
2. `script_grep` for Script/LocalScript/ModuleScript inside it - count them,
   read them. Free models ship backdoors (RemoteEvents wired to nothing
   good, HttpService posts, loadstring).
3. Remove every script you did not intend. A decorative model does not need
   executable code.
4. Check for remotes, `HttpService`, `loadstring`, obfuscated strings.
5. Re-verify after insertion - assets can be repacked by their owners.

## If the host model cannot see

You cannot say "looks good" without inspecting pixels, but most of what goes wrong with an insert is
measurable: size against the avatar (`scale-check`), floating or intersecting pieces (`world-audit`),
clearance (`box-scan`), collision (`wall-sweep`, `group-check`), a sound with no id (`scene-audit`).
Report those numbers and leave taste as unjudged ("Prove what you see" in `testing-debugging.md`).

## Audio/images

Every sound and image is an uploaded asset with an id, and the experience must
be allowed to use it: your own upload, or a Creator Store asset that grants
use. Uploaded audio is reviewed before it plays. Get ids from a real upload
(`upload_image`, `open_cloud_invoke`, the generators) or a real search
(`search_asset`) - a guessed id is silence or a grey square, with no error.

## Generative 3D: the actual tool contracts

Creator Store assets look like a shortcut until one arrives with a backdoor
script. The MCP's own generators are the better default for anything
decorative: they produce clean instances you own.

| Goal | Tool | Required args |
|---|---|---|
| Blocky structures, modular builds | `generate_procedural_model` | `prompt` (+ `attachedImageUri` to guide from an image) |
| Organic props, weapons, statues | `generate_mesh` | `textPrompt` (`maxTriangles` to cap cost) |
| PBR surface variants | `generate_material` | `materialPattern`, `materialId`, `baseMaterial`, `materialDescription` |
| Re-skin an existing mesh | `generate_texture` | `textPrompt` + `instance_path` or `model` |
| A whole scene from a prompt | `generate_scene` | `textPrompt` and/or `images`; optional `boundingBoxPosition` / `boundingBoxSize` |
| Rigged character | `generate_avatar` | `textPrompt` |
| Rig an existing Model as R15 | `auto_setup_avatar` | `instance_path` (+ `studio_id`) |
| Split a mesh into named parts | `segment_mesh` | `parts` (max 5 names) |

Working sequence with an image reference (the one that actually saves retries):

1. `store_image(filePath)` → returns an `IMAGEID_<id>` URI.
2. `generate_procedural_model(prompt = "...", attachedImageUri = "IMAGEID_<id>",
   async = true)` → `jobId`.
3. `wait_job_finished(jobId, timeout = 300)`.
4. `inspect_instance` the result: part count, size, `Anchored`.

Conventions that keep output from looking like AI slop:
- **Prompt the material, not just the shape.** "weathered concrete, chipped
  corners, moss in seams" produces a usable surface; "a wall" produces plastic.
- **Generate materials once, reuse as `MaterialVariant`.** Six `generate_material`
  calls across a whole map beats sixty mesh variants for coherence and cost.
- **Cap polygons.** `maxTriangles` on `generate_mesh`; a 200k-triangle prop is a
  performance bug you inherit.
- **Anchor and weld.** Every generated static part gets `Anchored = true`; dynamic
  assemblies get `WeldConstraint`s, not loose parts.
- **Verify visually.** Generate → `screen_capture` with explicit camera framing →
  look at it. A generator returning success is not a scene that reads.

## Quarantine gate for Creator Store inserts

`insert_asset` drops whatever the asset contains into your place, including
scripts. Never parent an inserted asset straight into `Workspace`.

```lua
--!strict
-- execute_luau, datamodel_type = "Edit", after insert_asset
local assetId = 1234567  -- replace with the inserted asset's id
local quarantine = Instance.new("Folder")
quarantine.Name = "Quarantine"

local inserted: Instance? = nil
for _, inst in workspace:GetDescendants() do
    if inst:GetAttribute("AssetId") == assetId then inserted = inst; break end
end
if not inserted then return "insert not found - inspect the tree first" end

inserted.Parent = quarantine

local removed = {}
for _, inst in inserted:GetDescendants() do
    if inst:IsA("BaseScript") then
        table.insert(removed, inst:GetFullName())
        inst:Destroy()          -- decorative assets need no code
    end
end

-- Normalize physics for static environment geometry.
local parts = 0
for _, inst in inserted:GetDescendants() do
    if inst:IsA("BasePart") then
        parts = parts + 1
        inst.Anchored = true
        inst.CanTouch = false
        inst.CanQuery = false
    end
end

inserted.Parent = workspace
quarantine:Destroy()
return { parts = parts, scripts_removed = removed }
```

Then `script_grep` for `HttpService`, `require(` and `loadstring` inside the
result before you trust it. If the count is non-zero after the strip, do not ship
the asset.

## Procedural props are free and always available

The AI generators are convenient, not guaranteed: if `generate_mesh` returns an
entitlement or quota error, **that is not a reason to buy anything** (see
`free-stack.md`). Fall back to a data-driven part kit — it costs nothing and
runs in a single `execute_luau` call.

One table in, a coherent prop out:

```lua
--!strict
-- execute_luau, datamodel_type = "Edit"
-- A prop is a list of parts; every field has a default so a kit entry stays short.
type Piece = {
    size: Vector3,
    offset: Vector3?,
    color: Color3?,
    shape: Enum.PartType?,
    material: Enum.Material?,
}

local PALETTE = {
    wood = Color3.fromRGB(120, 83, 51),
    metal = Color3.fromRGB(117, 122, 128),
    cloth = Color3.fromRGB(168, 61, 61),
}

local KITS: { [string]: { Piece } } = {
    crate = {
        { size = Vector3.new(4, 4, 4), color = PALETTE.wood, material = Enum.Material.Wood },
        { size = Vector3.new(4.2, 0.3, 4.2), offset = Vector3.new(0, 1.6, 0), color = PALETTE.metal },
    },
    bench = {
        { size = Vector3.new(6, 0.4, 2), offset = Vector3.new(0, 1.6, 0), color = PALETTE.wood },
        { size = Vector3.new(0.4, 1.6, 2), offset = Vector3.new(-2.6, 0.8, 0), color = PALETTE.metal },
        { size = Vector3.new(0.4, 1.6, 2), offset = Vector3.new(2.6, 0.8, 0), color = PALETTE.metal },
    },
}

local function build(kitName: string, at: Vector3, heading: number): Model
    local kit = KITS[kitName]
    if not kit then error("unknown kit: " .. kitName) end
    local model = Instance.new("Model")
    model.Name = kitName
    model.Parent = workspace
    for _, piece in kit do
        local part = Instance.new("Part")
        part.Size = piece.size
        part.Shape = piece.shape or Enum.PartType.Block
        part.Color = piece.color or PALETTE.wood
        part.Material = piece.material or Enum.Material.SmoothPlastic
        part.Anchored = true          -- static props never fall
        part.CanCollide = true
        part.CFrame = CFrame.new(at + (piece.offset or Vector3.zero))
            * CFrame.Angles(0, heading, 0)
        part.Parent = model
    end
    return model
end

build("crate", Vector3.new(0, 2, 0), 0)
build("bench", Vector3.new(12, 0, 0), math.rad(90))
return "props built"
```

Why this beats importing a model:
- **It is yours.** No scripts, no licence, no quarantine pass needed.
- **It is cheap.** A 3-part bench is 3 parts; a marketplace bench is often 200.
- **It is editable.** Change `PALETTE` and the whole set re-skins coherently.

Rule of thumb for a coherent world without spending anything:

| Element | Free source |
|---|---|
| Structural (walls, floors, platforms) | part kits like the above |
| 3-5 hero objects | `generate_mesh` |
| Surface detail | `generate_material` variants applied across many parts |
| Foliage/rocks | `generate_procedural_model` or part kits with random rotation/scale |
| Terrain | `worldbuilding-lighting.md` heightmap |
| Lighting | one preset from the same file |

Randomise with a **seeded** generator (`Random.new(seed)`), never `math.random`
for layout: a re-run must reproduce the same world, or you cannot tell a
regression from a reshuffle.

## Uploading files as assets: Open Cloud through the Studio MCP

`upload_image` only takes http(s) image URLs. For GLB, FBX, OGG, MP3, WAV, PNG
and the other asset types, use `open_cloud_invoke` against the Assets API.
Reported from a production game project (2026-11); the argument shapes match
the live tool schema (2026-11-16).

Create:

```text
open_cloud_invoke(
  method: "POST", endpoint: "/assets/v1/assets",
  scopes: ["asset:read", "asset:write"],
  files: [{ name: "fileContent", path: "<absolute path>" }],
  body: '{"request": {"assetType": "Audio", "displayName": "Siren",
          "description": "Air-raid siren",
          "creationContext": {"creator": {"userId": "<id>"}}}}')
```

- The body needs the `"request"` wrapper. A body with the fields at the top
  level fails, and so does `files` given as a map instead of an array.
- `creator` is `{"userId": ...}` or `{"groupId": ...}` for a group game.
- The call returns an operation. Poll `GET /assets/v1/operations/<id>` until
  `done` is true; the response then carries the asset id.
- Audio then sits in moderation ("Reviewing", then "Approved"). It is not
  shipped until it is approved: do not wire it into the game and call it done
  while it is still under review. A review can also refuse it hours later: run
  the `sound-audit` probe in Play before a release (sounds never load in Edit).

New revision of the same asset (ids in config stay put):

```text
open_cloud_invoke(
  method: "PATCH", endpoint: "/assets/v1/assets/<id>",
  scopes: ["asset:read", "asset:write"],
  files: [{ name: "fileContent", path: "<absolute path>" }],
  body: '{"request": {"assetId": "<id>"}}')
```

`InsertService:LoadAsset(id)` then serves the new revision, so the id in
config does not churn. Audio cannot be updated in place (the docs list content
updates for `.fbx` only): a changed sound is a new upload with a new id.

What a GLB uploaded this way (`assetType: "Model"`) turned into, measured with
a probe asset in a second production project (live 2026-11):

- 1 Blender unit = 1 stud; Blender (x, y, z) arrived as Roblox (-x, z, y).
- Each Blender object became one `MeshPart` named after it, inside a model
  named `<Object>_Node`. The file's origin is lost, positions relative to it
  are kept, so an importer can place every piece exactly (it measured 0.000
  position and size error across six packs).
- Materials and colours were dropped (grey Plastic). Vertex colours (a colour
  attribute) survived and multiply the part's `Color`: author tint in the
  vertex colours, set material and base colour in the importer.
- Parts arrive unanchored; anchor or weld them in the importer.
  `CollisionFidelity` can be set there in Edit.
- Model uploads were approved at once; `InsertService:LoadAsset(id)` works in
  Edit, so the importer can be an `rbforge exec --dm Edit` script generated
  from the pack's JSON.

From a later, longer run of the same project (9 model packs, 53 material
images; field 2026-11):

- **A mesh with no UVs imports flat**: textures and `MaterialVariant`s show
  nothing on it. Box-project UVs in the Blender kit before export (one UV unit
  = 8 studs is a workable scale) and export with `export_texcoords=True`
  (option checked on Blender 5.3). `rbforge assets check <file.glb>` lists
  `meshes_without_uv`; add `--require-uv` to fail a textured pack on them. A
  vertex-colour pack can stay UV-less on purpose.
- **Weld before you decimate.** Decimating a mesh whose vertices are not merged
  tears it at every seam; merge by distance first, then decimate.
- **AI-generated meshes are not repeatable run to run.** Keep the raw generated
  mesh as the source of truth in the repo, and prove a rebuild from it is
  byte-identical. One generated creature came to 5,704 triangles, one closed
  shell, no triangle off the UV scale, and `assetforge probe` said it fits.
- **Check every tiling material at 5 and 20 studs on a real mesh.** A procedural
  cloth at 64 threads read as basket weave on a model; 128 threads, normal
  strength 1.2 and a lower weave weight in value and height (0.12, 0.35) read
  as cloth. A flat swatch hides this.
- **One manifest for every id**: model and image ids in one file
  (`art/export/assets.json`), written by the upload step, read by the importer.
- **Prove the import**: after the import script, report pieces, parts, missing
  count and the position and size error (target 0 for all), then compare the
  silhouette beside an existing character at 20 and at 5 studs.

Limits: at most 5 files of 20 MB per call, and only from a directory the
creator approved in Assistant Settings -> MCP Permissions. A rejected file means
"ask for approval", never "copy it into an approved folder". An upload is a real
write to the owner's account: ask before the first one and record the ids in the
repo.

## Blender -> Roblox rigged meshes

Two ways to bring a character or creature in; pick by how it will be animated
(`animation.md`, "Choose the route first"):

- **Skinned mesh with bones, animated by clips** - the standard route. Rig and
  skin in Blender, import through Studio's 3D importer, play Animation assets
  through an `AnimationController` + `Animator`. The engine does the per-frame
  work. Official walkthroughs: `rb_docs_search "rig a simple mesh"`,
  `"skin a simple mesh"`.
- **One rigid mesh per segment, joined and posed from code** - for fully
  procedural animation only. It costs a per-frame update for every joint of
  every instance, so it needs distance LOD. The notes below are from a
  production project that took this route (2026-11).

For the segmented route:

- Export **one mesh per rig segment** (head, torso, upper arm, ...) and join
  them with `Motor6D`s created from code.
- **Measure the orientation once instead of assuming it.** Two production
  projects disagree: one placed every segment with a 180° yaw because its
  meshes faced +Z; the other measured GLB uploads mapping Blender (x, y, z) to
  Roblox (-x, z, y), so a model facing Blender's -Y (its front view) arrives
  facing Roblox -Z, forward, with no yaw. Which one you get depends on how the
  source was authored and exported. Upload one asymmetric probe mesh (a wedge
  with a marked front and left), read its parts' `CFrame` after `LoadAsset`,
  and fix the direction in the Blender script, not with a yaw scattered through
  the Luau.
- Have the Blender script write the rig (segment names, joint pivots, sizes) to
  JSON, and generate a Luau spec module from that JSON. The Luau side never
  hand-copies numbers from Blender.
- Seed randomness with fixed integers or `sum(map(ord, name))`, never Python's
  `hash()`: string hashing is salted per process, so the geometry drifts
  between two builds of the same file.
- Keep baked **metalness at or below ~0.45**. At 0.8, metal reflects Roblox's
  dull default sky and reads as black.
- Gear worn on avatars (pads, masks, sleeves) needs **superellipse shells**, not
  sphere caps: limbs are rounded boxes, so a sphere lets the corners poke
  through. An exponent of 3.4 or more fits most parts, about 8 a tight one.
  Scale per axis to the wearer's part (`limb.Size / referenceSize`) and weld.
- **Measure the head before you model hair, a beard or a helmet for it.** Heads
  are not all boxes: the head of the classic R15 body measured as a round drum,
  and hair made on a box floated off it. Cast rays inward at the head mesh at
  several heights, build the inner shell on that outline with a gap of 0.02 to
  0.04 studs, and check it from the front, side, back and above. (field 2026-12)

## Uploading generated images through the Studio MCP

`upload_image` takes **http(s) URLs**, not file paths, and uploads into the
signed-in account. The loop that works:

1. Generate the PNG locally (Pillow + numpy are enough; nothing is bought).
2. Serve the folder: `python -m http.server 8791 --bind 127.0.0.1`, or
   `python scripts/serve_assets.py --dir <folder> --port 8791`.
3. Call `upload_image` with `http://127.0.0.1:8791/<name>.png` for every file;
   it returns `{url: "rbxassetid://<id>"}`.
4. Store the ids in config. Never re-upload on every run — the account asset
   list is the record.
5. `ContentProvider:PreloadAsync(ids)` on the client, and keep a painted
   fallback underneath every ImageLabel: 225 slices still stream in over ~15 s,
   and Studio edit mode does not fetch textures at all.

Constraints that shaped the design:

- Roblox clamps an upload to **1024 px** on its longest side, so a panorama is
  1024x512, not 4096x2048. Across 32 segments that is ~32 px per panel: sharp at
  distance, visibly pixelated up close - which is exactly what a simulated
  display should look like.
- Uploading is a real write to the owner's account. Ask before the first one and
  record the ids in the repo so nobody has to repeat it.

### Equirectangular projection onto a dome

For azimuth `th` and elevation `phi` (0 at the horizon, pi/2 at the zenith),
each panel takes its slice of one shared panorama:

```
u0 = th0 / (2*pi)          u1 = th1 / (2*pi)
v0 = 1 - phi1 / (pi/2)     v1 = 1 - phi0 / (pi/2)
ImageRectOffset = (round(u0*W), round(v0*H))
ImageRectSize   = (max(1, round(u1*W) - round(u0*W)),
                   max(1, round(v1*H) - round(v0*H)))
```

Round **both edges** from the shared boundary, never the width: rounding widths
independently makes each seam drift a pixel and the joins visibly crawl. Keep
the generator seamless in `u` (integer-frequency sine sums, or blur the noise
field with a wrap) and the seam hides behind a strut.

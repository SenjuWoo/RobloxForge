# Worldbuilding: terrain, lighting, atmosphere

A graybox often reads as a prototype because of its lighting more than its geometry.
Terrain height and one lighting setup are two cheap passes that change every view, and
both are deterministic Luau you can run through `execute_luau`.

## Build it once, in Edit, and save it

Everything in this file is run in the **Edit** datamodel and kept by saving the place
(`save_place`). The scripts are tools: keep them in the repo's `tools/` folder so the world can be
regenerated, but do not make them server start-up code. A world that is the same every session and
is rebuilt by a script on every server start costs boot time for every server, cannot be touched up
by hand, and needs a spawn gate an authored world never needs. Generate at runtime only what is
different per session (`architecture.md`, "Authored or generated").

## Terrain generator (heightmap + slope-based materials)

`Terrain:FillBlock(cframe, size, material)` and `Terrain:FillBall(center, radius,
material)` **overwrite** existing terrain in the target volume — that is what
makes them usable for carving as well as building. Never run a whole map in
one unyielding loop: yield when the thread has held the frame for a while
(`if os.clock() - last > 0.03 then task.wait() last = os.clock() end`), not
after every column - a wait per column spends most of the build idle. For
dense voxel data `Terrain:WriteVoxels` writes a whole region in one call
(`rbforge docs search "Terrain:WriteVoxels"`).

```lua
--!strict
-- execute_luau, datamodel_type = "Edit"
-- One chunk of a heightmap terrain. Run for x = -256..256, 64 studs per call.
local terrain = workspace.Terrain
local SIZE = 4          -- voxel size in studs
local CHUNK = 64
local WATER = 0

local function height(x: number, z: number): number
    -- Three octaves of Roblox noise; scale controls hill frequency.
    local h = math.noise(x / 120, z / 120) * 18
    h += math.noise(x / 40, z / 40) * 6
    h += math.noise(x / 12, z / 12) * 1.5
    return h
end

local function materialFor(h: number, slope: number): Enum.Material
    if h < WATER + 1 then return Enum.Material.Sand end
    if slope > 1.4 then return Enum.Material.Rock end
    if h > 14 then return Enum.Material.Snow end
    return Enum.Material.Grass
end

local x0 = -256
for x = x0, x0 + CHUNK - SIZE, SIZE do
    for z = -256, 256, SIZE do
        local h = height(x, z)
        local dh = math.abs(height(x + SIZE, z) - h) + math.abs(height(x, z + SIZE) - h)
        local slope = dh / SIZE
        local top = math.max(h, WATER)
        local cf = CFrame.new(x, (top - 40) / 2, z)
        local size = Vector3.new(SIZE, top + 40, SIZE)
        terrain:FillBlock(cf, size, materialFor(h, slope))
    end
    task.wait()   -- once per chunk column: never per voxel
end
return "chunk done"
```

Notes that prevent the usual disasters:
- **The CFrame is the block's center, not its corner.** `FillBlock` with a
  corner-style CFrame shifts terrain by half a block and everything floats.
- **Water is a separate `Terrain:FillBlock` with `Enum.Material.Water`** at the
  water level; do not try to make "sand + water" in one call.
- **`SpawnLocation` must sit above your highest terrain** or the player starts
  inside rock. Verify after generating: `inspect_instance` the spawn.
- **Chunk it.** A full 512x512 map at 4-stud voxels in one call will freeze Studio
  or drop the MCP connection.

### Steep ground without ribbed cliffs

Column fills (`FillBlock` per voxel column, or `WriteVoxels` with occupancy 1 below the height and 0
above) make every steep face a staircase of 4-stud ledges. Write fractional occupancy instead, from
the voxel centre's distance to the surface measured along the slope (live 2026-11: visible ribs
became 0.15 studs rms roughness):

```text
occupancy = clamp((h - yCentre) / (RES * min(sqrt(1 + slope^2), 6)), 0, 1)
```

`h` is the surface height at the column, `yCentre` the voxel's centre, `RES` the voxel size (4) and
`slope` the height gradient. Write it with `Terrain:WriteVoxels` per region.

Do not add 0.5 to it, as "a half full voxel ends half way up" suggests. The engine draws a solid surface at
the centre of the topmost voxel that holds anything plus 4 studs times its occupancy, so `0.5 + ...` puts
the ground 2 studs above `h` and everything placed on computed heights sinks 2 studs into it. Cave roofs and
walls follow the same rule: occupancy is the distance inside the rock divided by 4. Water has no such offset.
(live 2026-12: rays against `WriteVoxels` blocks of known fill; the class reference states no rule.)

Seat props and abutments with a downward ray, not from `h`: on a slope the drawn surface also follows the
neighbouring voxels. In Edit, wait about 0.15 s after the write before casting (`task.wait(0.15)`); a ray cast
at once still hit the ground that was there before (field 2026-12). Judge the look in a `Client` capture:
Edit captures can show terrain at a coarse level of detail (`live-iteration.md`, Captures).

### Own terrain materials: slots

`Terrain:SetMaterialSlot(slot, baseMaterial, variantName, tint)` gives one cliff or path its own look without
restyling a default material everywhere. Slots 2-22 hold the default materials, 23-63 are free, and
`GetMaterialSlot` returns `nil` for a free one. `variantName` is a `MaterialVariant` in `MaterialService` with the
same `BaseMaterial`, or `""`. Scripts can use slots in any place; only Studio's own terrain tools need
**Expanded Terrain** (docs, with a paint sample: `rbforge docs search "Script custom terrain materials"`).

- Set the slot first, then paint it: `Terrain:WriteVoxelChannels(region, 4, { SolidMaterialIndex = ...,
  SolidOccupancy = ... })`. The index of a slot that was never set throws, and so does `SolidMaterial` in the same
  call (docs).
- **A ray names the base material, not the slot**: a granite slot based on Limestone answers `Limestone` in
  `RaycastResult.Material` (field 2026-12, Edit and Play). `ReadVoxels` and the `SolidMaterial` channel call every
  slot of your own `Grass` (docs). Footsteps, dig rules and audits that must know the slot read `SolidMaterialIndex`
  with `ReadVoxelChannels`. For the same reason a `ReadVoxels`, change, `WriteVoxels` pass should turn those slots
  into plain grass (follows from the docs, not measured): edit such ground through the channels.
- `Terrain:ReplaceMaterial` changes default materials only and leaves your slots alone (docs).
- **Grass blades** (`Terrain.Decoration`) grow on `Grass` (docs) and on slots whose base is `Grass`, drawn in the mean
  colour of the slot's `ColorMap` times its tint (field 2026-12, Studio 0.751). Petals or snow painted into that
  picture give straw-white blades: base such ground on `LeafyGrass`, which grows none.

### Bed scattered rocks and trees

A piece set on its lowest vertex, or on the ground height under its centre, shows its underside on a slope. Test the
rim: look up from below at the piece's own underside and sink it until no rim point stands clear of the ground.

```lua
--!strict
-- How far a placed piece still has to sink. radius = half its footprint, groundAt = ground height at x, z
-- (a downward ray that ignores the piece, or the height function the terrain was written from).
local function rimGap(piece: Model, radius: number, height: number, groundAt: (number, number) -> number): number
	local only = RaycastParams.new()
	only.IncludeInstances = { piece }
	local centre, gap = piece:GetPivot().Position, 0
	for i = 0, 11 do
		local angle = i * math.pi / 6
		for _, share in { 0.55, 0.75, 0.95 } do
			local x = centre.X + math.cos(angle) * radius * share
			local z = centre.Z + math.sin(angle) * radius * share
			local y = groundAt(x, z)
			local hit = workspace:Raycast(Vector3.new(x, y - height * 2, z), Vector3.new(0, height * 2.4, 0), only)
			if hit then
				gap = math.max(gap, hit.Position.Y - y)
			end
		end
	end
	return math.min(gap, height * 0.3) -- deeper than that it is an overhang, part of its shape
end
```

Then `piece:PivotTo(piece:GetPivot() - Vector3.new(0, rimGap(...), 0))`. A mesh with `CanCollide` and `CanQuery`
both off does not answer the ray: turn `CanQuery` on while measuring. (field 2026-12: visible undersides beside the
roads fell from 33 rocks to 10, all of them overhangs.)

### Wind and trampling: decide per piece

A client script that sways or bends whole models must skip every model that has a `CanCollide` part or is a rock.
Tagging a whole pack is not enough: steps and boulders exported beside shrubs then tilt under the player, and a walk
test still passes because the tilt is small (field 2026-12: 933 of 10,909 tagged models were stone). After every
placing run, count the tagged models that hold a collidable part or a rock mesh; the count must be 0.

## Lighting starting points

Set these through `execute_luau` in Edit mode; they are plain property writes. They show which
properties work together; the values belong to the game's own mood and time of day, judged from captures.

```lua
--!strict
-- execute_luau, datamodel_type = "Edit"
local Lighting = game:GetService("Lighting")

-- Golden-hour outdoor: warm key light, cool ambient, readable shadows.
Lighting.ClockTime = 17.2
Lighting.Brightness = 2.4
Lighting.Ambient = Color3.fromRGB(70, 70, 82)
Lighting.OutdoorAmbient = Color3.fromRGB(96, 104, 128)
Lighting.EnvironmentDiffuseScale = 0.4
Lighting.GlobalShadows = true

local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere")
if not atmosphere then
    atmosphere = Instance.new("Atmosphere")
    atmosphere.Parent = Lighting
end
atmosphere.Density = 0.32
atmosphere.StartDistance = 150 -- studs kept clear in front of the camera
atmosphere.Haze = 1.8
atmosphere.Glare = 0.15
atmosphere.Color = Color3.fromRGB(199, 199, 199)
atmosphere.Decay = Color3.fromRGB(106, 112, 125)

local bloom = Lighting:FindFirstChildOfClass("BloomEffect")
if not bloom then
    bloom = Instance.new("BloomEffect")
    bloom.Parent = Lighting
end
bloom.Intensity = 0.4
bloom.Size = 24
bloom.Threshold = 1.1

local cc = Lighting:FindFirstChildOfClass("ColorCorrectionEffect")
if not cc then
    cc = Instance.new("ColorCorrectionEffect")
    cc.Parent = Lighting
end
cc.Saturation = 0.08
cc.Contrast = 0.12
cc.TintColor = Color3.fromRGB(255, 246, 235)

return "lighting applied"
```

Variants worth having on hand (same block, three numbers changed):

| Mood | ClockTime | Brightness | Atmosphere Density | ColorCorrection Saturation |
|---|---|---|---|---|
| Golden hour | 17.2 | 2.4 | 0.32 | +0.08 |
| Overcast mystery | 9.0 | 1.4 | 0.55 | -0.15 |
| Night neon | 0.2 | 0.8 | 0.18 | +0.25 |

Rules:
- **One coherent setup per place** (or per zone, switched on the client). A warm `ColorCorrection` on a warm
  atmosphere tints everything twice; judge the two together.
- **Distance haze comes from the `Atmosphere`** (`Density`, `Offset`, `StartDistance`). While one is under
  `Lighting`, the `Fog*` properties are hidden and have no use (docs).
- **List the effects that are already there before adding yours.** Several `ColorCorrectionEffect`s compose
  (docs), so an old one keeps tinting under your new one: change it or remove it.
- **Metal needs something to reflect.** `Lighting.EnvironmentSpecularScale` is 0 by default (docs); raise it and
  give the place a `Sky` before judging metal.
- **Verify with a framed screenshot**, not the default viewport ("Framing a
  screenshot as evidence" in `studio-mcp.md`).

### Lamps, panes and closed sets

- **A far shot without lamps** is `Camera.Focus` left on the character: see `sharp-edges.md` and set it with every
  scripted camera. `rbforge probe camera-pin` does.
- **`EnvironmentDiffuseScale` lights closed rooms too.** It adds the sky of the current hour everywhere, also inside
  a sealed dome or a stage hidden underground (field 2026-12). For a black room set it, `Ambient` and
  `OutdoorAmbient` to 0 on the client while the scene runs, then restore them.
- **Neon still receives light.** The same orange Neon read amber on a window beside a lamp and red on a lantern
  whose `PointLight` sat inside, behind its own panes (field 2026-12). Judge pane colours in place, next to each
  other; give the panes of closed lanterns a lighter colour, or put the light in front of them.

## Lighting style

`Lighting.LightingStyle = Enum.LightingStyle.Realistic` (with
`PrioritizeLightingQuality = true`) is writable from `execute_luau` and from the
Rojo project file; `Lighting.Technology` is not writable from script context.
Record lighting in `default.project.json` so a fresh sync keeps it.

## Mechanisms that read as real

Travel time, easing, a visible state and a consequence make a mechanism believable. Pattern for an
anchored moving door, gate, bridge or lift:

- one collidable part carries the state attributes (`IsOpen`, HP), so the server contract stays one part;
- every detail part is captured once as an offset from it and moved with `workspace:BulkMoveTo` each
  Heartbeat;
- smoothstep easing over the travel time, effects and lights chosen for the setting, and a token that
  cancels an interrupted animation;
- sounds are optional instances created only when an asset id exists.

## Procedural kit habits

- Build in a local frame (`scope(parent, frame)` returning `p`, `beam`, `rod`,
  `post` helpers) so the same code places several plots or a rotated building.
- One palette per area; vary colour slightly per panel when a surface looks
  flat, and split a very large surface into panels instead of one slab.
- Every prop touches something unless it is meant to float: run the
  connectivity proof (`testing-debugging.md`).
- Block sight lines between areas that should feel separate (hills, buildings,
  haze).

## Streaming and large maps

`Workspace.StreamingEnabled` is on by default in new places and is a Studio
property, not something a script can set. Keep it on for any large map and
write client code that tolerates parts that have not arrived. For an old place
that has it off, load the `rbx-convert-to-streaming` skill first (streaming
targets, `Model.ModelStreamingMode`, persistence): turning it on without
reading that is how "my script cannot find the part" bugs happen.

## Art-direction pass on a prototype world

A world that works but looks like a test map usually improves in this order; change it when the game needs
something else. Decide the art direction first (genre, mood, two or three references); the examples are not a
style. Capture from a fixed pose between steps.

1. **Look first, geometry second.** Engine `Sky` (so night works), a `Clouds` instance under Terrain, one
   `Atmosphere`, water colour/reflectance/wave size, and `Terrain:SetMaterialColor` for the materials in use.
   Keep per-phase values (clock, ambient, haze, grade, cloud cover) in one config table that both the server
   cycle and any client override read.
2. **Tune in Edit, encode in config.** Apply a candidate profile with a few property writes, capture from two
   fixed poses, adjust, and only then write the numbers into the table. Two calls per iteration instead of a
   Play boot per iteration.
3. **Dress the largest surfaces the player sees.** Leave the collision core untouched and add rhythm, breaks
   and detail that fit the setting. Build each module in the frame of the surface it decorates and split
   anything that would cross a doorway.
4. **Give the horizon a destination** the player can see from the spawn exit (a `Persistent` model stays loaded
   under streaming).
5. **Mark the routes.** `Terrain:ReplaceMaterial(region, 4, from, to)` along a line changes no height and
   leaves water alone.
6. **Then the props**, with materials and wear that match the setting, kept out of the play lanes.
7. **Dress safe areas last**, off any land the player can build on. An ellipsoid (a block with a `SpecialMesh`
   sphere takes the block's size per axis) makes flat crowns and loose canopies; keep foliage non-solid and
   non-queryable.

While dressing: do not move or resize the collision geometry; seed every random choice from a
position so a rebuild is identical; rerun the route and combat suites after any prop that collides.

### Defaults that read wrong at first look (live 2026-11)

Each of these makes a first capture look broken; none is an error, so nothing reports it:

- the stock sky is a flat cyan: give the place its own `Sky` (gradient or painted) before judging any colour;
- a strongly tinted `Atmosphere.Decay` paints every far mountain one colour (teal); keep `Decay` near grey and
  put mood in `Color` and the grade;
- `Enum.Material.Mud` renders wet and nearly black at road scale; a dirt road is `Ground`;
- `CorrodedMetal` over a whole box reads as an orange cube; painted steel is `Metal` with rust as patches;
- `Terrain:ReplaceMaterial` from grass to ground also removes the grass blades there;
- an imported glow, ember or particle keeps its default colour (cyan-white) until the importer sets one: set a
  warm colour per effect when the fire's embers come out teal.

## Audit the built world, then look at it

A dressed world hides placement bugs no suite trips over. Run the `world-audit` probe (Edit) after every
rebuild. It typically finds attachments far up in the sky (positioned before they had a parent, see
`sharp-edges.md`), props hovering over steep ground and set pieces standing inside each other:

```text
rbforge probe world-audit --run --set root=workspace.World
```

It reports floating pieces (a downward ray from the piece's footprint finds nothing within the gap), pieces
whose bounding boxes overlap past a tolerance, and attachments far from their part, each with a position.
Every line is a lead. **Then look:** a floater on the skip list shows up only in a capture. A skip list hides
exactly the case you stopped checking, so the probe prints
what it skipped, each with the pattern that matched, and says "N of M shown" when a section is capped
(`max`, default 200; `max=0` shows all).

## Scale first, then collision

Scale and collision are cheap to settle before content and expensive after it.

**Scale before the first building.** Doors, steps, benches, walls and creature classes are sized against
the avatar the game uses, not guessed. `rbforge templates scale-yard` builds a stock R15 mannequin beside
the game's reference sizes (Edit, 400 studs off the origin, removed afterwards); `rbforge capture` shoots
it from three sides; the `scale-check` probe measures the avatar (bounding-box height H, HipHeight, part
sizes; StarterPlayer's jump height and slope limit) and reports each reference as a multiple of H,
out-of-band first. Its bands are starting points to tune once someone has walked through the door, not
engine facts. Two engine numbers it reads instead of guessing: `CharacterJumpHeight` (7.2 studs by
default: a wall lower than that is a step for a player) and `CharacterMaxSlopeAngle` (89 degrees by
default, so a slope limit only exists if the game sets one). The engine documents no step-climb height:
set it from what your character actually climbs.

**Collision after every rebuild**, short and ranked, each line with a position:

```text
rbforge probe walk-sweep --run --set center=Vector3.new(0,0,0) --set size=Vector3.new(512,0,512)
rbforge probe wall-sweep --run --set root=workspace.World --set skip='{"Leaf","Grass"}'
rbforge probe group-check --run
rbforge probe assembly-check --run --dm Server
```

- `walk-sweep` - a grid of downward rays as a character's ground check sees it: holes, steps too tall to
  walk up but too low to be a wall, ground steeper than the slope limit; grouped into regions, largest
  first.
- `wall-sweep` - knee, waist and head rays against every visible surface: WALK-THROUGH (seen, but every
  ray passes: no collider of its own and none around it) and THIN colliders under a stud.
- `group-check` - visible parts a gameplay ray cannot hit: in a collision group that does not collide
  with the ray's group (`RaycastParams.CollisionGroup`, Default when unset), or `CanQuery=false` with
  `CanCollide=false` (CanQuery does nothing on a collidable part).
- `assembly-check` - a character whose assembly root is not its HumanoidRootPart (welded gear won the
  root: an anchored part always wins, then `Massless=false`, then `RootPriority`), heavy gear, and in the
  Server datamodel who owns each unanchored assembly.

## Checklist before calling a world done

- [ ] spawn is above terrain and faces the first objective
- [ ] no part the player can see is unanchored
- [ ] flat ground and steep ground read as different materials, where the game has terrain
- [ ] one coherent lighting setup per place or zone, captured by day and, if the clock moves, at night
- [ ] the player can see where to go from the spawn exit
- [ ] `world-audit` probe clean (or every lead explained) after the last rebuild
- [ ] `scale-check` references in band (bands tuned to this game), scale yard removed
- [ ] `walk-sweep`, `wall-sweep`, `group-check` and `assembly-check` clean or explained
- [ ] `screen_capture` framed on the playable area, and actually looked at

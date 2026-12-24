# UI craft: a look chosen for this game, readable in play

Choose the look from this game's genre, audience and reference images, then hold it on every screen. A
cartoon simulator, a horror game and a shooter need different shapes, type and colour, so nothing below is a
style. It lists what makes an interface look unconsidered, and the engine facts that decide whether it can be
read. Input and safe areas: `ui-mobile.md`.

## What makes a UI look unconsidered

- **One treatment on every element**: the same box, stroke, spacing and weight everywhere, so nothing leads
  the eye.
- **Type nobody chose.** Pick `FontFace` families that fit the game and use size, weight and colour for
  hierarchy.
- **Readouts covering what the player must see at that moment** (aim, threat, the next jump).
- **Colour without meaning.** Name the tokens the game needs and give each one job.
- **Icons from mixed sets**, or emoji as placeholders (their glyphs differ per platform).
- **Fake progress and fake numbers**: a bar not tied to real stages, a stat that disagrees with the server.
- **A control for something the server cannot do yet.** Hide it until the backend exists.

## Engine and legibility notes

- Text over a bright scene needs a stroke, a shadow or a backing; check it on the brightest view. A soft
  dark edge is `TextStrokeTransparency` around 0.5 with a dark `TextStrokeColor3`.
- A `UIGradient` fades along one line by default. For a backdrop that fades out on every side set its `Type`
  to `Enum.GradientType.Elliptical` or `Radial` (docs); strips are needed only for a shape neither gives.
- Keep `UIGradient` off a label that uses `TextStrokeColor3`: the gradient blends with the stroke and costs
  frame time (docs).
- Author at one resolution and scale clusters with `UIScale` from the viewport, not with per-element
  offsets.
- `UIGradient.Transparency` replaces the object's own transparency; see "A glass panel that renders as a
  black bar" below.

### If the game has a visor, a cockpit or a helmet display

A diegetic display belongs on `SurfaceGui` panes in 3D, not on a full-screen `ScreenGui` overlay. Facts from a
camera-bound build (field):

- Keep the panes depth-tested with `LightInfluence = 0`. `AlwaysOnTop` panes this close to the eye (about
  0.75 studs) did not render (field; `sharp-edges.md`).
- Move the panes with the field of view so zooming does not resize the display:
  `depth = D * tan(refFov/2) / tan(fov/2)`.
- Author in 1080p pixels with `PixelsPerStud = 1080 / (2 * depth * tan(fov/2))`.
- Tilt each pane toward the eye by yaw and pitch only
  (`CFrame.fromEulerAnglesYXZ(-pitch, math.pi - yaw, 0)`); `CFrame.lookAt` rolls the corner panes.
- Any added sway is an angle on screen: a lagging rotation throws the panes off-screen on a fast turn, so
  clamp it.

## Before you call the UI done

- [ ] Captured at the target resolution **and** in a small window: nothing clipped, nothing overlapping.
- [ ] Captured over the brightest scene in the game: every label still readable.
- [ ] Every number on screen traces to a server value or a real client state.
- [ ] Instances counted: a HUD that stopped halfway still photographs as a HUD
      (`hud=true frames=467 labels=151`).
- [ ] Fonts, shapes and colours were chosen for this game and match on every screen.
- [ ] Nothing covers what the player has to see during play.
- [ ] Loading screens gate on real readiness (world, character, camera) and can fail visibly instead of
      hanging at 99 %.

## Working with a concept image

Read a mockup for anchor positions, what is emphasised, how much empty space there is and the spacing rhythm,
then rebuild it with native components. A mockup pasted into an `ImageLabel` does not scale, localize or take
input.

When a pass is rejected, find out which axis failed - shapes, fonts, composition, colour, detail or motion -
and change that one. "Make it better" does not say which.

## A "glass" panel that renders as a black bar

`UIGradient.Transparency` **overrides** the object's `BackgroundTransparency` for every pixel it covers. A
panel set to `BackgroundTransparency = 0.62` with a gradient whose first keypoint is `0` renders fully opaque
at that end, so a translucent HUD sits on solid black slabs. Drop the gradient, or give its keypoints the
transparency you want.

The same applies to `ImageLabel` tint gradients and to `UIStroke` transparency keypoints. When a review says
"weird black bars", check the gradient before you touch the layout.

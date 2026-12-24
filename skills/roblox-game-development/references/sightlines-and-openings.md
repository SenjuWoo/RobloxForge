# Sight lines through openings

A flat coloured wall or "screen effect" that appears from one direction only has two common causes. Check the
first one before anything else.

1. **A SurfaceGui painting outside its part.** New instances read `ClipsDescendants = false` (checked in the
   engine's reflection data, 2026-12) although the class page names `true` as the default, so set it
   explicitly. With it off, a child that crosses the canvas edge (a parallax layer, an oversized background, a
   panorama slice with a negative offset) is drawn past the part's face, in mid-air, on that side only; one
   that lies completely outside is not drawn (docs). There is no geometry there, so raycasts, box queries and
   part scans do not see it. The `gui-overflow` probe lists offenders in a live place; in one model:

   ```lua
   for _, g in model:GetDescendants() do
     if g:IsA("GuiObject") and g:FindFirstAncestorWhichIsA("SurfaceGui") then
       local p, s = g.Position, g.Size
       if p.X.Scale < 0 or p.Y.Scale < 0 or p.X.Scale + s.X.Scale > 1 or p.Y.Scale + s.Y.Scale > 1 then
         print(g:GetFullName())
       end
     end
   end
   ```

2. **The world outside seen through a hole**: a backdrop, terrain or sky lit flat enough to read as a surface.

## Find which one it is

- **"It shows from here but not from there" describes a sight line, not a part.** Reproduce it with the camera
  where the reporter stood, looking where they looked, before and after the fix.
- **Bisect by hiding, with a fixed camera.** Capture from explicit camera coordinates, reparent one whole model
  to `ServerStorage`, capture again from the same pose. Artefact gone: it lives in that model; put it back and
  halve the children. This also finds causes no query can (SurfaceGui overflow, beams, particles). The `hide`
  and `restore` probes do the same and remember what they moved.
- **Know what your queries skip.** Raycasts, `GetPartBoundsInBox` and `GetPartsInPart` skip a non-collidable part
  whose `CanQuery` is false, which is most generated decor. An "all clear" from them proves nothing there; the
  `ray-all` probe reads every surface on the line.
- **Look through the opening, not at it.** Grass, sky, terrain or a neighbouring building seen through a door
  renders as a flat rectangle with a hard edge.

## Fix the opening

- **Carry the structure past the hole.** A passage that ends at the wall shows whatever is behind it; continue
  floor, roof and walls far enough that the view ends on something you built.
- **Do not delete the geometry that seals an opening.** Where a corridor crosses a shell, split each crossing
  panel into pieces around a doorway the size of the corridor: left strip, right strip, top piece. Split pieces
  take sub-ranges of the parent's image rect, so a projected picture stays continuous.
- **Constrain every axis when you select panels to cut.** A test on one coordinate also hits the opposite side of
  the building.
- **Put the fix where the geometry comes from.** A shell built by a script loses a hand-placed patch at the next
  build, and a patch written in world coordinates fixes one copy of a repeated building.

## Decorative geometry is not structure

- Decor built from parts is `CanCollide = false` and usually `CanQuery = false`: a collidable piece snags the
  player in a doorway, a queryable one makes every "is this corridor clear" check wrong.
- Clamp generated decor to the volume it decorates, in the coordinate space you measured in. A piece that starts
  outside the wall shows through the door and under the floor, and reads as a rendering bug.

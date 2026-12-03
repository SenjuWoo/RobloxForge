# scale-yard - a stock R15 mannequin beside door, step, bench, wall and creature sizes, captured and checked

Scale first: a world built before its door and step sizes are fixed against the avatar gets rebuilt.

1. Edit `SIZES` in `tools/ScaleYard.luau` to the game's own numbers.
2. `rbforge exec tools/ScaleYard.luau` (Edit) - builds `workspace.ScaleYard` 400 studs off the origin:
   the mannequin, then each reference with a `ScaleRef` attribute naming its kind.
3. `rbforge capture --views tools/scale-yard.views.json --out captures/scale-yard` - front, side and high
   views; look at them.
4. `rbforge probe scale-check --run --set root=workspace.ScaleYard` - the avatar's measured height, hip
   height and jump height, and each reference as a multiple of it, out-of-band first.
5. Set `REMOVE = true` and run the script again. While the yard stands, `workspace.StageScaleYard` is set
   and `rbforge save` refuses to save the place.

The bands in `scale-check` are starting points, not engine facts: tune them with
`--set rules={door={{"height",1.2,1.8}}}` once the owner has walked through a door and up a step.

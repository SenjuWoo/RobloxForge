# Checks for what field lessons turned into: probes run against engine doubles, kits, guide snippets.
# Executed by run_tests.py in its own namespace (`check`, `tempdir`, `_ref`, `_trap_ids`, ... are in scope).
import re as _fre
import shutil as _fsh
import subprocess as _fsp


def _lune(text):
    """Run Luau under Lune and return stdout; None when Lune is absent (an error in CI)."""
    if not _fsh.which("lune"):
        if os.environ.get("CI"):
            raise AssertionError("lune is required in CI (scripts/install_ci_tools.py lune)")
        return None
    with tempdir() as d:
        path = os.path.join(d, "t.luau")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("--!nocheck\n" + text)
        done = _fsp.run(["lune", "run", path], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def _double(name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lune", name), encoding="utf-8") as fh:
        return fh.read()


@check("probes: sound-audit waits for slow sounds, stops on refused ones, names the reason, the silent and the muted")
def _():
    from rbforge import probes

    def run(sounds, flags="", **sets):
        code = probes.render("sound-audit", sets)["code"]
        return _lune("SOUNDS = %s\n%s\n%s\nlocal function probe()\n%s\nend\nprint(probe())\nprint('left', __left())\n"
                     % (sounds, flags, _double("mock_sounds.luau"), code))

    place = ('{ ["rbxassetid://1111111"] = { at = "Sound", after = 1, level = 80 },'
             ' ["rbxassetid://2222222"] = { at = "AudioPlayer", after = 18, level = 40 },'
             ' ["rbxassetid://3333333"] = { at = "Sound", refused = "Asset is not approved for the requester" },'
             ' ["rbxassetid://4444444"] = { at = "Sound", after = 2, level = 0 },'
             ' ["rbxassetid://5555555"] = { after = 1, level = 9 } }')
    out = run(place, extra="{ Bell = 5555555 }")
    if out is None:
        return "skip: lune not installed"
    assert "5 sound ids" in out and "4 load, 1 do NOT load, 3 heard" in out, out
    # An 18 s download is slow, not missing; the refused id did not cost the full 30 s.
    assert "2222222" not in out and "after 18" in out, out
    assert _fre.search(r"NOT LOADED  rbxassetid://3333333  \(.*not approved for the requester\)", out), out
    assert "SILENT  rbxassetid://4444444" in out and "left 0" in out, out
    # A muted machine says nothing about any one sound.
    muted = run(place, "MUTED = true", extra='" rbxassetid://5555555 , "')
    assert "Nothing was heard at all" in muted and "SILENT" not in muted and "5 sound ids" in muted, muted
    edit = run('{ ["rbxassetid://1111111"] = { at = "Sound" } }', "EDIT = true", seconds="3")
    assert "NOT IN PLAY" in edit, edit


@check("probes: camera-pin moves Camera.Focus with the lens; T047 finds scripted cameras that do not")
def _():
    from rbforge import probes, traps
    pin = probes.render("camera-pin", {"lx": "1100"})["code"]
    assert "cam.Focus = CFrame.new(look)" in pin and "Vector3.new(1100, 5, 0)" in pin, pin
    bad = ("local camera = workspace.CurrentCamera\ncamera.CameraType = Enum.CameraType.Scriptable\n"
           "RunService.PreRender:Connect(function()\n\tcamera.CFrame = CFrame.lookAt(a, b)\nend)\n")
    assert "T047" in _trap_ids("src/client/Cutscene.luau", bad)
    assert "T047" in _trap_ids("src/client/Cutscene.luau", bad.replace(
        "camera.CFrame = CFrame.lookAt(a, b)", "TweenService:Create(camera, info, { CFrame = goal }):Play()"))
    assert "T047" not in _trap_ids("src/client/Cutscene.luau", bad.replace(
        "\tcamera.CFrame = CFrame.lookAt(a, b)\n", "\tcamera.CFrame = CFrame.lookAt(a, b)\n\tcamera.Focus = CFrame.new(b)\n"))
    assert "T047" not in _trap_ids("src/client/Cutscene.luau", bad.replace(
        "camera.CFrame = CFrame.lookAt(a, b)", "TweenService:Create(camera, info, { CFrame = goal, Focus = at }):Play()"))
    for word in ('local s = "x.Focus = 1"', "local options = { Focus = true }", "options.Focus = true"):  # sets nothing
        assert "T047" in _trap_ids("src/client/Cutscene.luau", bad + word + "\n"), word
    assert "T047" not in _trap_ids("src/client/Cutscene.luau", bad + "local goals = {CFrame = goal; Focus = at}\n")
    # Holding the camera still, or moving a part while it is scripted, is not a shot of somewhere else.
    assert "T047" not in _trap_ids("src/client/Menu.luau", bad.replace("camera.CFrame =", "door.CFrame ="))
    assert "T047" not in _trap_ids("src/client/Walk.luau", bad.replace("Scriptable", "Custom"))
    assert traps.catalog()["T047"] == "docs"
    # Every camera sample in the guides follows the rule it is linted for.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for base, _dirs, files in os.walk(os.path.join(root, "skills")):
        for f in files:
            if f.endswith(".md"):
                with open(os.path.join(base, f), encoding="utf-8") as fh:
                    text = fh.read()
                for line, code in _luau_blocks(text):
                    assert "T047" not in _trap_ids("src/client/Sample.luau", code), "%s:%d" % (f, line)


@check("guides: the rim test for scattered rocks sinks a flat-based rock on a slope until no rim shows")
def _():
    blocks = [code for _line, code in _luau_blocks(_ref("worldbuilding-lighting.md")) if "function rimGap" in code]
    assert len(blocks) == 1, "the rimGap sample is gone from worldbuilding-lighting.md"
    out = _lune(_double("mock_slope.luau") + "\n" + blocks[0] + """
local first = rimGap(piece, R, 8, groundAt)
pivot.Y -= first
print(string.format("%.3f %.3f", first, rimGap(piece, R, 8, groundAt)))
pivot.Y += first + 100
print(rimGap(piece, R, 8, groundAt))
""")
    if out is None:
        return "skip: lune not installed"
    first, after, away = [float(x) for x in out.split()]
    assert abs(first - 0.95 * 6 * 0.36397) < 0.01 and after == 0, out
    assert away == 0, "a base far above the ground is a floater, not a rim: %r" % away


@check("kits: movement-guard sends a refused jump back to the clean position, and its spec can fail")
def _():
    from rbforge import kits
    if not _fsh.which("lune"):
        if os.environ.get("CI"):
            raise AssertionError("lune is required in CI")
        return "skip: lune not installed"
    with tempdir() as d:
        kits.copy("movement-guard", d)
        spec = os.path.join(d, "tests", "MovementGuard.spec.luau")

        def run():
            return _fsp.run(["lune", "run", spec], capture_output=True, text=True, encoding="utf-8", timeout=60)
        good = run()
        assert good.returncode == 0 and "MovementGuard.spec: ok" in good.stdout, good.stdout + good.stderr
        # The obvious version, back to the last position seen, lands inside the smoothed jump.
        module = os.path.join(d, "src", "server", "MovementGuard.luau")
        with open(module, encoding="utf-8") as fh:
            text = fh.read()
        with open(module, "w", encoding="utf-8") as fh:
            fh.write(text.replace("return track.clean", "return track.seen"))
        naive = run()
        assert naive.returncode != 0 and "still gained" in naive.stdout + naive.stderr, naive.stdout + naive.stderr
    security = open(os.path.join(os.path.dirname(kits.kits_dir()), "..", "skills", "roblox-security", "SKILL.md"),
                    encoding="utf-8").read()
    assert "rbforge templates movement-guard" in security


@check("docs: every Studio Assistant brief is exactly what skills/ gives (python scripts/build_briefs.py)")
def _():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    folder = os.path.join(root, "docs", "roblox-briefs")
    sys.path.insert(0, os.path.join(root, "scripts"))
    try:
        import build_briefs
    finally:
        sys.path.pop(0)
    assert len(build_briefs.names()) == 23, build_briefs.names()
    assert not build_briefs.stale(), "run python scripts/build_briefs.py: %s" % sorted(build_briefs.stale())
    brief = open(os.path.join(folder, "roblox-security.md"), encoding="utf-8").read()
    assert "](#reference-references-checklist-md)" in brief and '<a id="reference-references-checklist-md">' in brief

# Checks for the CLI contract, doctor and the state folder. Runs inside tests/run_tests.py's namespace:
# `check`, `tempdir`, `_isolated_home`, `os`, `sys`, `json`, `io`, `contextlib` are already in scope.


def _cli(argv):
    """(exit code, stdout, stderr) of rbforge_cli.main(argv), run in this process."""
    cli_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
    if cli_dir not in sys.path:
        sys.path.insert(0, cli_dir)
    import rbforge_cli
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = rbforge_cli.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


@check("cli: a bad command line is the JSON error object on stdout, exit 2, nothing on stderr")
def _():
    for argv, needle in ((["bogus"], "invalid choice"), (["doctor", "--nope"], "unrecognized arguments"),
                         (["plan"], "required"), (["check", "--scope", "nope"], "invalid choice")):
        code, out, err = _cli(argv)
        assert code == 2 and err == "", (argv, code, err)
        payload = json.loads(out)  # a caller that parses stdout used to get an empty string here
        assert payload["ok"] is False and payload["error"]["code"] == "RBF-ARG-001", payload
        assert needle in payload["error"]["message"], payload
        assert payload["error"]["hint"].startswith("usage: rbforge"), payload
    code, out, _ = _cli(["plan"])
    assert "rbforge plan" in json.loads(out)["error"]["hint"], "the hint names the command being parsed"
    with tempdir() as d:  # what cannot run answers with the same envelope as every other error
        for argv in (["assets", "check", os.path.join(d, "no.glb")], ["assets", "check", os.path.abspath(__file__)],
                     ["map", "prove", "tiny"], ["receipt", "  "], ["audit", os.path.join(d, "no")]):
            code, out, _ = _cli(argv)
            got = json.loads(out)
            assert code != 0 and got["ok"] is False and got["error"]["code"].startswith("RBF-"), (argv, got)
            assert got["error"]["message"] and got["error"]["hint"], (argv, got)
    for argv in (["assets", "check"], ["map", "prove"]):
        code, out, _ = _cli(argv)
        assert code == 2 and json.loads(out)["error"]["hint"].startswith("rbforge "), (argv, out)


@check("cli: --json is accepted by every command (agents pass it to every forge); real --json flags keep their meaning")
def _():
    for argv in (["capabilities", "--json"], ["plan", "make a round-based obby", "--json"]):
        code, out, _ = _cli(argv)
        assert code != 2, (argv, out)
        json.loads(out)
    code, out, _ = _cli(["doctor", "--json", "--no-probe"])
    assert code == 0 and json.loads(out), out


@check("installer: Install.ps1 -DryRun runs under Windows PowerShell 5.1 as documented and changes nothing")
def _():
    import shutil as _shutil
    import subprocess
    shell = _shutil.which("powershell.exe") if os.name == "nt" else None
    if not shell:
        return "skip: Windows PowerShell 5.1 is not on this machine"
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # A child powershell.exe started from pwsh 7 inherits PSModulePath and loses core cmdlets.
    env = dict(os.environ, PSModulePath="")
    for extra, want in (([], "skills install all"), (["-FullSkillSet", "-Agent", "claude"], "--full-set")):
        done = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               os.path.join(root, "Install.ps1"), "-DryRun"] + extra,
                              capture_output=True, text=True, env=env, timeout=120, cwd=root)
        assert done.returncode == 0, (extra, done.returncode, done.stdout[-600:], done.stderr[-600:])
        assert "Dry run: nothing was changed." in done.stdout and want in done.stdout, done.stdout[-600:]
        assert "would run: python src\\rbforge_cli.py doctor --no-probe" in done.stdout, done.stdout[-600:]


@check("cli: a bug inside a command is reported as RBF-INTERNAL-001 JSON, not a traceback")
def _():
    from rbforge import planning
    old = planning.vertical_slice

    def boom(*a, **k):
        raise ZeroDivisionError("planted")
    planning.vertical_slice = boom
    try:
        code, out, err = _cli(["plan", "obby", "reach the end"])
    finally:
        planning.vertical_slice = old
    payload = json.loads(out)
    assert code == 1 and err == "", (code, err)
    assert payload["error"]["code"] == "RBF-INTERNAL-001" and "planted" in payload["error"]["message"], payload
    assert any("boom" in line for line in payload["error"]["details"]["traceback"]), payload
    assert payload["error"]["details"]["command"] == "plan"


@check("doctor: --json carries payload and failures; only a broken install of the forge exits non-zero")
def _():
    from rbforge import doctor, paths
    with _isolated_home():
        code, out, err = _cli(["doctor", "--no-probe", "--json"])
        report = json.loads(out)
        assert code == 0 and err == "", (code, err)
        assert report["payload"]["ok"] is True and report["failures"] == [], report["failures"]
        for key in ("studio", "toolchain", "agents", "docs", "capabilities"):
            assert key in report, key
        with tempdir() as empty:
            real = paths.REPO_ROOT
            paths.REPO_ROOT = empty
            try:
                own = doctor.payload()
                code, out, _ = _cli(["doctor", "--no-probe", "--json"])
            finally:
                paths.REPO_ROOT = real
        assert own["ok"] is False and "mcp_server/server.py" in own["missing"], own
        broken = json.loads(out)
        assert code == 4, code
        assert broken["failures"] and broken["failures"][0]["check"] == "payload" and broken["failures"][0]["fix"]
        text = doctor.render(broken)
        assert "INCOMPLETE" in text and "restore the checkout" in text, text[:300]


@check("doctor: Studio, the toolchain and the agents are collected side by side")
def _():
    import threading
    import time as _time
    from rbforge import agents, doctor, studio as studio_mod, tooling
    seen = []
    gate = threading.Barrier(3, timeout=5)

    def slow(name, value):
        def run(*a, **k):
            seen.append(name)
            gate.wait()  # passes only when all three are in flight at once
            return value
        return run
    old = (studio_mod.snapshot, tooling.status, agents.status)
    studio_mod.snapshot = slow("studio", studio_mod.snapshot(probe=False))
    tooling.status = slow("tools", {})
    agents.status = slow("agents", {})
    try:
        with _isolated_home():
            report = doctor.collect(probe=False)
    finally:
        studio_mod.snapshot, tooling.status, agents.status = old
    assert sorted(seen) == ["agents", "studio", "tools"], seen
    assert report["toolchain"] == {} and report["agents"] == {}


@check("state: a first run from a packaged app creates the state folder for real, and doctor names a copy")
def _():
    from rbforge import doctor, msix
    with tempdir() as local:
        cache = os.path.join(local, "Packages", "SomeApp_abc", "LocalCache", "Local")
        os.makedirs(cache)
        saved = (os.environ.get("LOCALAPPDATA"), msix.WINDOWS)
        os.environ["LOCALAPPDATA"], msix.WINDOWS = local, True
        try:
            home = os.path.join(local, "RobloxForge")
            asked = []

            def outside(command):  # what the WMI-started process does: a real mkdir
                asked.append(command)
                os.makedirs(home)
                return True
            # Redirected shell, folder absent: it is made outside the container, then used.
            assert msix.make_real_dir(os.path.join(home, "runs"), run_outside=outside,
                                      redirecting=lambda l: True) == "real"
            assert asked == ['cmd.exe /c mkdir "%s"' % home] and os.path.isdir(os.path.join(home, "runs"))
            # Already there, or not redirected: nothing is started.
            assert msix.make_real_dir(os.path.join(home, "receipts"), run_outside=outside,
                                      redirecting=lambda l: True) == "plain"
            assert msix.make_real_dir(os.path.join(local, "Other", "x"), run_outside=outside,
                                      redirecting=lambda l: False) == "plain"
            assert len(asked) == 1, asked
            # The outside process could not create it: the folder still works, and is reported.
            failing = os.path.join(local, "Third")

            def no_outside(command):
                os.makedirs(os.path.join(cache, "Third"))  # where a redirected mkdir lands
                return False
            assert msix.make_real_dir(failing, run_outside=no_outside, redirecting=lambda l: True) == "shadowed"
            assert msix.shadow_of(failing) == os.path.join(cache, "Third")
            assert msix.shadow_of(home) is None
            assert msix.shadow_of(os.path.join(os.path.dirname(local), "elsewhere")) is None
            text = doctor.render({"version": "x", "payload": {"ok": True, "checked": 1, "missing": [], "root": "r",
                                  "state_dir": failing, "state_dir_shadowed_by": msix.shadow_of(failing)},
                                  "studio": {"studio_installed": False, "studio_process": {}, "studio_version": None,
                                             "mcp_enabled_setting": {}, "mcp_launcher_found": False},
                                  "mcp_probe": {"responding": None}, "docs": {"present": False},
                                  "toolchain": {}, "agents": {}, "capabilities_by_status": {}})
            assert "SPLIT" in text and os.path.join(cache, "Third") in text, text
        finally:
            msix.WINDOWS = saved[1]
            if saved[0] is None:
                os.environ.pop("LOCALAPPDATA", None)
            else:
                os.environ["LOCALAPPDATA"] = saved[0]


@check("tools: versions are probed together and the report keeps every tool")
def _():
    from rbforge import tooling
    old = (tooling._which, tooling._probe_version)
    tooling._which = lambda name: "/bin/" + name if name in ("rojo", "lune") else None
    tooling._probe_version = lambda path: path.rsplit("/", 1)[1] + "-1.2.3"
    try:
        report = tooling.status()
    finally:
        tooling._which, tooling._probe_version = old
    assert list(report) == list(tooling.TOOLS), "the order and the full set are part of the output"
    assert report["rojo"] == {"found": True, "purpose": tooling.TOOLS["rojo"]["purpose"],
                              "path": "/bin/rojo", "version": "rojo-1.2.3"}, report["rojo"]
    assert report["selene"] == {"found": False, "purpose": tooling.TOOLS["selene"]["purpose"]}


@check("state: the default state folder is created through the packaged-app guard, once")
def _():
    from rbforge import msix, paths
    with tempdir() as local:
        saved = {k: os.environ.get(k) for k in ("LOCALAPPDATA", "RBFORGE_HOME")}
        os.environ["LOCALAPPDATA"] = local
        os.environ.pop("RBFORGE_HOME", None)
        calls = []
        real = msix.make_real_dir

        def spy(path, **kwargs):
            calls.append(path)
            return real(path, **kwargs)
        msix.make_real_dir = spy
        try:
            want = os.path.join(local, "RobloxForge")
            assert paths.home() == want and os.path.isdir(want)
            assert paths.home() == want
            assert calls == [want], "asked once, on the run that had to create it: %r" % calls
        finally:
            msix.make_real_dir = real
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


@check("doctor: a mistyped Studio or launcher override is shown with its fix")
def _():
    from rbforge import doctor
    text = doctor.render({"version": "x",
                          "studio": {"studio_installed": False, "studio_process": {}, "studio_version": None,
                                     "mcp_enabled_setting": {}, "mcp_launcher_found": False,
                                     "mcp_launcher_error": {"code": "RBF-MCP-001", "message": "no such file: nope.bat",
                                                            "hint": "unset RBFORGE_MCP_LAUNCHER"}},
                          "mcp_probe": {"responding": None}, "docs": {"present": False},
                          "toolchain": {}, "agents": {}, "capabilities_by_status": {}})
    assert "INVALID: no such file: nope.bat" in text and "unset RBFORGE_MCP_LAUNCHER" in text, text


@check("docs: `Enum.Material` is the enum's own page, and a page is readable by its site path")
def _():
    from rbforge import docs, paths
    assert docs._query_parts("Enum.Material")[:3] == ("single", "material", "material")
    assert docs._query_parts("TweenService:Create")[:3] == ("qualified", "tweenservice", "create")
    with _isolated_home():
        page = os.path.join(paths.docs_cache_dir(), "content", "en-us", "input", "actions.md")
        os.makedirs(os.path.dirname(page))
        open(page, "w", encoding="utf-8").write("# Actions\n")
        short = docs.read("input/actions.md")
        full = docs.read("content/en-us/input/actions.md")
        assert short["content"] == full["content"] == "# Actions\n"
        assert short["path"] == full["path"] == "content/en-us/input/actions.md", short["path"]
        assert short["url"] == full["url"] and short["url"], short


@check("capabilities: a listed tool with no Studio connected needs a runtime; a connected Studio verifies it")
def _():
    # The Studio MCP launcher answers the handshake and lists every tool with Studio closed.
    from rbforge import capabilities
    tools = sorted(capabilities._LIVE_CONTROL_TOOLS | capabilities._PLAYTEST_TOOLS | capabilities._INPUT_TOOLS
                   | capabilities._VISUAL_TOOLS | capabilities._SUBAGENT_TOOLS)

    def matrix(studios, vision=None):
        return capabilities.compute(studio_snapshot={"mcp_launcher_found": True, "mcp_probe": {
            "responding": True, "tool_count": len(tools), "tools": tools, "studios": studios}},
            host_vision=vision, toolchain={})
    live = ("studio_live_control", "autonomous_playtest", "input_simulation", "visual_verification")
    closed = matrix([])
    assert {closed[n]["status"] for n in live} == {"runtime_required"}, {n: closed[n] for n in live}
    assert closed["official_studio_mcp"]["fix"]
    opened = matrix([{"id": "s1", "name": "Place"}])
    assert {opened[n]["status"] for n in live} == {"verified"}, {n: opened[n] for n in live}
    # A model without vision gets the probes that measure, and every probe it is sent to exists.
    from rbforge import probes
    blind = matrix([{"id": "s1", "name": "Place"}], vision=False)["visual_verification"]
    assert blind["status"] == "manual_step" and "ui-audit" in blind["note"], blind
    assert set(capabilities._MEASURED) <= {p["name"] for p in probes.catalog()}


@check("cli: `plan` reads the genre a sentence names and keeps the whole request as the scope")
def _():
    from rbforge import planning
    for request, genre in (("tower defense with waves", "towerdefense"), ("a story driven rpg", "rpg"),
                           ("a zombie wave survival game", "survival"), ("FPS with crafting", "shooter"),
                           ("knights of the round table", "generic"), ("a round-based murder mystery", "round"),
                           ("cozy base decorating", "generic")):
        assert planning.genre_of(request) == genre, (request, planning.genre_of(request))
    request = "a tycoon where you build a ramen shop with pets and daily rewards"
    code, out, err = _cli(["plan", request])
    plan = json.loads(out)
    assert code == 0 and plan["genre"] == "tycoon" and plan["scope"] == request, plan
    assert "whole request" in plan["rule"], plan["rule"]

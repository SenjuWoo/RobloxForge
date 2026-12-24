# Checks for everything that talks to Studio, and for the probes: session limits, hosted runs, save, push
# mapping, and each probe run against a small box world under Lune (tests/lune/mock_world.luau).
# Executed by run_tests.py in its own namespace (`check`, `tempdir`, `_live_project`, `_tool_cache`, ... in scope).
import re as _sre
import shutil as _ssh
import subprocess as _ssp

_STUDIO_TESTS = os.path.dirname(os.path.abspath(__file__))
_STUDIO_NO_LUNE = "skip: lune not installed"


def _studio_lune(main, **files):
    """Run `main` under Lune beside the doubles and `files` (name -> Luau). None when Lune is absent."""
    if not _ssh.which("lune"):
        if os.environ.get("CI"):
            raise AssertionError("lune is required in CI (scripts/install_ci_tools.py lune)")
        return None
    with tempdir() as d:
        _ssh.copy(os.path.join(_STUDIO_TESTS, "lune", "mock_world.luau"), d)
        for name, text in dict(files, main=main).items():
            with open(os.path.join(d, name + ".luau"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        done = _ssp.run(["lune", "run", "main"], cwd=d, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


_STUDIO_WORLD = """--!nocheck
local W = require("./mock_world")
local V, CF, V2, workspace = W.Vector3, W.CFrame, W.Vector2, W.workspace
local function part(name, size, cf, props, parent)
    local p = W.new("Part", { Name = name, Size = size, CFrame = cf, Parent = parent or workspace })
    for k, v in props or {} do p[k] = v end
    return p
end
"""


def _studio_scene(main, *names, **renamed):
    """`main` in the box world; each probe name (or alias=(name, sets)) is there as a file for W.load."""
    from rbforge import probes
    files = {n.replace("-", "_"): probes.render(n)["code"] for n in names}
    for alias, (name, sets) in renamed.items():
        files[alias] = probes.render(name, sets)["code"]
    return _studio_lune(_STUDIO_WORLD + main, **files)


def _studio_cli(*argv):
    """(exit code, parsed JSON or text) of one CLI run in this process."""
    import rbforge_cli
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = rbforge_cli.main(list(argv))
    try:
        return code, json.loads(said.getvalue())
    except ValueError:
        return code, said.getvalue()


# ------------------------------------------------------------------ the session's own limits

@contextlib.contextmanager
def _studio_schema(change=None):
    """contract.cache_path pointed at a schema cache that accepts the forge's calls (`change` edits it)."""
    from rbforge import contract
    with tempdir() as d:
        path, old = _tool_cache(d, change), contract.cache_path
        contract.cache_path = lambda: path
        try:
            yield path
        finally:
            contract.cache_path = old


@contextlib.contextmanager
def _studio_luau_arguments():
    """The arguments of every execute_luau call a real Session sends to a stand-in StudioMCP."""
    from rbforge import live
    seen = []
    with tempdir() as d, _isolated_home():
        fake, orig, call = _fake_mcp_with_late_studio(d, 0), live.studio_mod.mcp_command, live.Session.call
        live.studio_mod.mcp_command = lambda: [sys.executable, fake]
        live.Session.call = lambda self, tool, args: seen.append((self.timeout, args)) or "ok"
        try:
            yield seen
        finally:
            live.studio_mod.mcp_command, live.Session.call = orig, call


@check("studio: a call's code is stopped by Studio before the forge stops waiting; an older schema gets no limit")
def _():
    from rbforge import contract, live
    with tempdir() as d:
        build = os.path.join(d, "build.luau")
        open(build, "w").write("return 1\n")
        with _studio_luau_arguments() as seen:
            with _studio_schema():
                live.run_file(build)
                live.run_file(build, timeout=900)
                with live.Session(timeout=45) as s:
                    s.luau("return 1")
                for wait, args in seen:
                    assert args["timeout"] < wait, (wait, args)
                assert [args["timeout"] for _w, args in seen] == [300, 900, 30], seen
                try:
                    live.run_file(build, timeout=901)
                    raise AssertionError("a limit Studio refuses was accepted")
                except err_mod.ForgeError as exc:
                    assert exc.code == "RBF-ARG-002" and "--shared" in (exc.hint or ""), exc
            del seen[:]
            with _studio_schema(lambda s: s["execute_luau"]["properties"].pop("timeout")) as path:
                live.run_file(build)
                assert "timeout" not in seen[0][1], seen
                assert contract.status(path)["status"] in ("ok", "drift")
    # An argument Studio may lack is no drift when absent, and Studio may start to require it.
    with tempdir() as d:
        def older(s):
            del s["execute_luau"]["properties"]["timeout"]
            s["execute_luau"]["required"] = ["code"]
        assert contract.status(_tool_cache(d, older))["drift"] == []
        assert contract.status(_tool_cache(d, lambda s: s["execute_luau"].update(required=["timeout"])))["drift"] == []


@check("studio: exec passes its limit on, refuses a senseless one, and keeps 60 s for --shared")
def _():
    from rbforge import live
    ran = []
    orig = live.run_file, live.run_shared
    live.run_file = lambda path, dm="Edit", studio=None, timeout=None: ran.append(("file", timeout)) or "x"
    live.run_shared = lambda path, dm="Server", studio=None, timeout=None: ran.append(("shared", timeout)) or "x"
    try:
        for argv in (["exec", "a.luau"], ["exec", "a.luau", "--timeout", "700"], ["exec", "a.luau", "--shared"],
                     ["exec", "a.luau", "--shared", "--timeout", "1200"]):
            assert _studio_cli(*argv)[0] == 0, argv
        assert ran == [("file", 300), ("file", 700), ("shared", 60), ("shared", 1200)], ran
        code, out = _studio_cli("exec", "a.luau", "--timeout", "0")
        assert code == 2 and out["error"]["code"] == "RBF-ARG-002", out
    finally:
        live.run_file, live.run_shared = orig


# ------------------------------------------------------------------ hosted runs

def _studio_answers(answers, sent):
    """A Play session double: `answers` are popped per execute_luau call (an exception is raised)."""
    base = _fake_session("", _PLAY_STATE)

    class S(base):
        def luau(self, code, dm="Edit"):
            sent.append(code)
            nxt = answers.pop(0) if answers else "OK"
            if isinstance(nxt, Exception):
                raise nxt
            return nxt
    return S


@check("studio: a run longer than one call may last is many short ones, and its Script is always destroyed")
def _():
    from rbforge import live
    with tempdir() as d:
        test = _reporting_test(d)
        lost = err_mod.ForgeError("RBF-MCP-003", "no response")
        for answers, want in ((["STARTED", "WAIT", "WAIT", "DONE PASS all"], "PASS all"),
                              (["STARTED", "WAIT", "GONE"], "TIMEOUT"),
                              (["Script:3: no such service"], "Script:3"),
                              (["STARTED", "WAIT", lost], None)):
            sent = []
            with _swap_session(_studio_answers(list(answers), sent)):
                try:
                    got = live.server_test(test, "Attr", timeout=600)
                    assert want and got["result"].startswith(want), (answers, got)
                    assert got["passed"] is want.startswith("PASS"), got
                except err_mod.ForgeError as exc:
                    assert want is None and exc is lost, exc
            assert len(sent) == len(answers) + 1 and ":Destroy()" in sent[-1], (answers, sent[-1])
            waits = [int(n) for code in sent for n in _sre.findall(r"os\.clock\(\) - t0 < (\d+)", code)]
            assert all(n <= live.POLL_SECONDS for n in waits), waits
        # Short runs stay one call, and `keep` leaves the Script alone in both forms.
        for timeout, calls, answers in ((60, 1, ["PASS a"]), (600, 2, ["STARTED", "DONE PASS a"])):
            sent = []
            with _swap_session(_studio_answers(answers, sent)):
                assert live.server_test(test, "Attr", timeout=timeout, keep=True)["passed"]
            assert len(sent) == calls and not any(":Destroy()" in code for code in sent), sent


@check("studio: the polled run's Luau starts one tagged Script, reads its result and removes it")
def _():
    from rbforge import live
    with tempdir() as d:
        sent = []
        with _swap_session(_studio_answers(["READY", "STARTED", "WAIT", "DONE PASS"], sent)):
            live.server_test(_reporting_test(d), "Attr", timeout=600, ready="workspace.Boot=ok")
    ready, start, poll, _again, destroy = sent
    out = _studio_lune(_STUDIO_WORLD + """
local host = W.service("ServerScriptService")
workspace:SetAttribute("Attr", "PASS from the run before")
W.waited = function() if W.clock > 5 then workspace:SetAttribute("Boot", "ok") end end
print("ready", W.load("ready"), workspace:GetAttribute("Attr"))
print("start", W.load("start"), #host:GetChildren())
W.new("Script", { Name = "RbforgeServerTest", Parent = host }) -- another run's Script
print("wait", W.load("poll"))
local started = host:GetChildren()[1]
W.waited = function() started:SetAttribute("Attr", "PASS 3 checks") end
print("done", W.load("poll"))
print("destroy", W.load("destroy"), #host:GetChildren(), started.Parent)
print("gone", W.load("poll"))
""", ready=ready, start=start, poll=poll, destroy=destroy)
    if out is None:
        return _STUDIO_NO_LUNE
    assert out.splitlines() == ["ready READY nil", "start STARTED 1", "wait WAIT", "done DONE PASS 3 checks",
                                "destroy OK 1 nil", "gone GONE"], out


@check("studio: exec --shared writes a returned table out: nesting, keys, cycles, instances, all return values")
def _():
    from rbforge import live

    def shared(body):
        return _studio_lune(
            "local typeof = function(v)\n"
            "  return if type(v) == 'table' and rawget(v, 'inst') then 'Instance' else typeof(v)\nend\n"
            "local script = { SetAttribute = function(_, _, v) print(v) end }\n" + live._shared_source(body))
    out = shared("""
local door = { inst = true, ClassName = "Part", GetFullName = function() return "Workspace.Door" end }
local profile = { Coins = 250, Name = "A b", Items = { "Sword", "Bow" }, [door] = true, Empty = {} }
profile.Self = profile
return profile, 7""")
    if out is None:
        return _STUDIO_NO_LUNE
    assert "table: 0x" not in out and out.startswith("OK {") and out.rstrip().endswith("7"), out
    for part in ("Coins = 250", 'Name = "A b"', '"Sword"', '"Bow"', "[Workspace.Door (Part)] = true", "Empty = {}",
                 "Self = <a table it is inside of>"):
        assert part in out, (part, out)
    assert "third" in shared("return { 'first', nil, 'third' }"), "an entry after a hole was dropped"
    long = shared("local t = {} for i = 1, 3000 do t[i] = i end return t")
    assert "2000,\n" in long and "... 1000 more" in long and "2001" not in long, long[-200:]
    assert shared("return 'a\\nb'") == "OK a\nb\n" and shared("return") == "OK nil\n"
    assert shared("error('no profile')").startswith("ERR ") and "no profile" in shared("error('no profile')")


# ------------------------------------------------------------------ probes: where they run

@check("studio: a probe during Play reads the running game and says where it ran")
def _():
    from rbforge import live
    both, unknown = _PLAY_STATE.replace("Client, Server", "Edit, Client, Server"), "Studio is thinking"

    def run(name, state, dm=None):
        asked = []

        class S(_fake_session("text", state)):
            def luau(self, code, dm="Edit"):
                asked.append(dm)
                return "said by " + dm
        with _swap_session(S):
            out = live.run_probe(name, None, dm)
        assert out["datamodel"] == ", ".join(asked), out
        return asked, out
    for name, state, dm, want in (
            ("console", both, None, ["Server", "Client"]), ("perf", both, None, ["Client"]),
            ("player-state", _PLAY_STATE, None, ["Client"]), ("box-scan", both, None, ["Server"]),
            ("console", _EDIT_STATE, None, ["Edit"]), ("console", both, "Edit", ["Edit"]),
            ("console", unknown, None, ["Edit"]), ("save-check", both, None, ["Edit"])):
        asked, out = run(name, state, dm)
        assert asked == want, (name, state, dm, asked)
        assert out["playing"] is (None if state is unknown else state != _EDIT_STATE), out
    text = run("console", both)[1]["output"]
    assert "said by Server" in text and "said by Client" in text and text.index("== Server") < text.index("== Client")
    for name, state, dm, code in (("ui-audit", _EDIT_STATE, None, "RBF-PLAY-001"),
                                  ("save-check", _PLAY_STATE, None, "RBF-PLAY-002")):
        try:
            run(name, state, dm)
            raise AssertionError("%s ran without its datamodel" % name)
        except err_mod.ForgeError as exc:
            assert exc.code == code and "start_stop_play" in exc.hint, exc
    said = io.StringIO()
    with _swap_session(_fake_session("text", both)), contextlib.redirect_stderr(said):
        assert _studio_cli("probe", "perf", "--run") == (0, "text\n")
    assert "Client" in said.getvalue() and "--dm" in said.getvalue(), said.getvalue()


# ------------------------------------------------------------------ save

@check("save: only an answer that says the place was written counts as saved")
def _():
    from rbforge import live

    def save(reply):
        class S(_save_session(_EDIT_STATE, "save-check:\nsafe to save_place: yes")[0]):
            def call(self, tool, args):
                return reply if tool == "save_place" else _EDIT_STATE
        with _swap_session(S):
            return _studio_cli("save")
    for status, notes in (("Saved", True), ("Saved", False), ("NotNeeded", True)):
        code, out = save(json.dumps({"status": status, "notesSaved": notes}))
        assert code == 0 and out["saved"]["status"] == status, out
    for status in ("Failed", "Busy", "NeedsUserAction"):
        code, out = save(json.dumps({"status": status, "message": "why it did not"}))
        assert code == 5 and out["ok"] is False and out["error"]["code"] == "RBF-SAVE-004", out
        assert status in out["error"]["message"] and "why it did not" in out["error"]["message"], out
        assert out["error"]["hint"], out
    for reply in ("", "Place saved, probably", '{"status": "Queued"}', "[1]"):
        code, out = save(reply)
        assert code == 5 and out["error"]["code"] == "RBF-SAVE-005", (reply, out)
    assert live.save_place.__doc__


@check("save: a piece the hide probe holds or a half-done rebuild blocks the save; restore loses nothing")
def _():
    out = _studio_scene("""
W.service("ServerStorage")
W.service("ReplicatedStorage")
local town = W.new("Folder", { Name = "Town", Parent = workspace })
part("Wall", V.new(1, 1, 1), CF.new(), nil, W.new("Model", { Name = "House", Parent = town }))
part("Lamp", V.new(1, 1, 1), CF.new())
local store = W.service("ServerStorage")
print(W.load("clean"))
W.load("hide_house") W.load("hide_lamp")
print(W.load("save_check"))
town:Destroy() -- the area is rebuilt while the piece is out
W.new("Folder", { Name = "Town", Parent = workspace })
print(W.load("restore"))
print("lamp home", workspace:FindFirstChild("Lamp") ~= nil, "house kept", #store.ProbeHidden.House:GetDescendants())
print(W.load("save_check"))
-- the link itself is gone: nothing says where the piece belongs
store.ProbeHidden.House.Origin:Destroy()
print(W.load("restore"))
print("still kept", store.ProbeHidden.House.House.Name)
store.ProbeHidden.House.House.Parent = workspace.Town
print(W.load("restore"), store:FindFirstChild("ProbeHidden"))
W.new("Folder", { Name = "DevRebuild", Parent = store })
print(W.load("save_check"))
""", "save-check", "restore", clean=("save-check", None), hide_house=("hide", {"target": "workspace.Town.House"}),
                    hide_lamp=("hide", {"target": "workspace.Lamp"}))
    if out is None:
        return _STUDIO_NO_LUNE
    from rbforge import live
    verdicts = live.SAVE_CHECK_LINE.findall(out)
    assert [v[0] for v in verdicts] == ["yes", "no", "no", "no"], out
    assert "2 hidden instance" in verdicts[1][1] and "restore" in verdicts[1][1], verdicts
    assert "test attribute" not in verdicts[1][1] and "DevRebuild" in verdicts[3][1], verdicts
    assert _sre.search(r"^  ServerStorage\.ProbeHidden\.House\.House ", out, _sre.M), out  # `rbforge save` lists it
    assert "restored 1 instance(s)\nKEPT House" in out and "lamp home true house kept 3" in out, out
    assert "still kept House" in out and "restored 0 instance(s) nil" in out, out


# ------------------------------------------------------------------ push: which file is which instance

# A place with everything the mapping has to get right. The table is what `rojo build` (7.8.1) makes of it, with
# one difference: where Rojo sets the RunContext to Legacy the table says None, because push leaves it alone.
_ROJO_FILES = {
    "default.project.json": json.dumps({
        "name": "game", "emitLegacyScripts": False,
        "globIgnorePaths": ["**/*.spec.luau", "src/shared/{old,wip}/**"],
        "tree": {"$className": "DataModel",
                 "ReplicatedStorage": {"Shared": {"$path": "src/shared"}, "Packages": {"$path": "Packages"},
                                       "Again": {"$path": "src/shared/A.luau"}},
                 "ServerScriptService": {"$path": "src/server"},
                 "StarterPlayer": {"StarterPlayerScripts": {"$path": "src/client"}}}}),
    "src/shared/A.luau": "return 1\n",
    "src/shared/A.spec.luau": "return 1\n",
    "src/shared/old/B.luau": "return 1\n",
    "src/shared/Shop/init.luau": "return 1\n",
    "src/shared/Shop/Prices.luau": "return 1\n",
    "src/shared/Set/init.meta.json": '{"className": "Configuration"}',
    "src/shared/Set/C.luau": "return 1\n",
    "src/server/Main.server.luau": "print(1)\n",
    "src/server/Tool.plugin.luau": "print(1)\n",
    "src/server/Meta.server.luau": "print(1)\n",
    "src/server/Meta.meta.json": '{"properties": {"RunContext": "Client"}}',
    "src/client/Hud/init.client.luau": "print(1)\n",
    # A project that points at a folder with its own project file: the inner one decides about its scripts.
    "src/server/Boot/default.project.json": '{"name": "Boot", "tree": {"$path": "../../../libs/boot"}}',
    "libs/boot/default.project.json": '{"name": "inner", "emitLegacyScripts": false, "tree": {"$path": "lib"}}',
    "libs/boot/lib/init.server.luau": "print(1)\n",
    "Packages/Promise.lua": "return require(script.Parent._Index['evaera_promise@4.0.0'].promise)\n",
    # Rojo reads comments and trailing commas, and packages ship them.
    "Packages/_Index/evaera_promise@4.0.0/promise/default.project.json":
        '{\n  // see "https://example.com/a,}"\n  "name": "promise", /* the lib */\n  "tree": {"$path": "lib",},\n}\n',
    "Packages/_Index/evaera_promise@4.0.0/promise/lib/init.lua": "return 1\n",
    "Packages/_Index/evaera_promise@4.0.0/promise/lib/boot.server.luau": "print(1)\n",
}
_ROJO_INDEX = ("ReplicatedStorage", "Packages", "_Index", "evaera_promise@4.0.0")
_ROJO_LIB = "Packages/_Index/evaera_promise@4.0.0/promise/lib/"
_ROJO_TABLE = {
    "src/shared/A.luau": [(("ReplicatedStorage",), "Again", "ModuleScript", None),
                          (("ReplicatedStorage", "Shared"), "A", "ModuleScript", None)],
    "src/shared/Shop/init.luau": [(("ReplicatedStorage", "Shared"), "Shop", "ModuleScript", None)],
    "src/shared/Shop/Prices.luau": [(("ReplicatedStorage", "Shared", "Shop"), "Prices", "ModuleScript", None)],
    "src/shared/Set/C.luau": [(("ReplicatedStorage", "Shared", "Set"), "C", "ModuleScript", None)],
    "src/server/Main.server.luau": [(("ServerScriptService",), "Main", "Script", "Server")],
    "src/server/Tool.plugin.luau": [(("ServerScriptService",), "Tool", "Script", "Plugin")],
    "src/server/Meta.server.luau": [(("ServerScriptService",), "Meta", "Script", "Client")],
    "libs/boot/lib/init.server.luau": [(("ServerScriptService",), "Boot", "Script", "Server")],
    "src/client/Hud/init.client.luau": [(("StarterPlayer", "StarterPlayerScripts"), "Hud", "Script", "Client")],
    "Packages/Promise.lua": [(("ReplicatedStorage", "Packages"), "Promise", "ModuleScript", None)],
    # A nested project does not inherit emitLegacyScripts: its .server file is a plain Script again.
    _ROJO_LIB + "init.lua": [(_ROJO_INDEX, "promise", "ModuleScript", None)],
    _ROJO_LIB + "boot.server.luau": [(_ROJO_INDEX + ("promise",), "boot", "Script", None)],
}


def _studio_tree(root, files):
    for rel, text in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


@check("push: files map as Rojo maps them: packages, nested projects, ignores, script kinds; with and without rojo")
def _():
    from rbforge import live, rojo_tree
    with tempdir() as d:
        _studio_tree(d, _ROJO_FILES)
        project = os.path.join(d, "default.project.json")

        def table(tree):
            return {tree.spelled[key].replace("\\", "/")[len(d) + 1:]: [tuple(to) for to in found]
                    for key, found in tree.targets.items()}
        walked = rojo_tree.read(project, use_rojo=False)
        assert table(walked) == _ROJO_TABLE, table(walked)
        assert walked.classes == {_ROJO_INDEX + ("promise",): "ModuleScript",
                                  ("ReplicatedStorage", "Shared", "Shop"): "ModuleScript",
                                  ("ReplicatedStorage", "Shared", "Set"): "Configuration",
                                  ("StarterPlayer", "StarterPlayerScripts"): "StarterPlayerScripts"}, walked.classes
        if _ssh.which("rojo"):
            asked = rojo_tree.read(project)
            assert asked.source == "rojo sourcemap", asked.source
            assert table(asked) == _ROJO_TABLE and asked.classes == walked.classes, (table(asked), asked.classes)
        # The wrong-place guard reads the same dialect; it used to switch itself off on a comment.
        _studio_tree(d, {"guard.project.json":
                         '{ // only here\n "servePlaceIds": [42,], "tree": {"$className": "DataModel"}}'})
        assert live._project_place_ids(os.path.join(d, "guard.project.json")) == [42]
        # A library project has no place to push to.
        _studio_tree(d, {"lib.project.json": '{"name": "lib", "tree": {"$path": "src/shared"}}'})
        for use_rojo in (True, False):
            try:
                rojo_tree.read(os.path.join(d, "lib.project.json"), use_rojo)
                raise AssertionError("a model project was taken for a place")
            except err_mod.ForgeError as exc:
                assert exc.code == "RBF-ARG-002" and "--project" in exc.hint, exc
    for glob, hits, misses in (("**/*.spec.luau", ["a.spec.luau", "x/y/a.spec.luau"], ["a.luau"]),
                               ("src/*.luau", ["src/a.luau", "src/deep/a.luau"], ["a.luau"]),
                               ("x/**", ["x/a", "x/a/b"], ["x", "ax/b"]), ("[!a]?.lua", ["bc.lua"], ["ac.lua", "b.lua"]),
                               ("{a,b.c}/z", ["a/z", "b.c/z"], ["bxc/z", "a,b.c/z"]), ("a[", [], ["a"])):
        rx = rojo_tree.glob_regex(glob)
        assert all(rx.match(h) for h in hits) and not any(rx.match(m) for m in misses), glob


def _studio_pushed(setup, files, paths=("ALL",), force=False, project=None):
    """Push `files` and run every script the forge sent, in order, on the datamodel double.

    Returns (replies, {dotted path: "Class RunContext source"}, push report)."""
    from rbforge import live
    sent = []

    class S(_fake_session("", _EDIT_STATE)):
        def luau(self, code, dm="Edit"):
            sent.append(code)
            return "UNVERIFIED"
    with tempdir() as d, _isolated_home(), _swap_session(S):
        _studio_tree(d, files)
        proj = os.path.join(d, "default.project.json")
        if project:
            with open(proj, "w") as fh:
                json.dump(project, fh)
        report = live.push([p if p == "ALL" else os.path.join(d, p) for p in paths], proj, force=force)
    with open(os.path.join(_STUDIO_TESTS, "lune", "mock_datamodel.luau"), encoding="utf-8") as fh:
        prelude = fh.read()
    main = [prelude, setup, "local replies, place = {}, {}"]
    main += ["table.insert(replies, (function()\n%s\nend)())" % code for code in sent]
    main.append("""
local function walk(at, path)
    for _, child in at:GetChildren() do
        local here = if path == "" then child.Name else path .. "/" .. child.Name
        local run = if child.ClassName == "Script" then tostring(child.RunContext) else ""
        place[here] = child.ClassName .. "|" .. run .. "|" .. (child.Source or "")
        walk(child, here)
    end
end
walk(game, "")
print(game:GetService("HttpService"):JSONEncode({ replies = replies, place = place }))""")
    out = _studio_lune("\n".join(main))
    if out is None:
        return None
    got = json.loads(out.strip().splitlines()[-1])
    return got["replies"], got["place"], report


@check("push: a Wally package, a script with a run context and a folder script all land where Rojo puts them")
def _():
    got = _studio_pushed("""
local scripts = Instance.new("StarterPlayerScripts") scripts.Parent = game:GetService("StarterPlayer")
""", _ROJO_FILES)
    if got is None:
        return _STUDIO_NO_LUNE
    replies, place, report = got
    assert all(r.startswith("SYNCED ") for r in replies) and len(replies) == 13, replies
    for path, want in (("ReplicatedStorage/Packages/_Index/evaera_promise@4.0.0/promise", "ModuleScript||return 1\n"),
                       ("ReplicatedStorage/Shared/Shop/Prices", "ModuleScript||return 1\n"),
                       ("ReplicatedStorage/Shared/Set", "Configuration||"),
                       ("ServerScriptService/Main", "Script|Enum.RunContext.Server|print(1)\n"),
                       ("ServerScriptService/Meta", "Script|Enum.RunContext.Client|print(1)\n"),
                       ("StarterPlayer/StarterPlayerScripts/Hud", "Script|Enum.RunContext.Client|print(1)\n")):
        assert place.get(path) == want, (path, place.get(path), sorted(place))
    assert not any("evaera_promise@4" in p and "4.0.0" not in p for p in place), sorted(place)
    assert report["mapped_by"], report


@check("push: a Folder that became init.luau keeps its children; a failed write puts all of it back and says why")
def _():
    setup = """
local shop = Instance.new("Folder") shop.Name = "Shop" shop.Parent = game:GetService("ReplicatedStorage")
local kid = Instance.new("ModuleScript") kid.Name = "Prices" kid.Source = "return 5" kid.Parent = shop
local art = Instance.new("Folder") art.Name = "Art" art.Parent = shop
"""
    project = {"name": "g", "tree": {"$className": "DataModel", "ReplicatedStorage": {"$path": "src"}}}
    got = _studio_pushed(setup, {"src/Shop/init.luau": "return 2\n"}, project=project)
    if got is None:
        return _STUDIO_NO_LUNE
    from rbforge import live
    replies, place, _report = got
    word, _stamp, meta = live._parse_reply(replies[0])
    assert word == "SYNCED" and meta["moved"] == 2 and meta["backup"], replies
    assert place["ReplicatedStorage/Shop"] == "ModuleScript||return 2\n", place
    assert place["ReplicatedStorage/Shop/Prices"] == "ModuleScript||return 5", place
    assert "ReplicatedStorage/Shop/Art" in place, place
    assert place["ServerStorage/rbforge_backups/" + meta["backup"]] == "Folder||", place
    # The folder's own script goes first, whatever order was asked for; without it the child waits for it.
    both = {"src/Shop/init.luau": "return 2\n", "src/Shop/Prices.luau": "return 6\n"}
    replies, place, _report = _studio_pushed("", both, ("src/Shop/Prices.luau", "src/Shop/init.luau"), project=project)
    assert [r.split()[0] for r in replies] == ["SYNCED", "SYNCED"], replies
    assert place["ReplicatedStorage/Shop"].startswith("ModuleScript") and place["ReplicatedStorage/Shop/Prices"], place
    replies, place, _report = _studio_pushed("", both, ("src/Shop/Prices.luau",), project=project)
    assert replies[0].startswith("HIERARCHY") and "init file" in replies[0], replies
    assert "ReplicatedStorage/Shop" not in place, place
    # Studio refuses a Source of 200000 characters: the reply carries the engine's words, the place is as before.
    replies, place, _report = _studio_pushed(setup, {"src/Shop/init.luau": "-" * 200000}, project=project)
    assert replies[0].startswith("ROLLED_BACK write failed") and "200000" in replies[0], replies
    assert place["ReplicatedStorage/Shop"] == "Folder||" and "ReplicatedStorage/Shop/Prices" in place, place


@check("push: a run context that was changed comes back when the write fails; no other project touches it")
def _():
    setup = """
local main = Instance.new("Script") main.Name = "Main" main.Source = "old" main.RunContext = Enum.RunContext.Legacy
main.Parent = game:GetService("ServerScriptService")
"""
    for legacy, text, want in ((False, "new\n", "Script|Enum.RunContext.Server|new\n"),
                               (False, "-" * 200000, "Script|Enum.RunContext.Legacy|old"),
                               (True, "new\n", "Script|Enum.RunContext.Legacy|new\n")):
        got = _studio_pushed(setup, {"src/Main.server.luau": text}, project={
            "name": "g", "emitLegacyScripts": legacy,
            "tree": {"$className": "DataModel", "ServerScriptService": {"$path": "src"}}})
        if got is None:
            return _STUDIO_NO_LUNE
        assert got[1]["ServerScriptService/Main"] == want, (legacy, got[0], got[1]["ServerScriptService/Main"])


@check("push: every row that did not land says why")
def _():
    from rbforge import live
    project = {"ServerScriptService": {"$path": "src"}}
    for reply, state in (("ROLLED_BACK write failed: Source is too long", "rolled_back"),
                         ("MISMATCH 3:4", "mismatch"), ("Something else", "unverified"), ("", "unverified"),
                         ("HIERARCHY Workspace.A is Model", "hierarchy")):
        with tempdir() as d, _isolated_home(), _swap_session(_fake_session(reply, _EDIT_STATE)):
            row = live.push(["ALL"], _live_project(d, project, {"src/A.luau": "return 1\n"}))["results"][0]
        assert row["state"] == state and row["why"] and reply in row["why"], (reply, row)


# ------------------------------------------------------------------ probes that judge a built world

@check("probes: world-audit gives the same leads with and without trigger volumes around the pieces")
def _():
    out = _studio_scene("""
local world = W.new("Folder", { Name = "World", Parent = workspace })
part("Ground", V.new(400, 2, 400), CF.new(0, -1, 0), nil, world)
for i = 1, 4 do part("Crate" .. i, V.new(4, 4, 4), CF.new(i * 12 - 36, 2, 0), nil, world) end
part("FloatingLamp", V.new(2, 2, 2), CF.new(0, 25, 20), nil, world)
local ghost = { Transparency = 1, CanCollide = false }
print(W.load("world_audit"))
part("TownZone", V.new(120, 40, 120), CF.new(0, 21, 0), ghost, world)
part("UnderTheLamp", V.new(6, 1, 6), CF.new(0, 23, 20), ghost, world)
print(W.load("world_audit"))
part("InvisibleFloor", V.new(6, 1, 6), CF.new(0, 23, 20), { Transparency = 1 }, world)
print(W.load("world_audit"))
""", "world-audit")
    if out is None:
        return _STUDIO_NO_LUNE
    plain, zoned, held = out.split("WORLD-AUDIT")[1:]
    for report in (plain, zoned):
        assert report.startswith(" 1 leads") and "FloatingLamp" in report and "INSIDE" not in report, out
        assert "24.0 studs above" in report, report
    assert held.startswith(" clean"), held  # an invisible part that collides does hold things up


@check("probes: walk-sweep takes the slope off a step, looks through water, and still finds ledges")
def _():
    out = _studio_scene("""
for _, degrees in { 30, 45, 60 } do
    W.clear()
    part("Hill", V.new(400, 2, 400), CF.Angles(0, 0, math.rad(degrees)))
    print("HILL", W.load("walk"))
end
W.clear()
for i = 0, 20 do part("Terrace", V.new(8, 100, 200), CF.new(-80 + i * 8, i * 3 - 50, 0)) end
print("TERRACES", W.load("walk"))
W.clear()
part("Bed", V.new(200, 2, 200), CF.new(0, -41, 0))
part("Island", V.new(16, 40, 16), CF.new(0, -20, 0))
part("Lake", V.new(200, 38, 200), CF.new(0, -21, 0), { Water = true, CanCollide = false })
print("LAKE", W.load("walk"))
""", walk=("walk-sweep", {"size": "Vector3.new(64,0,64)"}))
    if out is None:
        return _STUDIO_NO_LUNE
    parts = out.split("WALK-SWEEP")
    for hill in parts[1:4]:
        assert "STEPS" not in hill and "STEEP" not in hill and "0 under water" in hill, hill
    assert _sre.search(r"STEPS 2-8 studs \(\d+ edges\)", parts[4]) and "up to 3.0 studs" in parts[4], parts[4]
    lake = parts[5]
    assert "289 with ground (100%), 264 under water" in lake and "walls/cliffs over 8 studs: 20 edges" in lake, lake


@check("probes: wall-sweep judges a part as it stands: turned walls yes, lying floors and roofs no")
def _():
    out = _studio_scene("""
local R = math.rad
part("Ground", V.new(400, 2, 400), CF.new(0, -1, 0))
part("FloorTurnedFlat", V.new(20, 20, 1), CF.new(0, 14, 0) * CF.Angles(R(90), 0, 0))
part("GhostThinY", V.new(20, 1, 12), CF.new(-40, 6, 0) * CF.Angles(R(90), 0, 0), { CanCollide = false })
part("GhostUpright", V.new(20, 12, 1), CF.new(-40, 6, 40), { CanCollide = false })
part("SolidWall", V.new(1, 12, 20), CF.new(80, 6, 0) * CF.Angles(0, 0, R(90)) * CF.Angles(R(90), 0, 0))
for i, degrees in { 25, 45, 65 } do
    part("Roof" .. degrees, V.new(30, 1, 24), CF.new(-140 + i * 45, 40, -80) * CF.Angles(0, 0, R(degrees)))
end
print(W.load("wall_sweep"))
""", "wall-sweep")
    if out is None:
        return _STUDIO_NO_LUNE
    assert "2 walk-through" in out and "3 leaning not judged" in out, out
    assert sorted(_sre.findall(r"Workspace\.(\w+) \d+ sq studs", out)) == ["GhostThinY", "GhostUpright"], out


@check("probes: box-scan tests the turned box, says why a query misses a part, and measures the terrain")
def _():
    out = _studio_scene("""
part("TurnedBeam", V.new(60, 2, 2), CF.new(24, 10, 24) * CF.Angles(0, math.rad(45), 0)) -- its box corner only
part("Crossing", V.new(60, 2, 2), CF.new(0, 10, 0) * CF.Angles(0, math.rad(45), 0))
part("Trigger", V.new(4, 4, 4), CF.new(4, 10, 0), { CanCollide = false, CanQuery = false })
part("SolidNoQuery", V.new(4, 4, 4), CF.new(-4, 10, 0), { CanQuery = false })
part("Ghosts", V.new(4, 4, 4), CF.new(0, 14, 0), { CollisionGroup = "Ghost" })
W.apart = { "Default", "Ghost" }
print(W.load("box_scan"))
for x = -12, 8, 4 do for z = -12, 8, 4 do
    workspace.Terrain.Voxels[string.format("%d,0,%d", x, z)] = { W.Enum.Material.Grass, 1 }
    workspace.Terrain.Voxels[string.format("%d,4,%d", x, z)] = { W.Enum.Material.Water, 1 }
end end
print(W.load("box_scan"))
print(W.load("huge"))
""", "box-scan", huge=("box-scan", {"sx": "2000", "sy": "2000", "sz": "2000"}))
    if out is None:
        return _STUDIO_NO_LUNE
    first, second, huge = out.split(" part(s) touch the box")[1:]
    assert out.startswith("4 part(s)") and ", 2 of them left out" in first and "no terrain" in first, out
    assert "TurnedBeam" not in first and "Crossing" in first and "SolidNoQuery" in first, first
    reasons = dict(_sre.findall(r"Workspace\.(\w+) .*?transp=\S+(.*)", first))
    assert "CanQuery=false" in reasons["Trigger"] and "Ghost" in reasons["Ghosts"], reasons
    assert reasons["SolidNoQuery"] == reasons["Crossing"] == "", reasons
    # The box is 20 studs high from y = 0: one layer of 4 is solid, one is water.
    assert "terrain fills about 20.0% of it, water 20.0%" in second, second
    assert "terrain not checked" in huge, huge


@check("probes: a part that collides carries what rests on it, whatever its CanQuery says")
def _():
    here = os.path.join(os.path.dirname(_STUDIO_TESTS), "templates", "studio", "connectivity.luau")
    with open(here, encoding="utf-8") as fh:
        connectivity = fh.read()
    out = _studio_lune(_STUDIO_WORLD + """
local poi = W.new("Model", { Name = "POI_Name", Parent = workspace })
poi.PrimaryPart = part("Base", V.new(20, 1, 20), CF.new(0, 0, 0), nil, poi)
part("Wall", V.new(1, 10, 20), CF.new(0, 5.5, 0), { CanQuery = false }, poi)
part("Roof", V.new(20, 1, 20), CF.new(0, 11, 0), nil, poi)
part("Sign", V.new(4, 4, 1), CF.new(0, 40, 0), { CanQuery = false, CanCollide = false }, poi)
part("Lost", V.new(4, 4, 4), CF.new(0, 60, 0), nil, poi)
local r = W.load("connectivity")
print(r.checked, r.floating, r.sample[1])
""", connectivity=connectivity)
    if out is None:
        return _STUDIO_NO_LUNE
    assert out.startswith("4 1 ") and "Lost" in out, out


# ------------------------------------------------------------------ probes for UI, sound and quality

_STUDIO_SCREEN = """
local INSET = 58 -- AbsolutePosition starts below the top bar, the screen above it
workspace.CurrentCamera = { ViewportSize = V2.new(1280, 720) }
W.service("GuiService", { GetInsetArea = function(_, insets)
    assert(insets == W.Enum.ScreenInsets.None)
    return W.env.Rect.new(0, -INSET, 1280, 720 - INSET)
end })
local function gui(class, name, x, y, w, h, parent, props)
    local g = W.new(class, { Name = name, Visible = true, AbsolutePosition = V2.new(x, y), AbsoluteSize = V2.new(w, h),
        Text = "", TextSize = 14, TextScaled = false, TextTransparency = 0, Parent = parent })
    for k, v in props or {} do g[k] = v end
    return g
end
local function build(container)
    local hud = W.new("ScreenGui", { Name = "Hud", Enabled = true, ResetOnSpawn = false, Parent = container })
    gui("Frame", "FullScreen", 0, -INSET, 1280, 720, hud)
    gui("Frame", "Bleed", -40, -100, 1360, 800, hud)
    gui("TextButton", "HalfOff", 1240, 300, 200, 60, hud, { Text = "BUY" })
    local panel = gui("Frame", "SlidOut", 1300, 100, 300, 300, hud)
    gui("TextLabel", "OnPanel", 1310, 110, 80, 40, panel, { Text = "x" })
    gui("TextButton", "TopBarButton", 200, -50, 48, 44, hud, { Text = "=" })
    local list = gui("ScrollingFrame", "List", 100, 100, 200, 200, hud)
    gui("TextButton", "FarDown", 100, 2000, 200, 60, list, { Text = "row 40" })
    local shop = gui("Frame", "Shop", 200, 900, 600, 400, hud, { Visible = false })
    local page = gui("Frame", "Page", 200, 900, 600, 400, shop)
    gui("TextLabel", "Price", 210, 920, 80, 12, page, { Text = "10", TextSize = 9 })
    gui("TextButton", "Close", 700, 905, 30, 30, page, { Text = "X" })
end
"""


@check("probes: ui-audit and device-layout judge what is shown against the real screen, cut-off buttons included")
def _():
    out = _studio_scene(_STUDIO_SCREEN + """
local screenGui = W.new("Folder", { Name = "PlayerGui" })
W.service("Players").LocalPlayer = { PlayerGui = screenGui }
build(screenGui)
build(W.service("StarterGui"))
print(W.load("ui_audit"))
print("=====")
local phone = { Name = "Test Phone", DeviceId = "d", Width = 1280, Height = 720, DeviceForm = { Name = "Phone" } }
local stopped = 0
W.service("StudioDeviceSimulatorService", {
    GetDeviceListAsync = function() return { "d" } end, GetDeviceInfoAsync = function() return phone end,
    SetDeviceAsync = function() end, StopSimulationAsync = function() stopped += 1 end,
})
print(W.load("device_layout"))
W.service("GuiService").GetInsetArea = function() error("not on this build") end
print(W.load("device_layout"))
print("stopped", stopped)
""", "ui-audit", "device-layout")
    if out is None:
        return _STUDIO_NO_LUNE
    audit, layout = out.split("=====\n")
    assert "off-screen 1 | clipped 1" in audit and "small text 0" in audit, audit
    assert "OFFSCREEN Hud.SlidOut\n" in audit.replace("PlayerGui.", ""), audit
    assert _sre.search(r"CLIPPED \S*HalfOff loses 160 of 200 px across, 0 of 60 px down", audit), audit
    assert "3 element(s) in hidden containers not judged" in audit, audit
    assert "2 issue(s), 3 element(s) in hidden containers" in layout and "screen (0,-58)-(1280,662)" in layout, layout
    assert "OFF-SCREEN Hud.SlidOut" in layout and "CLIPPED Hud.HalfOff" in layout, layout
    assert "not judged (" in layout and "stopped 2" in layout, layout


@check("probes: ui-audit names a border that a clipping container cuts, and leaves the ones that fit alone")
def _():
    out = _studio_scene(_STUDIO_SCREEN + """
local E = W.Enum
local screenGui = W.new("Folder", { Name = "PlayerGui" })
W.service("Players").LocalPlayer = { PlayerGui = screenGui }
local hud = W.new("ScreenGui", { Name = "Hud", Enabled = true, ResetOnSpawn = false, Parent = screenGui })
local group = gui("CanvasGroup", "Fading", 100, 100, 200, 200, hud, { ClipsDescendants = false })
local list = gui("ScrollingFrame", "List", 400, 100, 200, 200, hud, { ClipsDescendants = true })
local plain = gui("Frame", "Plain", 700, 100, 200, 200, hud, { ClipsDescendants = false })
local function bordered(class, name, x, y, parent, where, props)
    local g = gui(class, name, x, y, 100, 40, parent, { ClipsDescendants = false })
    local s = W.new("UIStroke", { Enabled = true, Transparency = 0, Thickness = 2, BorderStrokePosition = where,
        ApplyStrokeMode = E.ApplyStrokeMode.Border, StrokeSizingMode = E.StrokeSizingMode.FixedSize,
        BorderOffset = { Scale = 0, Offset = 0 }, Parent = g })
    for k, v in props or {} do s[k] = v end
end
local P = E.BorderStrokePosition
bordered("Frame", "CutOuter", 100, 120, group, P.Outer)
bordered("TextButton", "CutCenter", 500, 150, list, P.Center)
bordered("Frame", "CutScaled", 101, 200, group, P.Outer, { StrokeSizingMode = E.StrokeSizingMode.ScaledSize, Thickness = 0.1 })
bordered("Frame", "FitsInner", 100, 170, group, P.Inner)
bordered("Frame", "FitsPadded", 110, 170, group, P.Outer)
bordered("Frame", "FitsHidden", 100, 220, group, P.Outer, { Transparency = 1 })
bordered("TextLabel", "FitsLetters", 100, 250, group, P.Outer, { ApplyStrokeMode = E.ApplyStrokeMode.Contextual })
bordered("Frame", "FitsScrolledOut", 420, 280, list, P.Outer)
bordered("Frame", "FitsNoClip", 700, 120, plain, P.Outer)
print(W.load("ui_audit"))
""", "ui-audit")
    if out is None:
        return _STUDIO_NO_LUNE
    found = sorted(_sre.findall(r"STROKECUT \S*?(\w+): its border reaches ([\d.]+) px out and (\w+) clips", out))
    assert found == [("CutCenter", "1.0", "List"), ("CutOuter", "2.0", "Fading"), ("CutScaled", "4.0", "Fading")], out
    assert "cut borders 3" in out, out


@check("probes: sound-audit finds ids written in scripts, counts what it cannot classify, never passes on nothing")
def _():
    from rbforge import probes
    config = ('return {\n  Click = "rbxassetid://11111", -- a sound\n  Icon = "rbxassetid://22222",\n'
              '  Step = "rbxassetid://33333",\n  Broken = "rbxassetid://44444",\n}')
    sounds = ('{ ["rbxassetid://11111"] = { after = 1, level = 9 }, ["rbxassetid://33333"] = { after = 1, level = 9 },'
              ' ["rbxassetid://55555"] = { at = "Sound", after = 1, level = 9 } }')

    def run(sounds, scripts, **sets):
        code = probes.render("sound-audit", sets)["code"]
        return _lune("SOUNDS = %s\nSCRIPTS = { %s }\nASSETS = { [11111] = 3, [22222] = 1, [33333] = 3 }\n%s\n"
                     "local function probe()\n%s\nend\nprint(probe())\nprint('lookups', LOOKUPS)\n"
                     % (sounds, ", ".join("[==[%s]==]" % s for s in scripts), _double("mock_sounds.luau"), code))
    out = run(sounds, [config, config])
    if out is None:
        return _STUDIO_NO_LUNE
    assert "3 sound ids" in out and "instances 1, in scripts 2, in extra 0" in out and "lookups 4" in out, out
    assert "1 id(s) in scripts not classified" in out and "22222" not in out, out
    capped = run(sounds, [config], lookups="1")  # the line that mentions a sound is asked about first
    assert "in scripts 1," in capped and "3 id(s) in scripts not classified" in capped and "lookups 1" in capped, capped
    empty = run("{}", ["return 1"])
    assert "NO SOUND IDS FOUND" in empty and "0 do NOT load" not in empty, empty


@check("probes: capture-quality can give the level back after Play stopped, and never guesses one")
def _():
    from rbforge import probes
    out = _studio_scene("""
local rendering = { QualityLevel = W.Enum.QualityLevel.Level07 }
W.env.settings = function() return { Rendering = rendering } end
local function newPlay() for name in workspace:GetAttributes() do workspace:SetAttribute(name, nil) end end
print(W.load("force"))
print("same play", W.load("back"), rendering.QualityLevel.Name)
W.load("force") newPlay()
print("next play", W.load("back"), rendering.QualityLevel.Name)
print("named", W.load("named"), rendering.QualityLevel.Name)
""", force=("capture-quality", {"level": "21"}), back=("capture-quality", {"level": "0"}),
                    named=("capture-quality", {"level": "0", "restore": '"Level07"'}))
    if out is None:
        return _STUDIO_NO_LUNE
    lines = out.splitlines()
    command = _sre.search(r"rbforge probe capture-quality --run (.*?) \|", lines[0]).group(1)
    sets = probes.parse_sets(_sre.findall(r"--set (?:'([^']*)'|(\S+))", command) and
                             [a or b for a, b in _sre.findall(r"--set (?:'([^']*)'|(\S+))", command)])
    assert sets == {"level": "0", "restore": '"Level07"'}, lines[0]
    assert lines[1].startswith("same play restored to") and lines[1].endswith("Level07"), out
    assert "nothing saved" in lines[2] and "restore=" in lines[2] and lines[2].endswith("Level21"), out
    assert lines[3].endswith("Level07"), out


@check("capture: a cloud place's window is found by its name, without the id the session list adds")
def _():
    from rbforge import capture
    asked = []
    S, _calls = _live_capture_session()
    with tempdir() as d:
        for name in ("Harbor (night) (placeId: 123456)", "demo.rbxl", None):
            S.studio_name = name
            capture.capture_views([{"name": "a", "position": [0.0, 1.0, 1.0], "look": [0.0, 0.0, 0.0]}], d,
                                  session_factory=S, front=True, forward=lambda hint: asked.append(hint) or {"ok": True},
                                  sleep=lambda s: None)
    assert asked == ["Harbor (night)", "demo.rbxl", None], asked

# Checks for the offline gate (check), the audit, the trap lint, the reviews, kits, the scaffold and the
# starter template. Runs inside tests/run_tests.py's namespace: `check`, `tempdir`, `_isolated_home`,
# `os`, `sys`, `json`, `shutil`, `tempfile`, `re` are already in scope.
import subprocess as _gate_sp
import time as _gate_time


def _gate_write(root, files):
    for rel, text in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


class _gate_fakes:
    """Patch check._run / check.shutil.which and RBFORGE_LUAU_DEFINITIONS for one block.

    `answers` maps a tool name to (code, output) or to a callable(argv) returning one; `present` is the
    set of tools `which` finds.
    """

    def __init__(self, root, present, answers=None):
        self.root, self.present, self.answers, self.calls = root, set(present), answers or {}, []

    def __enter__(self):
        from rbforge import check as check_mod
        self.mod = check_mod
        self.old = (check_mod._run, check_mod.shutil.which, os.environ.get("RBFORGE_LUAU_DEFINITIONS"))
        defs = os.path.join(self.root, "globalTypes.d.luau")
        with open(defs, "w") as fh:
            fh.write("--" + "x" * 2048)

        def run(argv, cwd, timeout=180):
            self.calls.append(list(argv))
            answer = self.answers.get(argv[0], (0, ""))
            return answer(argv) if callable(answer) else answer

        check_mod._run = run
        check_mod.shutil.which = lambda name: ("C:/fake/" + name) if name in self.present else None
        os.environ["RBFORGE_LUAU_DEFINITIONS"] = defs
        return self

    def __exit__(self, *exc):
        self.mod._run, self.mod.shutil.which, old_env = self.old
        if old_env is None:
            os.environ.pop("RBFORGE_LUAU_DEFINITIONS", None)
        else:
            os.environ["RBFORGE_LUAU_DEFINITIONS"] = old_env
        return False


def _gate_check(rung, cid):
    return [c for c in rung["checks"] if c["id"] == cid][0]


def _gate_git(root, *args):
    return _gate_sp.run(["git", "-C", root, "-c", "user.email=t@t", "-c", "user.name=t"] + list(args),
                        capture_output=True, text=True)


def _gate_need(tool):
    """None when `tool` is on PATH; a skip string outside CI; an assertion inside CI."""
    if shutil.which(tool):
        return None
    if os.environ.get("CI"):
        raise AssertionError("%s is required in CI (scripts/install_ci_tools.py %s)" % (tool, tool))
    return "skip: %s not installed" % tool


_GATE_UNKNOWN = "\n".join("src/m%d.luau(1,1): TypeError: Unknown require: unsupported path" % i for i in range(27))
_GATE_PROJECT = '{"name": "p", "tree": {"$className": "DataModel", "ReplicatedStorage": {"$path": "src"}}}'


@check("check: a project file with no rojo and no sourcemap skips the typecheck instead of failing it")
def _():
    with tempdir() as root:
        _gate_write(root, {"default.project.json": _GATE_PROJECT, "src/a.luau": "--!strict\nreturn 1\n"})
        with _gate_fakes(root, {"stylua", "selene", "luau-lsp"}, {"luau-lsp": (1, _GATE_UNKNOWN)}) as f:
            lsp = _gate_check(f.mod.rung_static(root), "luau-lsp")
        assert lsp["status"] == "skip" and "rojo is not installed" in lsp["detail"], lsp
        # a project file rojo cannot read: the project-map check owns that failure, no 27 false type errors
        _gate_write(root, {"default.project.json": "{ broken"})
        with _gate_fakes(root, {"stylua", "selene", "luau-lsp", "rojo"},
                         {"luau-lsp": (1, _GATE_UNKNOWN), "rojo": (1, "Failed to deserialize JSON")}) as f:
            lsp = _gate_check(f.mod.rung_static(root), "luau-lsp")
        assert lsp["status"] == "skip" and "project file is invalid" in lsp["detail"], lsp


@check("check: a stale sourcemap.json does not hide new modules - rojo regenerates one into a temp file")
def _():
    with tempdir() as root:
        stale = '{"name": "stale", "className": "DataModel", "children": []}'
        _gate_write(root, {"default.project.json": _GATE_PROJECT, "src/a.luau": "--!strict\nreturn 1\n",
                           "sourcemap.json": stale})

        def rojo(argv):
            with open(argv[argv.index("--output") + 1], "w") as fh:
                fh.write('{"name": "fresh", "className": "DataModel", "children": []}')
            return 0, ""

        with _gate_fakes(root, {"luau-lsp", "rojo"}, {"rojo": rojo}) as f:
            f.mod.rung_static(root)
        lsp = [a for a in f.calls if a[0] == "luau-lsp"][0]
        maps = [a.split("=", 1)[1] for a in lsp if a.startswith("--sourcemap=")]
        assert maps and os.path.basename(maps[0]) != "sourcemap.json", lsp
        assert not os.path.exists(maps[0]), "the generated sourcemap was left behind"
        assert open(os.path.join(root, "sourcemap.json")).read() == stale, "the project's own map was written"
        # without rojo the existing map is what there is
        with _gate_fakes(root, {"luau-lsp"}) as f:
            f.mod.rung_static(root)
        lsp = [a for a in f.calls if a[0] == "luau-lsp"][0]
        assert "--sourcemap=%s" % os.path.join(root, "sourcemap.json") in lsp, lsp


@check("check: project validation accepts what rojo 7.8.0 builds - optional $path, data files, a folder mapped twice")
def _():
    from rbforge import check as check_mod
    with tempdir() as root:
        _gate_write(root, {"src/a.luau": "return 1\n", "data/a.toml": "a = 1\n", "data/b.csv": "a,b\n",
                           "data/c.yml": "a: 1\n", "data/d.yaml": "a: 1\n", "data/e.md": "# x\n"})

        def status(tree):
            with open(os.path.join(root, "default.project.json"), "w") as fh:
                json.dump({"name": "p", "tree": tree}, fh)
            return _gate_check(check_mod.rung_structure(root), "project-map")

        ok = {"$className": "DataModel",
              "ReplicatedStorage": {"Pkgs": {"$path": {"optional": "Packages"}},
                                    "A": {"$path": "data/a.toml"}, "B": {"$path": "data/b.csv"},
                                    "C": {"$path": "data/c.yml"}, "D": {"$path": "data/d.yaml"},
                                    "Src": {"$path": "src"}},
              "ServerStorage": {"Again": {"$path": "src"}}}
        got = status(ok)
        assert got["status"] == "pass", got
        got = status({"$className": "DataModel", "ReplicatedStorage": {"Doc": {"$path": "data/e.md"}}})
        assert got["status"] == "fail" and "e.md" in got["detail"], got  # rojo refuses .md
        got = status({"$className": "DataModel", "ReplicatedStorage": {"X": {"$path": {"optional": 5}}}})
        assert got["status"] == "fail", got


@check("check: selene lints tests/ and other top-level folders, not only src")
def _():
    need = _gate_need("selene")
    if need:
        return need
    from rbforge import check as check_mod
    with tempdir() as root:
        _gate_write(root, {"selene.toml": 'std = "roblox"\n', "src/Ok.luau": "--!strict\nreturn 1\n",
                           "lib/Bad.luau": "local x = undefined_thing\nreturn x\n",
                           "tests/Bad.luau": "local y = undefined_other\nreturn y\n",
                           "Packages/Vendor.luau": "local z = vendored_global\nreturn z\n"})
        sel = _gate_check(check_mod.rung_static(root), "selene")
    assert sel["status"] == "fail", sel
    assert "undefined_thing" in sel["detail"] and "undefined_other" in sel["detail"], sel["detail"]
    assert "vendored_global" not in sel["detail"], "vendored packages are not the project: %s" % sel["detail"]


@check("audit: a 200 KB one-line string module audits in well under a second")
def _():
    from rbforge import audit
    with tempdir() as root:
        _gate_write(root, {"src/Big.luau": 'return "' + "a" * 200_000 + '"\n',
                           "src/R.server.luau": "Remote.OnServerEvent:Connect(function(player, id) use(id) end)\n"})
        started = _gate_time.perf_counter()
        rep = audit.audit(root)
        took = _gate_time.perf_counter() - started
    assert took < 1.0, "audit took %.2f s" % took
    assert [h["remote"] for h in rep["remote_handlers"]] == ["Remote"], rep["remote_handlers"]


@check("check: --changed-only on a clean tree passes and still says it was not a whole-project audit")
def _():
    with tempdir() as root:
        _gate_write(root, {"src/a.luau": "--!strict\nreturn 1\n"})
        if _gate_git(root, "init", "-q").returncode != 0:
            return "skip: git unavailable"
        _gate_git(root, "add", ".")
        _gate_git(root, "commit", "-qm", "base")
        with _gate_fakes(root, {"stylua", "selene", "luau-lsp"}) as f:
            _gate_git(root, "add", ".")
            _gate_git(root, "commit", "-qm", "defs")
            report = f.mod.run(root, scope=["static"], changed_only=True)
    assert report["status"] == "pass", [(c["id"], c["status"], c["detail"]) for c in report["rungs"][0]["checks"]]
    assert "not a whole-project audit" in report["coverage"]["note"], report["coverage"]
    assert "not a whole-project audit" in report["gate"], report["gate"]
    assert "install" not in json.dumps(report).lower(), "nothing changed is not a missing tool"


@check("check: a bad --base-ref is an argument error naming the ref; a repo with no commits has its own note")
def _():
    from rbforge import check as check_mod
    from rbforge.errors import ForgeError
    with tempdir() as root:
        _gate_write(root, {"src/a.luau": "return 1\n"})
        if _gate_git(root, "init", "-q").returncode != 0:
            return "skip: git unavailable"
        files, note = check_mod._changed(root)
        assert files is None and "no commits" in note, note
        _gate_git(root, "add", ".")
        _gate_git(root, "commit", "-qm", "base")
        try:
            check_mod.run(root, scope=["structure"], changed_only=True, base_ref="no-such-branch")
        except ForgeError as exc:
            assert exc.code == "RBF-ARG-001" and "no-such-branch" in exc.message, exc
        else:
            raise AssertionError("a bad base ref was accepted")


@check("check: --base-ref is never read as a git option (no file is created through it)")
def _():
    from rbforge import check as check_mod
    from rbforge.errors import ForgeError
    with tempdir() as root:
        _gate_write(root, {"src/a.luau": "return 1\n"})
        if _gate_git(root, "init", "-q").returncode != 0:
            return "skip: git unavailable"
        _gate_git(root, "add", ".")
        _gate_git(root, "commit", "-qm", "base")
        planted = os.path.join(root, "planted.txt")
        try:
            check_mod.changed_files(root, base_ref="--output=" + planted)
        except ForgeError as exc:
            assert exc.code == "RBF-ARG-001", exc
        assert not os.path.exists(planted), "git wrote a file named by --base-ref"


@check("check: a project with no unit specs is a warning, not an incomplete run")
def _():
    from rbforge import check as check_mod
    with tempdir() as root:
        _gate_write(root, {"src/a.luau": "--!strict\nreturn 1\n"})
        report = check_mod.run(root, scope=["unit", "structure"])
    lune = _gate_check(report["rungs"][0], "lune")
    assert lune["status"] == "warn" and "no unit specs" in lune["detail"], lune
    assert report["status"] == "pass", report["status"]


@check("traps/review/project: top-level server/ and client/ folders are classed by one side rule")
def _():
    from rbforge import project, review, traps
    assert traps._scope("server/Main.luau") == "server" and traps._scope("client/Gui.luau") == "client"
    assert traps._scope("src/shared/Net.luau") == "shared"
    assert project.side("src/server/Hud.client.luau") == "client", "the file suffix decides first"
    with tempdir() as parent:
        # a project stored in a folder whose name holds `.server.` is not all server code
        root = os.path.join(parent, "x.server.y")
        _gate_write(root, {"client/Gui.luau": "leaderstats.Coins.Value = 5\nreturn nil\n",
                           "shared/Util.luau": "return {}\n"})
        res = review.security(root)
        assert res["client_scripts"] == 1, res
        assert any(f["file"] == "client/Gui.luau" and f["severity"] == "high" for f in res["findings"]), res
        kinds = project.analyze(root)["by_kind"]
        assert kinds["client"] == 1 and kinds["module"] == 1 and kinds["server"] == 0, kinds


@check("check: an empty directory reports 'no Luau sources' once instead of three tool results")
def _():
    with tempdir() as root:
        with _gate_fakes(root, {"stylua", "selene", "luau-lsp"}, {"luau-lsp": (1, "error: no files provided")}) as f:
            os.remove(os.path.join(root, "globalTypes.d.luau"))
            os.environ["RBFORGE_LUAU_DEFINITIONS"] = os.path.join(tempfile.gettempdir(), "x.d.luau")
            rung = f.mod.rung_static(root)
    assert [c["id"] for c in rung["checks"]] == ["sources"], rung["checks"]
    assert rung["checks"][0]["status"] == "skip" and "no Luau sources found in" in rung["checks"][0]["detail"]


@check("audit: an empty directory reports no Luau sources, not 'No tests found'")
def _():
    from rbforge import audit
    with tempdir() as root:
        rep = audit.audit(root)
        text = audit.render(rep)
    assert "No Luau sources found in" in text, text
    assert "No tests found" not in text, text


@check("kits: '..' and '.' are not kit names - only the catalog's kits copy")
def _():
    from rbforge import kits
    from rbforge.errors import ForgeError
    for name in ("..", ".", "", "../kits/balance"):
        try:
            kits.kit_root(name)
        except ForgeError as exc:
            assert exc.code == "RBF-ARG-002" and "balance" in exc.hint, exc
        else:
            raise AssertionError("kit name %r was accepted" % name)
    assert kits.kit_root("balance").endswith("balance")


# DataService runs under Lune with a fake data store and a fake DataModel: the leave/shutdown logic is
# plain Luau, and this is the only way to run it without a live server.
_GATE_HARNESS = r'''
local task = require("@lune/task")
local process = require("@lune/process")
local realRequire = require
local ProfileSchema = realRequire("./src/server/ProfileSchema")
local require = function(target: any): any
	if target == "ProfileSchema" then
		return ProfileSchema
	end
	return realRequire(target)
end
local script = { Parent = { Parent = { ProfileSchema = "ProfileSchema" } } }
local warn = function(...) end

local stored: { [string]: any } = {}
local store = {}
function store:GetAsync(key)
	return stored[key]
end
function store:UpdateAsync(key, transform)
	task.wait(0.3) -- a slow write, so the next change lands while it is in flight
	stored[key] = transform(stored[key])
end
local Players = {}
local services = {
	DataStoreService = { GetDataStore = function() return store end },
	Players = Players,
	RunService = { IsStudio = function() return false end },
}
local game = { GetService = function(_, name) return services[name] end, BindToClose = function() end }

local DataService = (function()
__DATASERVICE__
end)()

DataService.init()
DataService.start()

-- 1: the last change made while an autosave is in flight reaches the store
local p1 = { UserId = 1, Parent = Players, Kick = function() end }
assert(DataService.load(p1))
local profile = DataService.get(p1) :: any
profile.Coins = 1
DataService.markDirty(p1)
task.wait(0.15) -- the autosave pass has started writing Coins = 1
profile.Coins = 2
DataService.markDirty(p1)
DataService.playerRemoving(p1)
task.wait(0.6)
print("LEAVE " .. tostring(stored["Player_1"] and stored["Player_1"].Coins))

-- 2: a profile written by a newer schema is refused, never reconciled and saved back older
stored["Player_2"] = { Schema = ProfileSchema.CURRENT + 1, Coins = 5, Gems = 3 }
local kicked = false
local p2 = { UserId = 2, Parent = Players, Kick = function() kicked = true end }
local loaded = DataService.load(p2)
DataService.markDirty(p2)
DataService.playerRemoving(p2)
task.wait(0.6)
print("NEWER loaded=" .. tostring(loaded) .. " kicked=" .. tostring(kicked) .. " gems=" .. tostring(stored["Player_2"].Gems))
process.exit(0)
'''


def _gate_run_dataservice():
    need = _gate_need("lune")
    if need:
        return need, None
    from rbforge import scaffold
    d = tempfile.mkdtemp(prefix="rbf-ds-")
    try:
        root = os.path.join(d, "g")
        scaffold.scaffold(root, "obby")
        src = open(os.path.join(root, "src", "server", "Services", "DataService.luau"), encoding="utf-8").read()
        assert "local AUTOSAVE_SECONDS = 120" in src, "the harness speeds up the autosave constant it expects"
        src = src.replace("local AUTOSAVE_SECONDS = 120", "local AUTOSAVE_SECONDS = 0.1")
        with open(os.path.join(root, "harness.luau"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(_GATE_HARNESS.replace("__DATASERVICE__", src))
        done = _gate_sp.run(["lune", "run", "harness.luau"], cwd=root, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=60)
        return None, done
    finally:
        shutil.rmtree(d, ignore_errors=True)


@check("starter: a player who leaves while an autosave is in flight keeps the last change (Lune, fake store)")
def _():
    skip, done = _gate_run_dataservice()
    if skip:
        return skip
    assert done.returncode == 0, done.stdout + done.stderr
    assert "LEAVE 2" in done.stdout, done.stdout + done.stderr


@check("starter: a profile from a newer schema is refused with the kick, never stripped and saved back")
def _():
    skip, done = _gate_run_dataservice()
    if skip:
        return skip
    assert done.returncode == 0, done.stdout + done.stderr
    assert "NEWER loaded=false kicked=true gems=3" in done.stdout, done.stdout + done.stderr


@check("review: a busy loop is judged by its own body - Heartbeat:Wait() yields, a wait in another function does not")
def _():
    from rbforge import review
    with tempdir() as root:
        _gate_write(root, {
            "src/A.server.luau": "while true do\n\tRunService.Heartbeat:Wait()\n\tstep()\nend\n",
            "src/B.server.luau": "local function spin()\n\twhile true do\n\t\tcount += 1\n\tend\nend\n"
                                 "local function other()\n\ttask.wait(1)\nend\n",
        })
        found = {f["file"] for f in review.architecture(root)["findings"] if "hang risk" in f["why"]}
    assert found == {"src/B.server.luau"}, found


@check("traps: T011 decides by pcall enclosure, not by the word pcall on a nearby line")
def _():
    from rbforge import traps

    def ids(text):
        return {f["id"] for f in traps.scan_text("src/server/Data.luau", text)}
    assert "T011" in ids("local ok = pcall(print)\n\nstore:GetAsync('k')\n"), "an unrelated pcall is no guard"
    wrapped = ("local ok, value = pcall(function()\n\tlocal a = 1\n\tlocal b = 2\n\tlocal c = 3\n"
               "\treturn store:GetAsync('k')\nend)\n")
    assert "T011" not in ids(wrapped), "a call inside pcall(function() ... end) is guarded however far up"
    assert "T011" in ids(wrapped + "store:SetAsync('k', 1)\n"), "a call after the pcall closed is not"


@check("traps: call rules read code without strings, and a definition is not a call")
def _():
    from rbforge import traps

    def ids(text):
        return {f["id"] for f in traps.scan_text("src/shared/A.luau", text)}
    assert "T001" not in ids('local s = "wait(1)"\n'), "a string is not a call"
    assert "T001" not in ids("local function wait() end\n"), "a definition is not a call"
    assert "T001" in ids("wait(1)\n")
    assert "T007" in {f["id"] for f in traps.scan_text("src/client/A.luau", 'Instance.new("RemoteEvent")')}


@check("audit: a one-line remote handler ends at its own end and does not borrow the next function's guards")
def _():
    from rbforge import audit
    with tempdir() as root:
        _gate_write(root, {"src/server/Shop.server.luau": (
            "--!strict\n"
            "Remote.OnServerEvent:Connect(function(player, amount) grant(player, amount) end)\n"
            "local function check(x)\n\tif typeof(x) ~= 'number' then\n\t\treturn false\n\tend\n"
            "\treturn os.clock() > 0\nend\n")})
        rep = audit.audit(root)
    row = [h for h in rep["remote_handlers"] if h["remote"] == "Remote"][0]
    assert row["guards_seen"] == [], row
    assert row["read_first"] is True and row["missing"] == ["type", "rate"], row


@check("check: a client ModuleScript under src/client may not use DataStoreService")
def _():
    from rbforge import check as check_mod
    with tempdir() as root:
        _gate_write(root, {"src/client/Mod.luau": "--!strict\nlocal ds = game:GetService(\"DataStoreService\")\nreturn ds\n"})
        fails = [c["detail"] for c in check_mod.rung_structure(root)["checks"] if c["status"] == "fail"]
    assert fails and "DataStoreService in a client script" in fails[0], fails


@check("check: every *.project.json at the root is validated, not only default.project.json")
def _():
    from rbforge import check as check_mod
    with tempdir() as root:
        _gate_write(root, {"default.project.json": _GATE_PROJECT, "src/a.luau": "--!strict\nreturn 1\n",
                           "dev.project.json": '{"name": "dev", "tree": {"$className": "DataModel", '
                                               '"Workspace": {"$path": "missing/dir"}}}'})
        rung = check_mod.rung_structure(root)
    assert _gate_check(rung, "project-map")["status"] == "pass"
    dev = _gate_check(rung, "project-map:dev.project.json")
    assert dev["status"] == "fail" and "missing/dir" in dev["detail"], dev


@check("check: a tests/*.spec.lua spec is run, not silently ignored")
def _():
    need = _gate_need("lune")
    if need:
        return need
    from rbforge import check as check_mod
    with tempdir() as root:
        _gate_write(root, {"tests/Lua.spec.lua": 'error("boom")\n'})
        got = _gate_check(check_mod.rung_unit(root), "lune:tests/Lua.spec.lua")
    assert got["status"] == "fail" and "boom" in got["detail"], got


@check("check/audit: comment lines above --!strict still count as the strict header")
def _():
    from rbforge import audit, check as check_mod
    with tempdir() as root:
        _gate_write(root, {"src/server/A.luau": "-- Owner: combat\n-- Notes here.\n--!strict\nreturn 1\n",
                           "src/server/B.luau": "return 2\n--!strict\n"})
        warns = {c["id"]: c["detail"] for c in check_mod.rung_structure(root)["checks"] if c["status"] == "warn"}
        typing = audit.audit(root)["typing"]
    assert set(warns) == {"strict"} and "src/server/B.luau" in warns["strict"], warns
    assert "A.luau" not in warns["strict"], warns
    assert typing["strict"] == 1 and typing["none"] == 1, typing


@check("check: tool output is decoded as UTF-8, not the locale code page")
def _():
    # In a child without UTF-8 mode, so the locale's code page (cp1252 on Windows) is what a plain
    # text-mode subprocess would decode with.
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
    tool = "import sys; sys.stdout.buffer.write('\\u250c\\u2500 err'.encode('utf-8'))"
    probe = ("import sys; sys.path.insert(0, %r); from rbforge import check; "
             "print(ascii(check._run([sys.executable, '-c', %r], '.')))" % (src, tool))
    env = dict(os.environ, PYTHONUTF8="0")
    env.pop("PYTHONIOENCODING", None)
    done = _gate_sp.run([sys.executable, "-c", probe], capture_output=True, text=True, env=env, timeout=60)
    assert done.stdout.strip() == ascii((0, "\u250c\u2500 err")), done.stdout + done.stderr


@check("luau_text: a backtick string with an apostrophe or {holes} does not hide code; a broken string keeps its newline")
def _():
    from rbforge import check as check_mod, luau_text
    code = luau_text.code_only("print(`it's`) ; loadstring(\"x\")()\n")
    assert "loadstring" in code, code
    holes = luau_text.code_only('local s = `a {f("}")} b {loadstring(x)} c`\n')
    assert "loadstring(x)" in holes and "a " not in holes.split("=", 1)[1], holes
    assert luau_text.code_only("local a = 'open\nnext()\n") == "local a = \nnext()\n"
    src = "local s = `{1}` -- note\nlocal t = 'x'\n"
    assert len(luau_text.masked(src)) == len(src) and luau_text.masked(src).count("\n") == 2
    with tempdir() as root:
        _gate_write(root, {"src/a.luau": "--!strict\nprint(`it's`) ; loadstring(\"x\")()\n"})
        fails = [c["detail"] for c in check_mod.rung_structure(root)["checks"] if c["status"] == "fail"]
    assert any("loadstring" in f for f in fails), fails


@check("optimize: source past the first 400 KB is still scanned")
def _():
    from rbforge import optimize
    with tempdir() as root:
        _gate_write(root, {"a/Comments.luau": "-- " + "x" * 640_000 + "\n",
                           "b/Net.server.luau": 'local r = Instance.new("RemoteEvent")\n'})
        prof = optimize.profile(root, "")
    assert "networking" in [i["id"] for i in prof["level_b"]], prof["level_b"]


@check("check: the unit rung stops starting specs once its budget is spent and reports the rest as not run")
def _():
    with tempdir() as root:
        _gate_write(root, {"tests/S%02d.spec.luau" % i: "return nil\n" for i in range(20)})

        def slow(argv):
            _gate_time.sleep(0.3)
            return 0, ""

        with _gate_fakes(root, {"lune"}, {"lune": slow}) as f:
            rung = f.mod.rung_unit(root, budget=0.1)
    statuses = [c["status"] for c in rung["checks"]]
    assert len(statuses) == 20 and "pass" in statuses, statuses
    skipped = [c for c in rung["checks"] if c["status"] == "skip"]
    assert skipped and all("budget" in c["detail"] for c in skipped), rung["checks"]


@check("check: a skipped folder with glob characters in its name is excluded literally from StyLua")
def _():
    with tempdir() as root:
        _gate_write(root, {"src/a.luau": "return 1\n", "wt/[x]/.git": "gitdir: x\n", "wt/[x]/b.luau": "return 2\n"})
        with _gate_fakes(root, {"stylua"}) as f:
            f.mod.rung_static(root)
    stylua = [a for a in f.calls if a[0] == "stylua"][0]
    assert "!wt/[[]x[]]/**" in stylua, stylua


@check("scaffold: the project's rokit.toml pins come from the forge's own rokit.toml")
def _():
    from rbforge import paths, scaffold
    with tempdir() as d:
        fake_repo = os.path.join(d, "repo")
        os.makedirs(fake_repo)
        with open(os.path.join(fake_repo, "rokit.toml"), "w") as fh:
            fh.write('[tools]\nrojo = "rojo-rbx/rojo@9.9.9"\nselene = "Kampfkarren/selene@1.2.3"\n'
                     'stylua = "JohnnyMorganz/StyLua@4.5.6"\nluau-lsp = "JohnnyMorganz/luau-lsp@7.8.9"\n'
                     'lune = "lune-org/lune@0.0.1"\nwally = "UpliftGames/wally@0.3.2"\n')
        old = paths.REPO_ROOT
        paths.REPO_ROOT = fake_repo
        try:
            text = scaffold._rokit()
        finally:
            paths.REPO_ROOT = old
    for pin in ("rojo-rbx/rojo@9.9.9", "Kampfkarren/selene@1.2.3", "JohnnyMorganz/StyLua@4.5.6",
                "JohnnyMorganz/luau-lsp@7.8.9", "lune-org/lune@0.0.1"):
        assert pin in text, (pin, text)
    assert "wally" not in text, text


@check("check: a project file with comments passes as it does in Rojo; an agent's dot folder is not the game")
def _():
    from rbforge import check as check_mod, scaffold
    with tempdir() as d:
        root = os.path.join(d, "g")
        scaffold.scaffold(root, "obby")
        project = os.path.join(root, "default.project.json")
        with open(project, encoding="utf-8") as fh:
            text = fh.read()
        with open(project, "w", encoding="utf-8") as fh:
            fh.write("// the map of the place\n" + text)
        tool = os.path.join(root, ".claude", "skills", "x")
        os.makedirs(tool)
        with open(os.path.join(tool, "Broken.server.luau"), "w", encoding="utf-8") as fh:
            fh.write('local p = Instance.new("Part")\nlocal   x = = 1\n')
        rungs = check_mod.run(root, scope=["static", "structure"])["rungs"]
        bad = [c for r in rungs for c in r["checks"] if c["status"] in ("fail", "warn")]
        assert not bad, bad

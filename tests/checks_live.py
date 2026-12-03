# Live-path checks (push, Session, launcher, jobs lock, capture, probes). Executed by run_tests.py in its own
# namespace: check, tempdir, _fake_session, _isolated_home, _EDIT_STATE, err_mod and friends are in scope.
# Nothing here talks to Roblox Studio: every Session is a fake or a fake MCP server on stdio.


@contextlib.contextmanager
def _live_env(**values):
    """Set (str) or unset (None) environment variables for the block, then put them back."""
    saved = {k: os.environ.get(k) for k in values}
    try:
        for k, v in values.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _live_project(d, tree, files):
    """A Rojo project in `d`: `tree` is the tree object, `files` {relative path: text}."""
    for rel, text in files.items():
        full = os.path.join(d, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)
    proj = os.path.join(d, "default.project.json")
    with open(proj, "w", encoding="utf-8") as fh:
        json.dump({"tree": tree}, fh)
    return proj


def _live_scripted_session(answers):
    """A Session double whose execute_luau replies come from `answers` in order; an exception is raised."""
    class S:
        calls = []

        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        studio_id = "s1"

        def call(self, tool, args):
            return _EDIT_STATE

        def luau(self, code, dm="Edit"):
            reply = answers[len(S.calls)]
            S.calls.append(code)
            if isinstance(reply, BaseException):
                raise reply
            return reply
    return S


@check("live: push ALL whose $path does not exist is an error naming it, not 0 pushed / exit 0")
def _():
    from rbforge import live
    orig = live.Session
    live.Session = _fake_session("UNVERIFIED", _EDIT_STATE)  # never reached by the fixed code
    try:
        with tempdir() as d, _isolated_home():
            proj = _live_project(d, {"ServerScriptService": {"$path": "src"}}, {"source/A.luau": "return 1\n"})
            try:
                r = live.push(["ALL"], proj)
                raise AssertionError("push with nothing mapped returned %r" % (r,))
            except err_mod.ForgeError as exc:
                assert exc.code == "RBF-ARG-001", exc
                assert "src" in exc.message, exc.message
            # The {"optional": dir} form maps when present and is skipped quietly when absent.
            proj = _live_project(d, {"ServerScriptService": {"$path": {"optional": "source"}},
                                     "ReplicatedStorage": {"$path": {"optional": "nowhere"}}}, {})
            targets = live.rojo_targets(proj)
            assert [v[1] for v in targets.values()] == ["A"], targets
    finally:
        live.Session = orig


@check("live: a push that dies on file N reports what landed, the failed file and what was not attempted")
def _():
    from rbforge import live
    orig = live.Session
    want = live.adler("return 1\n")
    synced = "SYNCED %s {\"place\": \"0:Place1\"}" % want
    live.Session = _live_scripted_session(
        [synced, err_mod.ForgeError("RBF-MCP-003", "no response to tools/call within 120s"), synced])
    try:
        with tempdir() as d, _isolated_home():
            proj = _live_project(d, {"ServerScriptService": {"$path": "src"}},
                                 {"src/A.luau": "return 1\n", "src/B.luau": "return 1\n", "src/C.luau": "return 1\n"})
            r = live.push(["ALL"], proj)
            states = sorted(row["state"] for row in r["results"])
            assert states == ["error", "not_attempted", "synced"], r["results"]
            assert r["pushed"] == 1 and r["failed"] == 2, r
            bad = [row for row in r["results"] if row["state"] == "error"][0]
            assert "RBF-MCP-003" in bad["why"], bad
            skipped = [row for row in r["results"] if row["state"] == "not_attempted"][0]
            assert skipped["why"] and bad["file"] in skipped["why"], skipped
            ledger = live._ledger_load()["projects"]
            assert sum(len(t) for places in ledger.values() for t in places.values()) == 1, ledger
    finally:
        live.Session = orig


@check("live: a ledger write failure after a push is reported in the result, not raised over it")
def _():
    from rbforge import live
    orig_session, orig_replace = live.Session, os.replace
    want = live.adler("return 1\n")
    live.Session = _fake_session("SYNCED %s {\"place\": \"0:Place1\"}" % want, _EDIT_STATE)

    def refuse(src, dst):
        raise PermissionError(5, "Access is denied", src, None, dst)
    try:
        with tempdir() as d, _isolated_home():
            proj = _live_project(d, {"ServerScriptService": {"$path": "src"}}, {"src/A.luau": "return 1\n"})
            os.replace = refuse
            try:
                r = live.push(["ALL"], proj)
            finally:
                os.replace = orig_replace
            assert r["pushed"] == 1 and r["failed"] == 0, r
            assert "Access is denied" in r.get("ledger_error", ""), r
    finally:
        live.Session, os.replace = orig_session, orig_replace


@check("jobs: the JSON writer retries a replace that Windows refuses while a reader has the file open")
def _():
    from rbforge import jobs
    orig_replace = os.replace
    refused = []

    def flaky(src, dst):
        if len(refused) < 2:
            refused.append(src)
            raise PermissionError(5, "Access is denied", src, None, dst)
        return orig_replace(src, dst)
    with tempdir() as d:
        path = os.path.join(d, "x.json")
        os.replace = flaky
        try:
            jobs._write_json(path, {"a": 1})
        finally:
            os.replace = orig_replace
        assert json.load(open(path, encoding="utf-8")) == {"a": 1}
        assert refused and all(str(os.getpid()) in os.path.basename(t) for t in refused), refused
        assert not [n for n in os.listdir(d) if n.endswith(".tmp")], os.listdir(d)


@check("jobs: a lock write that fails after the child started kills the child and raises a ForgeError")
def _():
    from rbforge import jobs
    orig_write, orig_popen = jobs._write_json, jobs.subprocess.Popen
    started = []

    def recording(*a, **k):
        proc = orig_popen(*a, **k)
        started.append(proc)
        return proc

    def write(path, data):
        if os.path.basename(path) == jobs.LOCK_NAME:
            raise PermissionError(5, "Access is denied", path)
        return orig_write(path, data)
    with _isolated_home(), tempdir() as d:
        jobs._write_json, jobs.subprocess.Popen = write, recording
        try:
            try:
                jobs.start(["--version"], cwd=d)
                raise AssertionError("start() returned with no lock written")
            except err_mod.ForgeError as exc:
                assert exc.code.startswith("RBF-"), exc
        finally:
            jobs._write_json, jobs.subprocess.Popen = orig_write, orig_popen
        assert len(started) == 1, started
        try:
            started[0].wait(timeout=15)
        except Exception:  # noqa: BLE001
            started[0].kill()
            raise AssertionError("the detached child outlived the failed start")


@check("jobs: a child whose lock write fails still writes its result file")
def _():
    from rbforge import jobs
    orig_write = jobs._write_json
    with _isolated_home(), tempdir() as d:
        job_id = jobs.new_id()
        orig_write(jobs._path(job_id, ".json"), {"job": job_id, "argv": ["--version"], "cwd": d})

        def write(path, data):
            if os.path.basename(path) == jobs.LOCK_NAME:
                raise PermissionError(5, "Access is denied", path)
            return orig_write(path, data)
        jobs._write_json = write
        try:
            try:
                jobs._child(job_id)
            except PermissionError:
                pass
        finally:
            jobs._write_json = orig_write
        result = jobs._read_json(jobs._path(job_id, ".result.json"))
        assert result is not None, "the job died without a result file"
        assert result["exit"] != 0 and "PermissionError" in (result.get("error") or ""), result


@check("jobs: a lock whose pid was reused by another process is stale and removed; a died job drops its lock")
def _():
    import subprocess as _sp
    from rbforge import jobs
    with _isolated_home(), _live_env(**{jobs.ENV_JOB: None, jobs.ENV_IGNORE: None}):
        # Same pid, different creation time: the process that wrote the lock is gone. Without a readable
        # start time (no procfs, e.g. macOS) the pid alone decides, as in 0.24.0.
        if jobs.process_started(os.getpid()) is not None:
            jobs._write_json(jobs.lock_path(), {"job": "20261126-000000-abcdef", "pid": os.getpid(), "created": 12345})
            assert jobs.holder() is None, "a reused pid kept the Studio lock forever"
            assert not os.path.exists(jobs.lock_path()), "the stale lock was left behind"
            jobs.refuse_if_held()
        else:
            assert sys.platform == "darwin", "no process start time on %s" % sys.platform
        # The real creation time is held; a 0.24.0 lock (no creation time) is held while the pid lives.
        jobs._write_json(jobs.lock_path(), {"job": "20261126-000000-abcdef", "pid": os.getpid(),
                                            "created": jobs.process_started(os.getpid())})
        assert jobs.holder() is not None
        jobs._write_json(jobs.lock_path(), {"job": "20261126-000000-abcdef", "pid": os.getpid()})
        assert jobs.holder() is not None
        # status() of a job that died without a result removes the lock it held.
        p = _sp.Popen([sys.executable, "-c", "pass"])
        p.wait()
        dead = _job_record(jobs, p.pid)
        jobs._write_json(jobs.lock_path(), {"job": dead, "pid": p.pid})
        assert jobs.status(dead)["state"] == "died"
        assert not os.path.exists(jobs.lock_path()), "a died job left studio.lock"


def _live_capture_session(fail_quality=False, mime="image/jpeg", raw=b""):
    calls = []

    class S:
        studio_id = "s1"
        studio_name = "demo.rbxl"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def call(self, tool, args):
            return _EDIT_STATE

        def luau(self, code, dm="Edit"):
            calls.append(code)
            if fail_quality and "local level = 21" in code:
                raise err_mod.ForgeError("RBF-STUDIO-002", "quality call failed")
            return "Enum.CameraType.Fixed" if "ForgeSavedCamera', c.CFrame" in code else "ok"

        def call_content(self, tool, args):
            return [{"type": "image", "mimeType": mime, "data": base64.b64encode(raw).decode()}], False, ""
    return S, calls


@check("capture: a failing quality call still restores the saved camera")
def _():
    from rbforge import capture
    vs = [{"name": "a", "position": [0.0, 10.0, 10.0], "look": [0.0, 0.0, 0.0]}]
    S, calls = _live_capture_session(fail_quality=True)
    with tempdir() as d:
        try:
            capture.capture_views(vs, d, session_factory=S, front=False, sleep=lambda s: None)
        except err_mod.ForgeError:
            pass
    assert "ForgeSavedCamera', nil" in calls[-1], "the camera attribute was left on workspace: %r" % calls[-1:]


@check("capture: a PNG frame is not judged blank (blank is None), a JPEG still is")
def _():
    from rbforge import capture
    png = (b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + (640).to_bytes(4, "big") + (480).to_bytes(4, "big")
           + b"\x00" * 64)
    vs = [{"name": "a", "position": [0.0, 10.0, 10.0], "look": [0.0, 0.0, 0.0]}]
    S, _calls = _live_capture_session(mime="image/png", raw=png)
    with tempdir() as d:
        rep = capture.capture_views(vs, d, session_factory=S, front=False, sleep=lambda s: None)
    assert rep["views"][0]["blank"] is None and not rep["views"][0].get("error"), rep["views"][0]


@check("live: the class-change push, executed under Lune, reports the backup of the replaced instance")
def _():
    import shutil as _shutil
    import subprocess as _sub
    from rbforge import live
    lune = _shutil.which("lune")
    if not lune:
        if os.environ.get("CI"):
            raise AssertionError("lune is required in CI (scripts/install_ci_tools.py lune)")
        return "skip: lune not installed (rokit add lune-org/lune)"
    here = os.path.dirname(os.path.abspath(__file__))
    prelude = open(os.path.join(here, "lune", "mock_datamodel.luau"), encoding="utf-8").read()
    for old_class in ("Folder", "ModuleScript"):
        setup = ("local f = Instance.new('Folder') f.Name = 'Systems' "
                 "f.Parent = game:GetService('ServerScriptService')\n"
                 "local old = Instance.new('%s') old.Name = 'Main' old.Parent = f\n"
                 "local kid = Instance.new('Folder') kid.Name = 'Kid' kid.Parent = old\n" % old_class)
        code = live._push_code("ServerScriptService.Systems", "Main", "Script", "return 2\n", {})
        probe = ("local b = game:GetService('ServerStorage'):FindFirstChild('rbforge_backups')\n"
                 "local kept = {}\n"
                 "if b then for _, c in b:GetChildren() do table.insert(kept, c.Name .. '|' .. c.ClassName) end end\n"
                 "local main = game:GetService('ServerScriptService'):FindFirstChild('Systems'):FindFirstChild('Main')\n"
                 "print(game:GetService('HttpService'):JSONEncode({reply = __reply, kept = kept, "
                 "cls = main and main.ClassName}))\n")
        with tempdir() as d:
            path = os.path.join(d, "case.luau")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(prelude + "\n" + setup + "local function __push()\n" + code + "\nend\n"
                         + "__reply = __push()\n" + probe)
            done = _sub.run([lune, "run", path], capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stdout + done.stderr
        out = json.loads(done.stdout.strip().splitlines()[-1])
        word, _stamp, meta = live._parse_reply(out["reply"])
        assert word == "SYNCED" and out["cls"] == "Script", out
        kept = out.get("kept") or []
        assert len(kept) == 1 and kept[0].endswith("|" + old_class), out
        assert meta.get("backup") == kept[0].split("|")[0], "the moved original was not reported: %r" % out


@check("studio: a .bat launcher in a folder named R&D or caret^ starts (string command, shell=False)")
def _():
    from rbforge import live, studio
    with tempdir() as d, _isolated_home():
        if os.name != "nt":
            exe = os.path.join(d, "StudioMCP")
            open(exe, "w").close()
            with _live_env(RBFORGE_MCP_LAUNCHER=exe):
                assert studio.mcp_command() == [exe]
            return None
        fake = _fake_mcp_with_late_studio(d, 0)
        for folder, ext in (("R&D", ".bat"), ("caret^", ".cmd")):
            os.makedirs(os.path.join(d, folder))
            bat = os.path.join(d, folder, "mcp" + ext)
            with open(bat, "w") as fh:
                fh.write('@"%s" "%s"\r\n' % (sys.executable, fake))
            with _live_env(RBFORGE_MCP_LAUNCHER=bat, RBFORGE_STUDIO_WAIT="2"):
                with live.Session(timeout=20) as s:
                    assert s.studio_id == "a", s.studio_id
                probe = studio.probe_mcp(timeout=20, list_studios=False)
                assert probe["error"] is None and probe["launcher"] == bat, probe


@check("studio: the doctor probe answers even when the server writes a lot to stderr first")
def _():
    from rbforge import studio
    with tempdir() as d:
        fake = os.path.join(d, "noisy_mcp.py")
        open(fake, "w").write(
            "import json, sys\n"
            "sys.stderr.write('x' * 200000)\n"
            "sys.stderr.flush()\n"
            "for line in sys.stdin:\n"
            "    msg = json.loads(line)\n"
            "    if 'id' not in msg: continue\n"
            "    result = {'protocolVersion': '2024-11-05'} if msg['method'] == 'initialize' else {'tools': []}\n"
            "    print(json.dumps({'jsonrpc': '2.0', 'id': msg['id'], 'result': result}), flush=True)\n")
        orig = studio.mcp_command
        studio.mcp_command = lambda: [sys.executable, fake]
        try:
            got = studio.probe_mcp(timeout=5, list_studios=False)
        finally:
            studio.mcp_command = orig
    assert got["responding"] is True and got["error"] is None, got


@check("studio: a mistyped RBFORGE_MCP_LAUNCHER is an error; snapshot reports a bad override instead of raising")
def _():
    from rbforge import studio
    with tempdir() as d:
        missing = os.path.join(d, "nope", "mcp.bat")
        with _live_env(RBFORGE_MCP_LAUNCHER=missing):
            try:
                studio.find_mcp_launcher()
                raise AssertionError("a launcher override that is not a file fell back silently")
            except err_mod.ForgeError as exc:
                assert exc.code == "RBF-MCP-001" and "RBFORGE_MCP_LAUNCHER" in exc.message, exc
            snap = studio.snapshot(probe=False)
            assert snap["mcp_launcher_found"] is False, snap
            assert snap["mcp_launcher_error"]["code"] == "RBF-MCP-001", snap
        with _live_env(RBFORGE_STUDIO=missing, RBFORGE_MCP_LAUNCHER=None):
            snap = studio.snapshot(probe=False)
            assert snap["studio_installed"] is False, snap
            assert snap["studio_error"]["code"] == "RBF-STUDIO-003", snap


@check("live: a launcher that exists but cannot be executed is RBF-MCP-002, not a path error")
def _():
    from rbforge import live
    with tempdir() as d, _isolated_home():
        bogus = os.path.join(d, "not-a-program.txt")
        open(bogus, "w").write("hello\n")
        orig = live.studio_mod.mcp_command
        live.studio_mod.mcp_command = lambda: [bogus]
        try:
            live.Session(timeout=5)
            raise AssertionError("a non-executable launcher started")
        except err_mod.ForgeError as exc:
            assert exc.code == "RBF-MCP-002", exc
        finally:
            live.studio_mod.mcp_command = orig


@check("live: a server that exits at once says it exited (and its code), not 'no response within 120s'")
def _():
    from rbforge import live
    with tempdir() as d, _isolated_home():
        fake = os.path.join(d, "dies.py")
        open(fake, "w").write("import sys\nsys.exit(3)\n")
        orig = live.studio_mod.mcp_command
        live.studio_mod.mcp_command = lambda: [sys.executable, fake]
        t0 = time.time()
        try:
            live.Session(timeout=120)
            raise AssertionError("a dead server gave a Session")
        except err_mod.ForgeError as exc:
            assert "exited" in exc.message and "3" in exc.message, exc
        finally:
            live.studio_mod.mcp_command = orig
        assert time.time() - t0 < 30


@check("live: names ending in a newline are rejected (attribute, ready path, view name, job id)")
def _():
    from rbforge import capture, jobs, live
    for fn in (lambda: live._check_test_args("CombatTest\n", "Server", 0),
               lambda: live.parse_ready("workspace\n.Stage=x"),
               lambda: jobs._path("20261126-000000-abcdef\n", ".json")):
        try:
            fn()
            raise AssertionError("accepted a trailing newline")
        except err_mod.ForgeError as exc:
            assert exc.code == "RBF-ARG-002", exc
    with tempdir() as d:
        views = os.path.join(d, "views.json")
        json.dump([{"name": "a\n", "position": [1, 2, 3], "look": [0, 0, 0]}], open(views, "w"))
        try:
            capture.load_views(views)
            raise AssertionError("accepted a view name with a newline")
        except err_mod.ForgeError as exc:
            assert exc.code == "RBF-ARG-002", exc


@check("probes: an override holding {{1}} (a nested Luau table) is not an unfilled placeholder")
def _():
    from rbforge import probes
    r = probes.render("capture-quality", {"level": "{{1}}"})
    assert "local level = {{1}}" in r["code"], r["code"][:400]


@check("paths: RBFORGE_HOME='~/x' is expanded, never a literal '~' folder in the cwd")
def _():
    from rbforge import paths
    with tempdir() as d:
        fake_home, cwd = os.path.join(d, "home"), os.path.join(d, "cwd")
        os.makedirs(fake_home)
        os.makedirs(cwd)
        old = os.getcwd()
        os.chdir(cwd)
        try:
            with _live_env(RBFORGE_HOME="~/rbfx", HOME=fake_home, USERPROFILE=fake_home):
                got = paths.home()
        finally:
            os.chdir(old)
        assert os.path.normcase(got) == os.path.normcase(os.path.join(fake_home, "rbfx")), got
        assert not os.path.exists(os.path.join(cwd, "~")), "a literal ~ folder was created"


@check("live: a UTF-8 BOM never reaches Source or execute_luau (Luau refuses U+FEFF)")
def _():
    from rbforge import live
    orig = live.Session
    want = live.adler("return 1\n")
    S = _live_scripted_session(["SYNCED %s {\"place\": \"0:Place1\"}" % want])
    live.Session = S
    try:
        with tempdir() as d, _isolated_home():
            proj = _live_project(d, {"ServerScriptService": {"$path": "src"}}, {})
            os.makedirs(os.path.join(d, "src"))
            bom = os.path.join(d, "src", "A.luau")
            with open(bom, "wb") as fh:
                fh.write(b"\xef\xbb\xbfreturn 1\n")
            r = live.push(["ALL"], proj)
            assert r["pushed"] == 1, r
            assert "﻿" not in S.calls[0], "the BOM went into the pushed Source"
            assert not live._read_source(bom, "Luau file").startswith("﻿")
    finally:
        live.Session = orig


@check("studio: only Studio's own process names count as running Studio / StudioMCP")
def _():
    from rbforge import studio
    assert studio.studio_running(names=["RobloxStudioInstaller.exe", "RobloxStudioLauncherBeta.exe"])["running"] is False
    assert studio.studio_running(names=["RobloxStudioBeta.exe"])["running"] is True
    assert studio.studio_running(names=["RobloxStudio"])["running"] is True
    assert studio.mcp_processes(names=["StudioMCP.exe", "StudioMCPHelper.exe", "studiomcp"])["count"] == 2

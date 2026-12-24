# Checks for the MCP server, docs search/cache, receipts binding, GLB validation, the map prover adapter,
# plugin detection, capabilities, type definitions and the toolchain installer. Runs inside
# tests/run_tests.py's namespace: `check`, `tempdir`, `_isolated_home`, `_collect`, `os`, `sys`, `json`,
# `io`, `contextlib` are already in scope. Helpers here are prefixed `_svc_` so they never shadow the
# runner's own.


def _svc_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _svc_server():
    path = os.path.join(_svc_root(), "mcp_server")
    if path not in sys.path:
        sys.path.insert(0, path)
    import server
    return server


def _svc_tool_payload(reply):
    return json.loads(reply["result"]["content"][0]["text"])


# ---------------------------------------------------------------- mcp server (C1)

@check("mcp-guard: hostile lines get a JSON-RPC error and the stdio loop keeps answering")
def _():
    import subprocess
    lines = [
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {"name": ["x"], "arguments": {}}}),
        "[" * 100000,
        json.dumps({"jsonrpc": "2.0", "id": 3, "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "id": {"bad": 1}, "method": "ping"}),
        json.dumps({"jsonrpc": "2.0", "id": 5, "method": "ping"}),
    ]
    env = dict(os.environ, RBFORGE_HOME=tempfile.mkdtemp(prefix="rbf-svc-mcp-"))
    done = subprocess.run([sys.executable, os.path.join(_svc_root(), "mcp_server", "server.py")],
                          input="\n".join(lines) + "\n", capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=120)
    replies = [json.loads(l) for l in done.stdout.splitlines() if l.strip()]
    assert len(replies) == 5, (done.stdout[-2000:], done.stderr[-2000:])
    assert replies[0]["id"] == 1 and replies[0]["error"]["code"] == -32602, replies[0]
    assert replies[1]["id"] is None and replies[1]["error"]["code"] == -32700, replies[1]
    assert replies[2]["id"] == 3 and "result" in replies[2], "a request with an id is always answered"
    assert replies[3]["id"] is None and replies[3]["error"]["code"] == -32600, replies[3]
    assert replies[4] == {"jsonrpc": "2.0", "id": 5, "result": {}}, replies[4]
    assert "Traceback" not in done.stderr, done.stderr[-2000:]


@check("mcp-guard: a crash inside handle() becomes -32603 and the next request is still served")
def _():
    import subprocess
    # Run the real serve() loop with handle() replaced by one that always blows up on the first call.
    script = (
        "import sys, json\n"
        "sys.path.insert(0, %r)\n"
        "import server\n"
        "real = server.handle\n"
        "state = {'n': 0}\n"
        "def boom(req):\n"
        "    state['n'] += 1\n"
        "    if state['n'] == 1:\n"
        "        raise RuntimeError('planted')\n"
        "    return real(req)\n"
        "server.handle = boom\n"
        "server.serve()\n" % os.path.join(_svc_root(), "mcp_server"))
    lines = [json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}),
             json.dumps({"jsonrpc": "2.0", "id": 8, "method": "ping"})]
    done = subprocess.run([sys.executable, "-c", script], input="\n".join(lines) + "\n",
                          capture_output=True, text=True, encoding="utf-8", timeout=120)
    replies = [json.loads(l) for l in done.stdout.splitlines() if l.strip()]
    assert len(replies) == 2, (done.stdout, done.stderr[-1500:])
    assert replies[0]["id"] == 7 and replies[0]["error"]["code"] == -32603, replies[0]
    assert replies[1] == {"jsonrpc": "2.0", "id": 8, "result": {}}, replies[1]


@check("mcp-guard: arguments are checked against the tool schema (RBF-ARG-001), never RBF-INTERNAL")
def _():
    server = _svc_server()

    def call(name, args):
        return server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                              "params": {"name": name, "arguments": args}})

    cases = {
        "query-int": ("rb_docs_search", {"query": 123}, "query"),
        "limit-str": ("rb_docs_search", {"query": "x", "limit": "abc"}, "limit"),
        "limit-bool": ("rb_docs_search", {"query": "x", "limit": True}, "limit"),
        "no-query": ("rb_docs_search", {}, "query"),
        "no-task": ("rb_verify_receipt", {}, "task"),
        "unknown-key": ("rb_verify_receipt", {"task": "t", "bogus": 1}, "bogus"),
        "enum": ("rb_assets", {"action": "explode"}, "action"),
        "items": ("rb_check", {"scope": ["static", 4]}, "scope"),
        "huge": ("rb_docs_search", {"query": "a" * 3000000}, "query"),
    }
    for label, (tool, args, needle) in cases.items():
        reply = call(tool, args)
        assert reply["result"].get("isError") is True, (label, reply)
        text = reply["result"]["content"][0]["text"]
        payload = json.loads(text)
        assert payload["error"]["code"] == "RBF-ARG-001", (label, payload)
        assert needle in payload["error"]["message"], (label, payload)
        assert payload["error"].get("hint", "").startswith(tool), (label, payload)
        assert len(text) < 4000, (label, "an oversized input must not be echoed", len(text))
    schema = server.TOOLS["rb_verify_receipt"][1]
    assert schema.get("required") == ["task"], schema.get("required")
    # Union types and null optional arguments are accepted.
    with _isolated_home():  # a receipt is written: never into the real state folder
        ok = call("rb_verify_receipt", {"task": "t", "limitations": "one", "project": None})
    assert ok["result"].get("isError") is not True or "RBF-ARG" not in ok["result"]["content"][0]["text"], ok


# ---------------------------------------------------------------- receipts binding (C2)

@check("receipt-binding: a receipt naming project/scenario/revision the observation never recorded is capped")
def _():
    from rbforge import verification
    with _isolated_home():
        obs = _collect(project=None, scenario=None, console="[Server] ready")["observation_id"]
        bare = verification.receipt("no binding asked", observation_id=obs, playtest_performed=True,
                                    screenshot_inspected=True, save=False)
        assert bare["verification_level"] == "verified_playtest", bare["verification_level"]

        named = verification.receipt("bound claim", observation_id=obs, project="other-game",
                                     scenario="night-raid", revision="r9", playtest_performed=True,
                                     screenshot_inspected=True, save=False)
        assert named["verification_level"] == "playtest_observed_partial", named["verification_level"]
        assert named["evidence"]["binding"]["unbound"] == ["project", "scenario", "revision"], named["evidence"]
        assert named["evidence"]["observation_id"] == obs, "the observation is still referenced"
        notes = " ".join(named["limitations"])
        assert "unbound" in notes and "rb_collect_evidence" in notes, notes

        # Binding one field it did record, plus one it did not.
        obs2 = _collect(project="demo", scenario=None, console="[Server] ready")["observation_id"]
        half = verification.receipt("half", observation_id=obs2, project="demo", scenario="smoke",
                                    playtest_performed=True, screenshot_inspected=True, save=False)
        assert half["verification_level"] == "playtest_observed_partial", half["verification_level"]
        assert half["evidence"]["binding"]["unbound"] == ["scenario"], half["evidence"]["binding"]


# ---------------------------------------------------------------- docs search (C3, C9)

_SVC_DOCS = {
    "reference/engine/classes/TweenService.yaml":
        "name: TweenService\ntype: class\nmethods:\n  - name: TweenService:Create\n"
        "    description: Tween a part. Move the part, fade the part, part after part.\n",
    "reference/engine/classes/BasePart.yaml":
        "name: BasePart\ntype: class\nproperties:\n  - name: BasePart.Anchored\n"
        "    description: A part that is anchored. Every part has this. part part part.\n",
    "reference/engine/classes/SelectionPartLasso.yaml":
        "name: SelectionPartLasso\ntype: class\nproperties:\n  - name: SelectionPartLasso.Part\n"
        "    description: The part the lasso points at. part part.\n",
    "reference/engine/classes/MarketplaceService.yaml":
        "name: MarketplaceService\ntype: class\ncallbacks:\n  - name: MarketplaceService.ProcessReceipt\n"
        "    description: Handle a purchase.\n",
    "reference/engine/libraries/table.yaml":
        "name: table\ntype: library\nfunctions:\n  - name: table.create\n    description: Make a table.\n",
    "reference/engine/classes/Instance.yaml":
        "name: Instance\ntype: class\nmethods:\n  - name: Instance.new\n  - name: Instance:Create\n"
        "    description: Unrelated create. part.\n",
    "parts.md": "---\ntitle: Parts\n---\n# Parts\nA part is a part. Build with parts.\n",
    "physics.md": "---\ntitle: Physics\n---\n# Physics\nEvery part simulates. part part.\n",
    "building.md": "---\ntitle: Building\n---\n# Building\nPlace a part, then another part.\n",
    "ui/animation.md": "---\ntitle: UI animation\n---\n# Tweens\nUse TweenService to tween a part or a frame.\n",
}


def _svc_fake_docs(files=None):
    """A tiny creator-docs cache under the isolated RBFORGE_HOME; returns the cache root."""
    from rbforge import paths
    cache = paths.docs_cache_dir()
    for rel, text in (files or _SVC_DOCS).items():
        full = os.path.join(cache, "content", "en-us", *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)
    return cache


@check("docs-search: prose is scored per term, qualified names need their owner, punctuation is refused")
def _():
    from rbforge import docs
    from rbforge.errors import ForgeError
    with _isolated_home():
        _svc_fake_docs()
        prose = docs.search("how do I tween a part", limit=5)
        top = [r["path"].rsplit("/", 1)[-1] for r in prose["results"]]
        assert top and top[0] in ("TweenService.yaml", "animation.md"), top
        assert "TweenService.yaml" in top[:2], top
        assert not any("declares member" in " ".join(r["why"]) for r in prose["results"]), prose["results"]

        qualified = docs.search("TweenService:Create", limit=8)
        names = [r["path"].rsplit("/", 1)[-1] for r in qualified["results"]]
        assert names[0] == "TweenService.yaml", names
        for r in qualified["results"][1:]:
            assert "declares member Create" not in r["why"], ("member bonus without the owner", r)
        assert "table.yaml" not in names, names

        single = docs.search("ProcessReceipt", limit=3)
        assert single["results"][0]["path"].endswith("MarketplaceService.yaml"), single["results"]

        for bad in (".", "::", " - ", "?!"):
            try:
                docs.search(bad)
                raise AssertionError("accepted %r" % bad)
            except ForgeError as exc:
                assert exc.code == "RBF-ARG-001" and exc.hint and "docs search" in exc.hint, (bad, exc)


@check("docs-url: index pages drop /index and enum/datatype/library/global pages get their URL")
def _():
    from rbforge import docs
    base = "https://create.roblox.com/docs/"
    cases = {
        "content/en-us/players/index.md": base + "players",
        "content/en-us/index.md": base.rstrip("/"),
        "content/en-us/players/avatars.md": base + "players/avatars",
        "content/en-us/reference/engine/classes/Part.yaml": base + "reference/engine/classes/Part",
        "content/en-us/reference/engine/enums/KeyCode.yaml": base + "reference/engine/enums/KeyCode",
        "content/en-us/reference/engine/datatypes/CFrame.yaml": base + "reference/engine/datatypes/CFrame",
        "content/en-us/reference/engine/libraries/math.yaml": base + "reference/engine/libraries/math",
        "content/en-us/reference/engine/globals/LuaGlobals.yaml": base + "reference/engine/globals/LuaGlobals",
    }
    for rel, url in cases.items():
        assert docs._doc_url(rel) == url, (rel, docs._doc_url(rel))
    assert docs._doc_url("README.md") is None


@check("mcp-guard: docs search clamps limit and refuses oversized queries without echoing them")
def _():
    from rbforge import docs
    from rbforge.errors import ForgeError
    with _isolated_home():
        _svc_fake_docs()
        many = docs.search("part", limit=100000)
        assert len(many["results"]) <= docs.MAX_LIMIT, len(many["results"])
        assert docs.search("part", limit=-5)["results"], "a non-positive limit still returns one page"
        try:
            docs.search("x" * 3000000)
            raise AssertionError("a 3 MB query was accepted")
        except ForgeError as exc:
            assert exc.code == "RBF-ARG-001" and len(str(exc)) < 500, str(exc)[:300]
        clamped = docs.read("content/en-us/parts.md", max_chars=100000000)
        assert clamped["max_chars"] == docs.MAX_READ_CHARS, clamped["max_chars"]


# ---------------------------------------------------------------- docs refresh (C8) and state

@check("docs-refresh: a git timeout or missing git binary keeps the cache and records RBF-DOCS-003")
def _():
    import subprocess
    from rbforge import docs, paths
    with _isolated_home():
        cache = _svc_fake_docs({"a.md": "# A\n"})
        os.makedirs(os.path.join(cache, ".git", "info"))
        docs._write_sparse(cache)
        real_run, real_git = subprocess.run, docs._git
        for raised in (subprocess.TimeoutExpired(["git"], 600), FileNotFoundError("git vanished")):
            def fake_run(*a, **k):
                raise raised
            subprocess.run, docs._git = fake_run, (lambda: "git")
            try:
                fresh = docs.ensure(refresh=True)   # must not raise
            finally:
                subprocess.run, docs._git = real_run, real_git
            assert fresh["present"] is True, fresh
            err = docs.read_state().get("last_refresh_error") or {}
            assert err.get("code") == "RBF-DOCS-003", err
            assert os.path.isfile(os.path.join(cache, "content", "en-us", "a.md"))
        assert not [f for f in os.listdir(paths.home()) if f.endswith(".tmp")], os.listdir(paths.home())


@check("docs-refresh: a failed swap restores the old cache, and stale .old folders are swept")
def _():
    import types as _types
    from rbforge import docs
    from rbforge.errors import ForgeError
    with _isolated_home():
        cache = _svc_fake_docs({"a.md": "# old\n"})
        parent = os.path.dirname(cache)

        def fake_git(args, cwd=None, timeout=600):
            if args[0] == "clone":
                dest = os.path.join(args[-1], "content", "en-us")
                os.makedirs(dest, exist_ok=True)
                open(os.path.join(dest, "new.md"), "w").write("# new\n")
            return _types.SimpleNamespace(returncode=0, stdout="cafe\n", stderr="")

        real_git, real_replace = docs._run_git, os.replace

        def locked(src, dst):
            if os.path.basename(src).startswith(".creator-docs-stage-"):
                raise PermissionError("locked by another process")
            return real_replace(src, dst)

        docs._run_git, os.replace = fake_git, locked
        try:
            try:
                docs._clone_git(cache)
                raise AssertionError("a failed swap was reported as success")
            except ForgeError as exc:
                assert exc.code == "RBF-DOCS-004", exc
        finally:
            docs._run_git, os.replace = real_git, real_replace
        assert os.path.isfile(os.path.join(cache, "content", "en-us", "a.md")), "the old cache was lost"
        leftovers = [n for n in os.listdir(parent) if ".old-" in n or n.startswith(".creator-docs-stage-")]
        assert not leftovers, leftovers

        stale = cache + ".old-999999"
        os.makedirs(os.path.join(stale, "junk"))
        docs._run_git = fake_git
        try:
            info = docs._clone_git(cache)
        finally:
            docs._run_git = real_git
        assert info["commit"] == "cafe", info
        assert os.path.isfile(os.path.join(cache, "content", "en-us", "new.md"))
        assert not [n for n in os.listdir(parent) if ".old-" in n], os.listdir(parent)


@check("docs-refresh: a restore that meets a passing Windows lock still puts the old cache back")
def _():
    import types as _types
    from rbforge import docs
    from rbforge.errors import ForgeError
    with _isolated_home():
        cache = _svc_fake_docs({"a.md": "# old\n"})

        def fake_git(args, cwd=None, timeout=600):
            if args[0] == "clone":
                os.makedirs(os.path.join(args[-1], "content", "en-us"), exist_ok=True)
            return _types.SimpleNamespace(returncode=0, stdout="cafe\n", stderr="")

        real_git, real_replace = docs._run_git, os.replace
        restores = []

        def locked(src, dst):
            if os.path.basename(src).startswith(".creator-docs-stage-"):
                raise PermissionError(13, "the new cache stays locked")
            if ".old-" in os.path.basename(src) and len(restores) < 3:
                restores.append(src)  # what Defender does for a moment right after a rename
                raise PermissionError(13, "held for a moment")
            return real_replace(src, dst)

        docs._run_git, os.replace = fake_git, locked
        try:
            try:
                docs._clone_git(cache)
                raise AssertionError("a failed swap was reported as success")
            except ForgeError as exc:
                assert exc.code == "RBF-DOCS-004" and "existing cache was kept" in exc.hint, exc.hint
        finally:
            docs._run_git, os.replace = real_git, real_replace
        assert len(restores) == 3, restores
        assert os.path.isfile(os.path.join(cache, "content", "en-us", "a.md")), "the old cache was lost"


@check("paths: replace retries a transient lock, gives up after its bound, and never retries other errors")
def _():
    from rbforge import paths
    real = os.replace
    with tempdir() as d:
        src, dst = os.path.join(d, "a"), os.path.join(d, "b")
        open(src, "w").write("x")
        tries = []

        def flaky(a, b):
            tries.append(a)
            if len(tries) < 3:
                raise PermissionError(13, "locked")
            return real(a, b)
        os.replace = flaky
        try:
            paths.replace(src, dst, pause=0.01)
        finally:
            os.replace = real
        assert len(tries) == 3 and os.path.isfile(dst), tries

        tries.clear()

        def always(a, b):
            tries.append(a)
            raise PermissionError(13, "locked for good")
        os.replace = always
        try:
            try:
                paths.replace(dst, src, attempts=4, pause=0.01)
                raise AssertionError("a permanent lock was reported as success")
            except PermissionError:
                pass
        finally:
            os.replace = real
        assert len(tries) == 4, tries

        tries.clear()

        def missing(a, b):
            tries.append(a)
            raise FileNotFoundError(2, "gone")
        os.replace = missing
        try:
            try:
                paths.replace(dst, src, pause=0.01)
                raise AssertionError("a missing source was swallowed")
            except FileNotFoundError:
                pass
        finally:
            os.replace = real
        assert len(tries) == 1, "only a lock is worth waiting for: %r" % tries


@check("docs-read: no cache is RBF-DOCS-001, max_chars must be positive, a missed `around` is reported")
def _():
    from rbforge import docs
    from rbforge.errors import ForgeError
    with _isolated_home():
        try:
            docs.read("content/en-us/parts.md")
            raise AssertionError("read without a cache did not fail")
        except ForgeError as exc:
            assert exc.code == "RBF-DOCS-001" and "docs update" in (exc.hint or ""), exc
        _svc_fake_docs()
        for bad in (0, -5):
            try:
                docs.read("content/en-us/parts.md", max_chars=bad)
                raise AssertionError("max_chars=%s accepted" % bad)
            except ForgeError as exc:
                assert exc.code == "RBF-ARG-001", exc
        miss = docs.read("content/en-us/parts.md", around="no such phrase anywhere")
        assert miss["around_found"] is False and miss["content"].startswith("---"), miss
        hit = docs.read("content/en-us/parts.md", around="Build with")
        assert hit["around_found"] is True and "Build with" in hit["content"], hit


# ---------------------------------------------------------------- GLB geometry (C4)

def _svc_glb(doc, bin_bytes=None, json_override=None):
    import struct as _struct
    blob = json_override if json_override is not None else json.dumps(doc).encode("utf-8")
    blob += b" " * ((4 - len(blob) % 4) % 4)
    out = _struct.pack("<II", len(blob), 0x4E4F534A) + blob
    if bin_bytes is not None:
        bin_bytes += b"\x00" * ((4 - len(bin_bytes) % 4) % 4)
        out += _struct.pack("<II", len(bin_bytes), 0x004E4942) + bin_bytes
    return _struct.pack("<4sII", b"glTF", 2, 12 + len(out)) + out


def _svc_real_tri_doc(vertices=3):
    """One mesh, one non-indexed triangle list over a real BIN chunk."""
    size = vertices * 12
    doc = {"asset": {"version": "2.0"},
           "buffers": [{"byteLength": size}],
           "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": size}],
           "accessors": [{"bufferView": 0, "componentType": 5126, "type": "VEC3", "count": vertices}],
           "meshes": [{"name": "Tri", "primitives": [{"attributes": {"POSITION": 0}, "mode": 4}]}]}
    return doc, b"\x00" * size


@check("glb-geometry: a GLB without real triangle data is invalid and `assets check` exits 2")
def _():
    from rbforge import assets
    from rbforge_cli import main as cli_main
    good_doc, good_bin = _svc_real_tri_doc(3)
    cases = {
        "no-meshes": (_svc_glb({"foo": 1}), "mesh"),
        "empty-primitives": (_svc_glb({"asset": {}, "meshes": [{"primitives": []}]}), "triangle"),
        "count-not-multiple-of-3": (None, "multiple of 3"),
        "no-bin-chunk": (_svc_glb(dict(good_doc, accessors=[dict(good_doc["accessors"][0], count=30000)])), "BIN"),
        "accessor-past-view": (None, "bufferView"),
        "bad-utf8": (_svc_glb(None, json_override=b'{"asset": "\xff\xfe"}'), "UTF-8"),
    }
    four = dict(good_doc, accessors=[dict(good_doc["accessors"][0], count=4)],
                buffers=[{"byteLength": 48}], bufferViews=[{"buffer": 0, "byteOffset": 0, "byteLength": 48}])
    cases["count-not-multiple-of-3"] = (_svc_glb(four, b"\x00" * 48), "multiple of 3")
    past = dict(good_doc, accessors=[dict(good_doc["accessors"][0], count=300)])
    cases["accessor-past-view"] = (_svc_glb(past, good_bin), "bufferView")
    with tempdir() as root:
        for name, (blob, needle) in cases.items():
            path = os.path.join(root, name + ".glb")
            open(path, "wb").write(blob)
            report = assets.inspect_export(path)
            assert report["status"] == assets.STATUS_INVALID, (name, report)
            reason = " ".join(report.get("problems") or []) + " " + (report.get("error") or "")
            assert needle in reason, (name, reason)
            assert "within_limit" not in report or report["within_limit"] is False, (name, report)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = cli_main(["assets", "check", path])
            assert code == 2, (name, code, buf.getvalue()[:300])

        ok_path = os.path.join(root, "ok.glb")
        open(ok_path, "wb").write(_svc_glb(good_doc, good_bin))
        ok = assets.inspect_export(ok_path)
        assert ok["status"] == assets.STATUS_WITHIN and ok["triangles"] == 1, ok

        # Draco: accessors without plain bufferView data are legitimate, just not measurable here.
        draco = dict(good_doc, extensionsUsed=["KHR_draco_mesh_compression"],
                     accessors=[{"componentType": 5126, "type": "VEC3", "count": 3}])
        draco_path = os.path.join(root, "draco.glb")
        open(draco_path, "wb").write(_svc_glb(draco, good_bin))
        packed = assets.inspect_export(draco_path)
        assert packed["status"] == assets.STATUS_UNVERIFIED, packed
        assert "KHR_draco_mesh_compression" in " ".join(packed["problems"]), packed


# ---------------------------------------------------------------- map prover (C7)

@check("map-subprocess: one interpreter probes every module, and undecodable prover output is survived")
def _():
    import subprocess
    from rbforge import mapkit
    calls = []
    real_run = subprocess.run

    def fake_run(argv, **kw):
        calls.append(kw)
        return subprocess.CompletedProcess(argv, 1, "RBF-MISSING:scipy,PIL\n", "")
    mapkit.subprocess.run = fake_run
    try:
        missing = mapkit.missing_dependencies(python="py-fake")
    finally:
        mapkit.subprocess.run = real_run
    assert missing == ["scipy", "PIL"], missing
    assert len(calls) == 1, "the dependency probe spawned %d interpreters" % len(calls)
    for kw in calls:
        assert kw.get("encoding") == "utf-8" and kw.get("errors") == "replace", kw
        assert kw.get("stdin") is subprocess.DEVNULL, kw

    with tempdir() as root:
        skill = os.path.join(root, "roblox-map")
        os.makedirs(os.path.join(skill, "scripts"))
        os.makedirs(os.path.join(skill, "specs"))
        open(os.path.join(skill, "specs", "tiny.json"), "w").write("{}")
        open(os.path.join(skill, "scripts", "prove.py"), "w").write(
            "import sys, json\n"
            "out = sys.argv[sys.argv.index('--json') + 1]\n"
            "json.dump({'result': 'PASS', 'checks': []}, open(out, 'w'))\n"
            "sys.stdout.buffer.write(b'caf\\xe9 \\x81\\x8d\\xff done\\n')\n")
        run = mapkit.prove("tiny", configured=skill, python=sys.executable, probe=lambda p: [])
    assert run["ok"] is True and "done" in run["stdout_tail"], run


# ---------------------------------------------------------------- plugins (C10)

@check("plugin-match: whole names match, look-alikes do not, and an unreadable folder is skipped")
def _():
    from rbforge import plugins
    with tempdir() as root:
        lookalikes = ("AtmosphereEditor.rbxm", "SketchfabImporter.rbxm", "RoqerFan.rbxm",
                      "MyMcpPluginHelper.rbxm", "F3XClone-notreally.rbxm")
        real = ("Atmos v2.rbxm", "MCPPlugin.rbxmx", "MCPInspectorPlugin.rbxm", "Building Tools by F3X.rbxm",
                "Moon Animator 2.rbxm", "UI Labs.rbxm", "ForgeGUI.rbxm", "Sketch.rbxm")
        for name in lookalikes + real:
            open(os.path.join(root, name), "wb").close()
        os.makedirs(os.path.join(root, "Locked"))
        real_listdir = plugins.os.listdir

        def listdir(path):
            if os.path.basename(path) == "Locked":
                raise PermissionError("denied")
            return real_listdir(path)
        os.environ["RBFORGE_PLUGIN_DIR"] = root
        plugins.os.listdir = listdir
        try:
            info = plugins.status()
        finally:
            plugins.os.listdir = real_listdir
            os.environ.pop("RBFORGE_PLUGIN_DIR", None)
    detected = {d for k in info["known"] for d in k["detected_as"]}
    for name in lookalikes:
        assert name.rsplit(".", 1)[0] not in detected, (name, info["known"])
    ids = {k["id"] for k in info["known"]}
    assert ids == {"atmos", "robloxstudio_mcp", "f3x", "moonanimator", "uilabs", "forgegui", "sketch"}, ids
    assert info["unknown_count"] == len(lookalikes) + 1, info["unknown_count"]  # + the Locked folder itself


# ---------------------------------------------------------------- capabilities and types (C11)

@check("capabilities: a cache without a state file says its age is unknown, and scaffolding is described truly")
def _():
    from rbforge import capabilities
    with _isolated_home():
        _svc_fake_docs({"a.md": "# A\n"})
        matrix = capabilities.compute(studio_snapshot={"mcp_probe": {}, "mcp_launcher_found": False},
                                      toolchain={})
    note = matrix["docs_search"]["note"]
    assert "unknown" in note and "0h" not in note, note
    scaffold = matrix["scaffolding"]["note"]
    assert "tycoon templates" not in scaffold and "starter" in scaffold and "genre" in scaffold, scaffold


@check("types: RBFORGE_LUAU_DEFINITIONS naming a missing or empty file is an error that names the variable")
def _():
    from rbforge import types as types_mod
    from rbforge.errors import ForgeError
    old = os.environ.get("RBFORGE_LUAU_DEFINITIONS")
    with tempdir() as root:
        empty = os.path.join(root, "empty.d.luau")
        open(empty, "w").close()
        small = os.path.join(root, "small.d.luau")
        open(small, "w").write("-- definitions\n")
        try:
            for bad in (os.path.join(root, "missing.d.luau"), empty):
                os.environ["RBFORGE_LUAU_DEFINITIONS"] = bad
                try:
                    types_mod.discover(root)
                    raise AssertionError("accepted %s" % bad)
                except ForgeError as exc:
                    assert "RBFORGE_LUAU_DEFINITIONS" in exc.message and exc.code.startswith("RBF-TYPES"), exc
                st = types_mod.status()
                assert st["using"] is None and "RBFORGE_LUAU_DEFINITIONS" in st["source"], st
            os.environ["RBFORGE_LUAU_DEFINITIONS"] = small
            assert types_mod.discover(root) == (small, "env")
        finally:
            if old is None:
                os.environ.pop("RBFORGE_LUAU_DEFINITIONS", None)
            else:
                os.environ["RBFORGE_LUAU_DEFINITIONS"] = old


# ---------------------------------------------------------------- toolchain installer (C6)

@check("toolchain-ps1: documented exit codes reach the caller and the pins come from rokit.toml")
def _():
    import shutil
    import subprocess
    import tomllib
    shell = shutil.which("powershell") or shutil.which("pwsh")
    if not shell:
        return "skip: no PowerShell on this machine"
    script = os.path.join(_svc_root(), "tools", "install-toolchain.ps1")
    with tempdir() as root:
        os.makedirs(os.path.join(root, "tools"))
        copy = os.path.join(root, "tools", "install-toolchain.ps1")
        shutil.copyfile(script, copy)
        # No rokit.toml beside the copy: exit 4, even when the caller runs with Stop.
        parent = os.path.join(root, "parent.ps1")
        open(parent, "w").write("$ErrorActionPreference = 'Stop'\n& '%s'\nexit (100 + $LASTEXITCODE)\n" % copy)
        done = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", copy],
                              capture_output=True, text=True, timeout=120)
        assert done.returncode == 4, (done.returncode, done.stdout[-500:], done.stderr[-500:])
        assert "rokit.toml" in done.stderr, done.stderr[-500:]
        nested = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", parent],
                                capture_output=True, text=True, timeout=120)
        assert nested.returncode == 104, (nested.returncode, nested.stderr[-500:])
        # With the manifest: -ListPins prints exactly rokit.toml's [tools] and installs nothing.
        shutil.copyfile(os.path.join(_svc_root(), "rokit.toml"), os.path.join(root, "rokit.toml"))
        listed = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", copy, "-ListPins"],
                                capture_output=True, text=True, timeout=120)
        assert listed.returncode == 0, (listed.returncode, listed.stderr[-500:])
        # A native tool writing to stderr (rokit shims do) must not become a terminating error under Stop:
        # load the script's own helpers and drive them with one.
        noisy = os.path.join(root, "noisy.py")
        open(noisy, "w").write("import sys\nsys.stderr.write('warning on stderr\\n')\nprint('v1.2.3')\nsys.exit(3)\n")
        probe = os.path.join(root, "probe.ps1")
        open(probe, "w").write(
            "$ErrorActionPreference = 'Stop'\n"
            "$ast = [System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$null, [ref]$null)\n"
            "foreach ($f in $ast.FindAll({ $args[0] -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true)) {\n"
            "  if ($f.Name -in 'Get-NativeText', 'Invoke-Native') { Invoke-Expression $f.Extent.Text }\n"
            "}\n"
            "Write-Host ('text=' + (Get-NativeText '%s' @('%s')))\n"
            "$code = Invoke-Native '%s' @('%s')\n"
            "exit (50 + $code)\n" % (copy, sys.executable, noisy, sys.executable, noisy))
        driven = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", probe],
                                capture_output=True, text=True, timeout=120)
        assert driven.returncode == 53, (driven.returncode, driven.stdout[-500:], driven.stderr[-500:])
        assert "v1.2.3" in driven.stdout, driven.stdout[-500:]
    with open(os.path.join(_svc_root(), "rokit.toml"), "rb") as fh:
        pins = tomllib.load(fh)["tools"]
    shown = [l.strip() for l in listed.stdout.splitlines() if l.strip()]
    assert sorted(shown) == sorted("%s=%s" % kv for kv in pins.items()), shown
    text = open(script, encoding="utf-8").read()
    assert "Write-Error" not in text and "@7.7.1" not in text, "pins or terminating errors are back in the script"


@check("toolchain-ps1: an existing global pin moves to rokit.toml's version, a new tool is added, a current one is left")
def _():
    # rokit's real rules, as a stand-in on PATH: `add` refuses a tool the global manifest already names,
    # `update` refuses one it does not. The installer used to call only `add`, so old pins never moved.
    import shutil
    import subprocess
    shell = shutil.which("powershell")
    if not shell:
        return "skip: Windows PowerShell only"
    fake = """import os, re, sys
path = os.path.join(os.environ['USERPROFILE'], '.rokit', 'rokit.toml')
text = open(path).read()
open(path + '.log', 'a').write(' '.join(sys.argv[1:]) + '\\n')
if sys.argv[1] in ('add', 'update'):
    spec = sys.argv[-1]
    repo, version = spec.split('@')
    known = re.search(re.escape(repo) + '@[^"]+', text)
    if bool(known) != (sys.argv[1] == 'update'):
        sys.exit(1)
    text = text.replace(known.group(0), spec) if known else text + '%s = "%s"\\n' % (repo.split('/')[1], spec)
    open(path, 'w').write(text)
""".replace("\\\\n", "\\n")
    with tempdir() as root:
        home, bin_dir = os.path.join(root, "home"), os.path.join(root, "bin")
        for d in (os.path.join(root, "tools"), os.path.join(home, ".rokit"), bin_dir):
            os.makedirs(d)
        shutil.copyfile(os.path.join(_svc_root(), "tools", "install-toolchain.ps1"),
                        os.path.join(root, "tools", "install-toolchain.ps1"))
        open(os.path.join(root, "rokit.toml"), "w").write(
            '[tools]\nmoved = "o/moved@2.0.0"\nfresh = "o/fresh@1.0.0"\nkept = "o/kept@3.0.0"\n')
        manifest = os.path.join(home, ".rokit", "rokit.toml")
        open(manifest, "w").write('[tools]\nmoved = "o/moved@1.0.0"\nkept = "o/kept@3.0.0"\n')
        open(os.path.join(bin_dir, "fake.py"), "w").write(fake)
        for name in ("rokit", "moved", "fresh", "kept"):
            body = '"%s" "%s" %%*' % (sys.executable, os.path.join(bin_dir, "fake.py")) if name == "rokit" else "echo ok"
            open(os.path.join(bin_dir, name + ".cmd"), "w").write("@echo off\n%s\n" % body)
        env = dict(os.environ, USERPROFILE=home, PATH=bin_dir + os.pathsep + os.environ["PATH"], PSModulePath="")
        env.pop("HOME", None)
        env["HOMEDRIVE"], env["HOMEPATH"] = os.path.splitdrive(home)
        ran = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                              os.path.join(root, "tools", "install-toolchain.ps1")],
                             capture_output=True, text=True, timeout=120, env=env)
        assert ran.returncode == 0, (ran.stdout[-900:], ran.stderr[-500:])
        after, log = open(manifest).read(), open(manifest + ".log").read()
    assert '"o/moved@2.0.0"' in after and "@1.0.0\"\nkept" not in after, after
    assert '"o/fresh@1.0.0"' in after, after
    assert "o/kept" not in log, "a pin that is already right was touched: " + log

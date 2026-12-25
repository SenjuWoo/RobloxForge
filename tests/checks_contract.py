# Checks for install, health, agent wiring, docs search and evidence. Runs inside tests/run_tests.py's
# namespace: `check`, `tempdir`, `_isolated_home`, `_fake_user_home`, `_fake_studio`, `_cli`, `os`, `sys`,
# `json`, `re`, `base64`, `contextlib` are in scope. Studio is always a double, agent homes are always temporary.
import subprocess as _ct_sp

_CT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ct_write(path, text, newline="\n"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline=newline) as fh:
        fh.write(text)


def _ct_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def _ct_raises(code, call, *words):
    try:
        call()
    except err_mod.ForgeError as exc:
        assert exc.code == code, (exc.code, exc.message)
        for word in words:
            assert word in "%s %s" % (exc.message, exc.hint), (word, exc.message, exc.hint)
        return exc
    raise AssertionError("expected %s" % code)


@contextlib.contextmanager
def _ct_homes():
    """Temporary homes for every agent and for the forge; variables that name a real config are cleared."""
    saved = {k: os.environ.pop(k, None) for k in ("RBFORGE_KIMI_MCP", "KIMI_CODE_HOME")}
    try:
        with _fake_user_home() as home, _isolated_home():
            yield home
    finally:
        os.environ.update({k: v for k, v in saved.items() if v is not None})


@contextlib.contextmanager
def _ct_agent_clis(run):
    """hermes and claude are "installed" and every call to them goes to `run(argv)` -> (code, out, err)."""
    from rbforge import agents
    old = agents.paths.which, agents._run

    def fake(cmd, **_kw):
        code, out, err = run([os.path.basename(cmd[0])] + list(cmd[1:]))
        return type("R", (), {"returncode": code, "stdout": out, "stderr": err})()
    agents.paths.which, agents._run = (lambda name: "/bin/" + name), fake
    try:
        yield
    finally:
        agents.paths.which, agents._run = old


# ---------------------------------------------------------------- health

@check("contract: an unprobed Studio is reported as not probed, a failed handshake with the fix that fits")
def _():
    from rbforge import capabilities, doctor

    def snap(probe, enabled=True, **more):
        return dict({"studio_installed": True, "studio_process": {"running": True}, "studio_version": "0.1",
                     "mcp_launcher_found": True, "mcp_launcher_path": "x", "mcp_enabled_setting": {"enabled": enabled},
                     "mcp_probe": probe}, **more)

    def both(snapshot):
        text = doctor.render({"version": "x", "studio": snapshot, "mcp_probe": snapshot["mcp_probe"],
                              "docs": {"present": False}, "toolchain": {}, "agents": {}, "capabilities_by_status": {}})
        line = text[text.index("Studio MCP handshake"):]
        return capabilities.compute(snapshot)["official_studio_mcp"], line[:line.index("Creator docs")]

    entry, line = both(snap({"responding": None, "note": "probe skipped"}))
    assert entry["status"] == "installed" and "handshake did not" not in entry["note"], entry
    assert "--no-probe" in line, line
    # A detached run holds the connection: nobody passed --no-probe, and the job is the thing to wait for.
    entry, line = both(snap({"responding": None, "note": "probe skipped: detached run job-7 holds the Studio "
                                                         "connection"}, detached_job="job-7"))
    assert entry["status"] == "installed" and "job-7" in entry["fix"], entry
    assert "job-7" in line and "--no-probe" not in line, line
    # Asked and failed: the switch is the fix only when it is not already on.
    failed = {"responding": False, "error": {"code": "RBF-MCP-002", "message": "timed out"}}
    entry, line = both(snap(failed, enabled=True))
    assert entry["status"] == "unavailable" and "turn on" not in entry["fix"] + line, (entry, line)
    entry, line = both(snap(failed, enabled=None))
    assert "turn on" in entry["fix"] and "turn on" in line, (entry, line)


@check("contract: status says per agent whether Studio's own MCP server is registered, judged by what it starts")
def _():
    from rbforge import agents, doctor
    launcher = "%LOCALAPPDATA%\\Roblox\\mcp.bat"
    with _ct_homes() as home, _ct_agent_clis(lambda argv: (1, "", "not asked")):
        files = {".claude.json": json.dumps({"mcpServers": {}, "projects": {
                     "/a": {"mcpServers": {"Studio": {"command": "cmd.exe", "args": ["/c", launcher]}}}}}),
                 ".codex/config.toml": "[mcp_servers.anything]\ncommand = 'cmd.exe'\nargs = ['/c', '%s']\n" % launcher,
                 # The name alone proves nothing: this entry starts something else.
                 ".grok/config.toml": "[mcp_servers.Roblox_Studio]\ncommand = \"npx\"\nargs = [\"bridge\"]\n",
                 ".kimi-code/mcp.json": json.dumps({"mcpServers": {"s": {
                     "command": "/Applications/RobloxStudio.app/Contents/MacOS/StudioMCP", "enabled": False}}}),
                 ".hermes/config.yaml": "mcp_servers:\n  roblox-studio:\n    command: cmd.exe\n    args:\n"
                                        "    - /c\n    - '%s'\n" % launcher}
        for rel, text in files.items():
            _ct_write(os.path.join(home, *rel.split("/")), text)
        state = agents.status()
        got = {name: (entry.get("studio_mcp"), entry["configured"]) for name, entry in state.items()}
        assert got == {"hermes": (True, False), "claude": (True, False), "codex": (True, False),
                       "grok": (False, False), "kimi": (True, False)}, got
        assert "1 project" in state["claude"]["studio_mcp_note"], state["claude"]
        assert "disabled" in state["kimi"]["studio_mcp_note"], state["kimi"]
        report = doctor.collect(probe=False)
        _ct_write(os.path.join(home, ".claude.json"), json.dumps({"mcpServers": {
            "gw": {"command": "gw.exe", "env": {"ROBLOX_FORGE_ROOT": "x"}}}}))
        _ct_write(os.path.join(home, ".grok", "config.toml"),
                  "[mcp_servers.gw]\ncommand = 'gw.exe'\n[mcp_servers.gw.env]\nROBLOX_FORGE_ROOT = 'x'\n")
        _ct_write(os.path.join(home, ".kimi-code", "mcp.json"), json.dumps({"mcpServers": {
            "gw": {"command": "gw.exe", "env": {"ROBLOX_FORGE_ROOT": "x"}}}}))
        _ct_write(os.path.join(home, ".hermes", "config.yaml"),
                  "mcp_servers:\n  gw:\n    command: gw.exe\n    env:\n      ROBLOX_FORGE_ROOT: x\n")
        for name, entry in agents.status(["claude", "grok", "kimi", "hermes"]).items():
            assert entry["studio_mcp"] is None and entry["studio_mcp_note"] == "on demand via gw", (name, entry)
            assert entry["reachable_via"] == "gw" and entry["configured"] is False, (name, entry)
        assert not doctor.collect(probe=False)["studio_mcp_fix"], "on demand is the wanted wiring, not a fault"
        _ct_write(os.path.join(home, ".grok", "config.toml"),
                  "[mcp_servers.gw]\ncommand = 'gw.exe'\nenabled = false\n[mcp_servers.gw.env]\nROBLOX_FORGE_ROOT = 'x'\n")
        _ct_write(os.path.join(home, ".hermes", "config.yaml"),
                  "mcp_servers:\n  gw:\n    command: gw.exe\n    enabled: false\n    env:\n      ROBLOX_FORGE_ROOT: x\n")
        for name, entry in agents.status(["grok", "hermes"]).items():
            assert entry["studio_mcp"] is False and "reachable_via" not in entry, (name, "a gateway that is off", entry)
    assert "Quick connect" in report["studio_mcp_fix"], report["studio_mcp_fix"]
    text = doctor.render(report)
    assert "grok not registered" in text and "codex registered" in text and "Quick connect" in text, text


@check("contract: doctor names missing type definitions, with the command only where luau-lsp can use them")
def _():
    from rbforge import doctor, types
    with _ct_homes(), tempdir() as project:
        old = os.environ.pop("RBFORGE_LUAU_DEFINITIONS", None)
        try:
            missing = types.readiness(project)
            assert missing["ready"] is False and missing["fix"] == "rbforge types fetch", missing
            assert "fix" not in types.readiness(project, luau_lsp=False)
            _ct_write(types.cached_path(), "not the pinned file")
            assert "--force" in types.readiness(project)["fix"], types.readiness(project)
            own = os.path.join(project, "globalTypes.d.luau")
            _ct_write(own, "-" * 2048)
            assert types.readiness(project)["ready"] is True, types.readiness(project)
            os.environ["RBFORGE_LUAU_DEFINITIONS"] = os.path.join(project, "gone")
            assert types.readiness(project)["ready"] is False, "a bad override must not fail the doctor"
            assert "Roblox type definitions" in doctor.render(doctor.collect(probe=False))
        finally:
            os.environ.pop("RBFORGE_LUAU_DEFINITIONS", None)
            if old is not None:
                os.environ["RBFORGE_LUAU_DEFINITIONS"] = old


# ---------------------------------------------------------------- agent wiring

@check("contract: Codex and Grok wiring keeps every other byte, and disconnect gives the file back")
def _():
    from rbforge import agents
    import tomllib
    bodies = {
        "plain": "model = \"x\"\n\n[mcp_servers.other]\ncommand = \"keep.exe\"\n",
        "crlf": "model = \"x\"\r\n\r\n[mcp_servers.other]\r\ncommand = \"keep.exe\"\r\n",
        "bom and no final newline": "\ufeffmodel = \"\u00e9\u2713\"\n[tui]\ntheme = \"dark\" # mine",
        "nan": "ratio = nan\n[a]\nb = 1.10\n",
        "our name in a comment": "# robloxforge goes here one day\n[mcp_servers.other]\ncommand = \"a\"\n",
        "empty": "",
    }
    for agent in ("codex", "grok"):
        for label, body in bodies.items():
            with _ct_homes() as home:
                cfg = os.path.join(home, "." + agent, "config.toml")
                _ct_write(cfg, body, newline="")
                before = _ct_bytes(cfg)
                assert agents.status(agent)[agent]["configured"] is False, (agent, label)
                assert agents.disconnect(agent)["result"] == "nothing to remove", (agent, label)
                assert "added" in agents.connect(agent)["result"], (agent, label)
                state = agents.status(agent)[agent]
                assert state["configured"] is True and state["enabled"] is False, (agent, label, state)
                wired = _ct_bytes(cfg)
                assert wired.startswith(before), (agent, label)
                assert (b"\r\n" in wired) == (b"\r\n" in before) and b"\r\r" not in wired, (agent, label)
                assert agents.connect(agent)["result"] == "already configured" and _ct_bytes(cfg) == wired
                agents.disconnect(agent)
                assert _ct_bytes(cfg).rstrip(b"\r\n") == before.rstrip(b"\r\n"), (agent, label, _ct_bytes(cfg))
                tomllib.loads(_ct_bytes(cfg).decode("utf-8-sig"))


@check("contract: a sub-table, a comment or a quoted name does not break Codex and Grok disconnect")
def _():
    from rbforge import agents
    import tomllib
    ours = "[mcp_servers.robloxforge] # mine\ncommand = \"py\"\nargs = [\"s.py\"]\n"
    after = "\n# note about the next table\n[mcp_servers.other]\ncommand = \"keep.exe\"\n"
    cases = {
        "approvals Codex wrote": ours + "\n[mcp_servers.robloxforge.tools.rb_check]\napproval_mode = \"approve\"\n",
        "env table": ours + "[mcp_servers.robloxforge.env]\nA = \"1\"\n",
        "quoted": ours.replace(".robloxforge]", ".\"robloxforge\"]"),
    }
    for agent in ("codex", "grok"):
        for label, block in cases.items():
            with _ct_homes() as home:
                cfg = os.path.join(home, "." + agent, "config.toml")
                _ct_write(cfg, "model = \"x\"\n" + block + after)
                assert "removed" in agents.disconnect(agent)["result"], (agent, label)
                text = _ct_bytes(cfg).decode("utf-8")
                assert tomllib.loads(text) == {"model": "x", "mcp_servers": {"other": {"command": "keep.exe"}}}, text
                assert "# note about the next table\n[mcp_servers.other]" in text, (agent, label, text)
        # What an older disconnect left behind: a server without a command. It is not wiring, and connect repairs it.
        with _ct_homes() as home:
            cfg = os.path.join(home, "." + agent, "config.toml")
            _ct_write(cfg, "[mcp_servers.robloxforge.tools.rb_check]\napproval_mode = \"approve\"\n")
            state = agents.status(agent)[agent]
            assert state["configured"] is False and "repairs" in state["note"], state
            agents.connect(agent)
            assert agents.status(agent)[agent]["configured"] is True, _ct_bytes(cfg)


@check("contract: a Codex or Grok config that cannot be edited safely is refused and left as it was")
def _():
    from rbforge import agents
    entry = "{ command = \"py\", args = [\"s.py\"] }"
    cases = {
        "not TOML": (b"model = \n", ("connect", "disconnect")),
        "not UTF-8": (b"model = \"\xff\xfe\"\n", ("connect", "disconnect")),
        "inline table": (("mcp_servers = { robloxforge = %s }\n" % entry).encode(), ("disconnect",)),
        "inline table of others": (b"mcp_servers = { other = { command = \"a\" } }\n", ("connect",)),
        "our header inside a string": (b"note = '''\n[mcp_servers.robloxforge]\n'''\n[mcp_servers.robloxforge]\n"
                                       b"command = \"py\"\n", ("disconnect",)),
    }
    for agent in ("codex", "grok"):
        for label, (body, actions) in cases.items():
            for action in actions:
                with _ct_homes() as home:
                    cfg = os.path.join(home, "." + agent, "config.toml")
                    os.makedirs(os.path.dirname(cfg))
                    with open(cfg, "wb") as fh:
                        fh.write(body)
                    code, out = _cli("agent", action, agent)
                    assert code == 1 and out[agent]["error"]["code"] == "RBF-AGENT-004", (agent, label, action, out)
                    assert "nothing was changed" in out[agent]["error"]["hint"], out
                    assert _ct_bytes(cfg) == body, (agent, label, action)
                    assert agents.status(agent)[agent]["configured"] in (True, False)


@check("contract: agent connect and disconnect report what happened, and a failure is a non-zero exit")
def _():
    failing = lambda argv: (1, "", "boom from the CLI")
    with _ct_homes() as home:
        claude, hermes = os.path.join(home, ".claude.json"), os.path.join(home, ".hermes", "config.yaml")
        kimi = os.path.join(home, ".kimi-code", "mcp.json")

        def wire(on):
            _ct_write(claude, json.dumps({"mcpServers": {"robloxforge": {"command": "py"}} if on else {}}))
            _ct_write(hermes, "mcp_servers:\n  %s:\n    command: py\n" % ("robloxforge" if on else "other"))

        wire(True)
        with _ct_agent_clis(failing):
            for name in ("claude", "hermes"):
                code, out = _cli("agent", "disconnect", name)
                assert code == 1 and out[name]["ok"] is False and "boom" in out[name]["error"]["message"], (name, out)
        with _ct_agent_clis(lambda argv: wire(False) or (0, "", "")):
            assert _cli("agent", "disconnect", "claude")[0] == 0
        calls = []
        with _ct_agent_clis(lambda argv: calls.append(argv) or (0, "", "")):
            for name in ("claude", "hermes"):
                code, out = _cli("agent", "disconnect", name)
                assert code == 0 and out[name]["result"] == "nothing to remove", (name, out)
        assert calls == [], "a CLI was started to remove what is not there: %r" % calls

        # Added but not switched off is not what `connect` promises.
        with _ct_agent_clis(lambda argv: (1, "", "no such key") if "config" in argv else (0, "Saved", "")):
            code, out = _cli("agent", "connect", "hermes")
            assert code == 1 and "enabled false" in out["hermes"]["error"]["hint"], out

        # One broken config fails the command; the other agents are still wired, an absent one is only skipped.
        _ct_write(kimi, "{ not json")
        _ct_write(os.path.join(home, ".codex", "config.toml"), "")
        with _ct_agent_clis(lambda argv: (0, "Saved", "")):
            code, out = _cli("agent", "connect", "all")
        assert code == 1 and out["kimi"]["ok"] is False and "result" in out["codex"] and "skipped" in out["grok"], out
        os.remove(kimi)
        with _ct_agent_clis(lambda argv: (0, "Saved", "")):
            assert _cli("agent", "connect", "all")[0] == 0


@check("contract: a skill folder that is not ours blocks the install with exit 5 and a fix that works")
def _():
    from rbforge import skills
    with tempdir() as root, _isolated_home():
        orig = dict(skills._ROOTS)
        skills._ROOTS.clear()
        skills._ROOTS["sbx"] = ("RBFORGE_SBX_SKILLS", (root,))
        try:
            mine = os.path.join(root, "roblox-game-development")
            _ct_write(os.path.join(mine, "SKILL.md"), "my own notes")
            code, out = _cli("skills", "install", "sbx")
            assert code == 5 and "blocked before any change" in out["sbx"], (code, out)
            fix = skills.status()["sbx"]["fix"]
            assert mine in fix and "move or rename" in fix, fix
            # Doing what the fix says leads to a current install.
            os.rename(mine, os.path.join(root, "my-notes"))
            code, out = _cli("skills", "install", "sbx")
            assert code == 0 and skills.status()["sbx"]["current"] is True, (code, out)
        finally:
            skills._ROOTS.clear()
            skills._ROOTS.update(orig)


# ---------------------------------------------------------------- evidence and receipts

def _ct_image(blank):
    """A JPEG header for a 1600x900 frame, with as many bytes as a flat or a detailed picture has."""
    sof = b"\xff\xd8\xff\xc0\x00\x11\x08" + (900).to_bytes(2, "big") + (1600).to_bytes(2, "big") + b"\x03" + b"\x00" * 9
    return sof + b"\x11" * (12000 if blank else 300000)


@contextlib.contextmanager
def _ct_studio(raw=None, console="[Server] ready", passed=True):
    """live.Session and live.server_test as doubles, so the CLI and the MCP tools run their real path."""
    from rbforge import live
    base = _fake_studio(console=console)

    class Session(base):
        def call_content(self, tool, args):
            if raw is None:
                return [], False, "no image"
            return [{"type": "image", "mimeType": "image/jpeg", "data": base64.b64encode(raw).decode()}], False, ""
    old = live.Session, live.server_test
    live.Session = Session
    live.server_test = lambda *a, **k: {"result": "PASS" if passed else "FAIL", "passed": passed}
    try:
        with _isolated_home():
            yield
    finally:
        live.Session, live.server_test = old


@check("contract: evidence, a look at the image, then receipt reaches verified_playtest from the CLI")
def _():
    labels = ("--project", "demo", "--scenario", "first loop", "--revision", "abc")
    with _ct_studio(_ct_image(blank=False)):
        code, seen = _cli("evidence", "--test", "smoke.luau", "RbforgeTest", *labels)
        assert code == 0 and seen["tests"][0]["passed"] is True, (code, seen)
        shot = seen["screenshots"][0]
        assert os.path.isfile(shot["artifact"]) and shot["verified_image"] is True, shot
        for part in (shot["artifact"], shot["sha256"], seen["observation_id"], '"first loop"'):
            assert part in seen["next"], (part, seen["next"])
        base = ("receipt", "loop works", "--observation", seen["observation_id"]) + labels

        code, rec = _cli(*base)
        assert code == 4 and rec["verification_level"] == "playtest_observed_partial", (code, rec)
        code, err = _cli(*base, "--inspected", "0" * 64)
        assert code == 2 and shot["sha256"] in err["error"]["hint"], (code, err)
        code, rec = _cli(*base, "--inspected", "SHA256:" + shot["sha256"].upper(), "--claim", "played it",
                         "--claim", "core_loop_exists", "--limitation", "one player only")
        assert code == 0 and rec["verification_level"] == "verified_playtest", (code, rec)
        assert rec["evidence"]["visual_inspection"]["artifact_sha256"] == shot["sha256"], rec["evidence"]
        assert rec["claimed_checks"] == ["core_loop_exists"] and rec["claimed_other"] == ["played it"], rec
        assert "one player only" in rec["limitations"], rec["limitations"]
        # Left out a label the observation was recorded with: the receipt names it, and does not deny the run.
        code, rec = _cli("receipt", "x", "--observation", seen["observation_id"], "--project", "demo",
                         "--revision", "abc")
        said = " ".join(rec["limitations"])
        assert code == 4 and "scenario recorded as 'first loop'" in said and "no observation" not in said, (code, said)

    with _ct_studio(_ct_image(blank=False), passed=False):
        code, seen = _cli("evidence", "--test", "smoke.luau")
        assert code == 1, (code, seen)
        code, rec = _cli("receipt", "x", "--observation", seen["observation_id"])
        assert code == 2 and rec["verification_level"] == "playtested_with_errors", (code, rec)
    with _isolated_home():
        code, rec = _cli("receipt", "x", "--observation", "obs-ffff")
        assert code == 4 and any("obs-ffff" in note for note in rec["limitations"]), rec["limitations"]


@check("capture: a blank frame taken while the display sleeps names the display, not a covered window")
def _():
    from rbforge import capture
    view = [{"name": "a", "position": [0.0, 10.0, 10.0], "look": [0.0, 0.0, 0.0]}]
    had = getattr(capture, "display_state", None)
    try:
        for state, asleep in (("off", True), ("on", False), ("dimmed", False), (None, False)):
            capture.display_state = lambda state=state: state
            with tempdir() as d, _ct_studio(_ct_image(blank=True)):
                S, _calls = _capture_session(_EDIT_STATE, [_ct_image(blank=True)])
                rep = capture.capture_views(view, d, session_factory=S, front=False, sleep=lambda s: None)
                seen = _cli("evidence")[1]
            for said in (rep["views"][0]["error"], seen["capture_error"]):
                assert "blank" in said and ("display is off" in said) == asleep, (state, said)
                assert ("covered or minimized" in said) != asleep, (state, said)

        def asked():
            raise AssertionError("the display is asked about blank frames only")
        capture.display_state = asked
        with tempdir() as d:
            S, _calls = _capture_session(_EDIT_STATE, [_ct_image(blank=False)])
            rep = capture.capture_views(view, d, session_factory=S, front=False, sleep=lambda s: None)
        assert rep["captured"] == 1, rep
    finally:
        if had is None:
            del capture.display_state
        else:
            capture.display_state = had
    # The real call: read only, no exception; a machine without a display to report answers None.
    assert had() in ("on", "off", "dimmed", None) if os.name == "nt" else had() is None


@check("contract: a blank frame is never an image, for the CLI and for the MCP tools")
def _():
    sys.path.insert(0, os.path.join(_CT_ROOT, "mcp_server"))
    import server
    collect, receipt = server.TOOLS["rb_collect_evidence"][0], server.TOOLS["rb_verify_receipt"][0]
    with _ct_studio(_ct_image(blank=True)):
        code, seen = _cli("evidence", "--test", "smoke.luau")
        assert code == 1 and "blank" in seen["capture_error"] and "--inspected" not in seen["next"], (code, seen)
        digest = seen["screenshots"][0]["sha256"]
        code, err = _cli("receipt", "x", "--observation", seen["observation_id"], "--inspected", digest)
        assert code == 2 and err["error"]["code"] == "RBF-VERIFY-001", (code, err)
        assert _cli("evidence", "--test", "smoke.luau", "--no-capture")[0] == 0, "nothing asked for is missing"
        out = collect({"test_path": "smoke.luau"})
        assert out["capture"]["status"] == "failed" and "blank" in out["capture"]["error"], out["capture"]
        rec = receipt({"task": "x", "observation_id": out["observation_id"], "screenshot_inspected": True})
        assert rec["verification_level"] == "playtest_observed_partial", rec["verification_level"]
        assert rec["screenshot_captured"] is False and any("blank" in n for n in rec["limitations"]), rec
    with _ct_studio(_ct_image(blank=False)):
        out = collect({"test_path": "smoke.luau"})
        assert "screenshot_inspected" in out["next"], out["next"]
        args = {"task": "x", "observation_id": out["observation_id"]}
        assert receipt(dict(args))["verification_level"] == "playtest_observed_partial"
        rec = receipt(dict(args, screenshot_inspected=True))
        assert rec["verification_level"] == "verified_playtest", rec
        assert rec["evidence"]["visual_inspection"]["artifact_sha256"] == out["screenshots"][0]["sha256"]


@check("contract: every MCP tool has a CLI command, and a listing or an error costs the caller no extra bytes")
def _():
    sys.path.insert(0, os.path.join(_CT_ROOT, "mcp_server"))
    import rbforge_cli
    import server
    command = {"rb_docs_search": "docs", "rb_docs_read": "docs", "rb_docs_update": "docs",
               "rb_project_analyze": "project", "rb_vertical_slice_plan": "plan",
               "rb_architecture_review": "review", "rb_security_review": "review", "rb_traps_review": "review",
               "rb_collect_evidence": "evidence", "rb_verify_receipt": "receipt", "rb_toolchain_status": "tools",
               "rb_studio_probe": "probe", "rb_studio_push": "push"}
    rbforge_cli.build_parser()
    for name in server.TOOLS:
        assert command.get(name, name[len("rb_"):]) in rbforge_cli._COMMANDS, "%s has no CLI command" % name

    def call(name, **arguments):
        reply = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": name, "arguments": arguments}})["result"]
        return reply.get("isError", False), reply["content"][0]["text"]
    failed, text = call("rb_studio_probe")
    assert not failed and len(text.encode("utf-8")) < 8192, len(text)
    assert all("params" not in p for p in json.loads(text)["probes"]), text[:300]
    assert text == json.dumps(json.loads(text), separators=(",", ":"), ensure_ascii=False), "padded result"
    failed, text = call("rb_assets", action="check")
    assert failed and json.loads(text)["error"]["code"] == "RBF-ARG-001", text


# ---------------------------------------------------------------- docs

_CT_DOCS = {
    "reference/engine/classes/Instance.yaml":
        "name: Instance\ntype: class\ninherits: []\nmethods:\n  - name: Instance:FindFirstChild\n    parameters:\n"
        "      - name: recursive\n        type: boolean\n",
    "reference/engine/classes/BasePart.yaml":
        "name: BasePart\ntype: class\ninherits:\n  - Instance\ndescendants:\n  - Part\nproperties:\n"
        "  - name: BasePart.Anchored\n    description: Two anchored parts never fire Touched.\n"
        "events:\n  - name: BasePart.Touched\n    description: Fires on contact.\n",
    "reference/engine/classes/FormFactorPart.yaml":
        "name: FormFactorPart\ntype: class\ninherits:\n  - BasePart\nproperties: []\n",
    "reference/engine/classes/Part.yaml":
        "name: Part\ntype: class\ninherits:\n  - FormFactorPart\nproperties:\n  - name: Part.Shape\n",
    "reference/engine/classes/BodyPartDescription.yaml":
        "name: BodyPartDescription\ntype: class\ninherits:\n  - Instance\nproperties:\n"
        "  - name: BodyPartDescription.TouchedTwice\n",
    "reference/engine/datatypes/Instance.yaml":
        "name: Instance\ntype: datatype\nconstructors:\n  - name: Instance.new\n",
    "reference/engine/datatypes/Color3.yaml":
        "name: Color3\ntype: datatype\nconstructors:\n  - name: Color3.fromRGB\n    parameters:\n"
        "      - name: red\nconstants:\n  - name: Color3.zero\nmath_operations:\n  - name: '*'\n",
    "parts/index.md": "---\ntitle: Parts\n---\n# Parts\n" + "A part. " * 2000 + "The end.\n",
}


@contextlib.contextmanager
def _ct_docs():
    from rbforge import docs, paths
    with _isolated_home():
        for rel, text in _CT_DOCS.items():
            _ct_write(os.path.join(paths.docs_cache_dir(), "content", "en-us", *rel.split("/")), text)
        yield docs


@check("contract: docs search finds the class that declares an inherited member, constructors and constants")
def _():
    with _ct_docs() as docs:
        def top(query):
            return [(r["title"], " ".join(r["why"])) for r in docs.search(query)["results"]]

        hits = top("Part.Touched")
        assert [h[0] for h in hits[:2]] == ["BasePart", "Part"], hits
        assert "declares member Touched (inherited by Part)" in hits[0][1], hits
        assert "inherits Touched from BasePart" in hits[1][1], hits
        found = docs.search("Part:FindFirstChild")["results"][0]
        assert found["path"].endswith("classes/Instance.yaml"), found
        assert top("BasePart.Touched")[0] == ("BasePart", top("BasePart.Touched")[0][1])
        assert top("Part.Nothing")[0][0] == "Part", "an unknown member still finds its class"
        for query in ("fromRGB", "Color3.fromRGB", "Color3.zero"):
            assert top(query)[0][0] == "Color3" and "declares member" in top(query)[0][1], (query, top(query))
        assert "declares member" not in str(top("recursive")), "a method's parameter is not a member"


@check("contract: a docs index written by an older forge is rebuilt, though the docs commit is the same")
def _():
    with _ct_docs() as docs:
        docs.write_state(commit="abc")
        docs.build_index(force=True)
        with open(docs._index_path(), encoding="utf-8") as fh:
            index = json.load(fh)
        for stale in (dict(index, format=None), dict(index, commit="older"), ["not an index"]):
            if isinstance(stale, dict):
                stale["documents"] = [dict(d, members=[], inherits=[]) for d in index["documents"]]
            with open(docs._index_path(), "w", encoding="utf-8") as fh:
                json.dump(stale, fh)
            assert docs.search("Part.Touched")["results"][0]["title"] == "BasePart", stale


@check("contract: docs read reaches every part of a page, starts at the declaration and takes the site's names")
def _():
    page = "content/en-us/parts/index.md"
    with _ct_docs() as docs:
        whole, at = "", 0
        while at is not None:
            code, got = _cli("docs", "read", page, "--max-chars", "7000", "--offset", str(at))
            assert code == 0 and got["offset"] == at and got["size"] > 16000, got
            whole, at = whole + got["content"], got.get("next_offset")
        assert whole == _CT_DOCS["parts/index.md"] and got["truncated"] is True, len(whole)
        assert _cli("docs", "read", page, "--max-chars", "50000")[1]["truncated"] is False

        for around in ("Touched", "BasePart.Touched", "Part.Touched", "touched"):
            got = docs.read("reference/engine/classes/BasePart", around=around)
            assert got["content"].startswith("  - name: BasePart.Touched"), (around, got["content"][:80])
        assert "never fire" in docs.read("reference/engine/classes/BasePart", around="never fire Touched")["content"]

        for name in ("https://create.roblox.com/docs/parts", "https://create.roblox.com/docs/en-us/parts?a=1#b",
                     "parts", "parts/", "parts/index", "parts/index.md", page):
            assert docs.read(name)["path"] == page, name
        url = docs.search("Color3")["results"][0]["url"]
        assert docs.read(url)["path"].endswith("datatypes/Color3.yaml"), url

        assert docs.read("BasePart")["path"].endswith("classes/BasePart.yaml")
        assert docs.read("Color3")["path"].endswith("datatypes/Color3.yaml")
        assert docs.read("basepart")["url"].endswith("/classes/BasePart"), "the real spelling, whatever was typed"
        code, out = _cli("docs", "read", "no/such/page")
        assert code == 3 and out["error"]["code"] == "RBF-DOCS-005", (code, out)
        for argv in (("read", page, "--limit", "5"), ("search", "Part", "--max-chars", "5"), ("status", "--limit", "5"),
                     ("read", page, "--offset", "999999"), ("read", page, "--offset", "-1"),
                     ("read", page, "--offset", "5", "--around", "part")):
            code, out = _cli("docs", *argv)
            assert code == 2 and out["error"]["code"] == "RBF-ARG-001", (argv, code, out)
        assert len(_cli("docs", "search", "part", "--limit", "2")[1]["results"]) == 2


# ---------------------------------------------------------------- install scripts and launcher

def _ct_powershell():
    from shutil import which
    return which("powershell.exe") if os.name == "nt" else None


@check("contract: the toolchain installer runs a downloaded rokit only when its sha256 matches the pin")
def _():
    import hashlib
    import pathlib
    import zipfile
    shell = _ct_powershell()
    if not shell:
        return "skip: Windows PowerShell only"
    script = os.path.join(_CT_ROOT, "tools", "install-toolchain.ps1")
    with tempdir() as d:
        release = os.path.join(d, "release.zip")
        with zipfile.ZipFile(release, "w") as z:
            z.writestr("rokit.exe", "stand-in")
        good = hashlib.sha256(_ct_bytes(release)).hexdigest()
        probe = os.path.join(d, "probe.ps1")
        _ct_write(probe, "param($Script, $Url, $Sha, $Folder)\n$ErrorActionPreference = 'Stop'\n"
                         "$ast = [System.Management.Automation.Language.Parser]::ParseFile($Script, [ref]$null,"
                         " [ref]$null)\n"
                         "foreach ($f in $ast.FindAll({ $args[0] -is [System.Management.Automation.Language."
                         "FunctionDefinitionAst] }, $true)) {\n"
                         "  if ($f.Name -eq 'Get-RokitRelease') { Invoke-Expression $f.Extent.Text }\n}\n"
                         "try { $exe = Get-RokitRelease $Url $Sha $Folder } catch { Write-Host $_;"
                         " exit 7 }\n"
                         "Write-Host ([IO.File]::ReadAllText($exe))\n")
        for sha, want_code, want_text in ((good, 0, "stand-in"), ("0" * 64, 7, good)):
            folder = os.path.join(d, "out-%d" % want_code)
            os.makedirs(folder)
            ran = _ct_sp.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", probe, script,
                              pathlib.Path(release).as_uri(), sha, folder], capture_output=True, text=True,
                             timeout=120, env=dict(os.environ, PSModulePath=""))
            assert ran.returncode == want_code and want_text in ran.stdout, (ran.returncode, ran.stdout, ran.stderr)
            assert os.path.exists(os.path.join(folder, "rokit")) == (want_code == 0), "unpacked before the check"

        # No rokit, no release for this processor, no cargo: exit 4 and the one thing to do. Home is temporary.
        home, copy = os.path.join(d, "home"), os.path.join(d, "forge", "tools", "install-toolchain.ps1")
        _ct_write(copy, _ct_bytes(script).decode("ascii"), newline="")
        _ct_write(os.path.join(d, "forge", "rokit.toml"), "[tools]\nnone = \"o/none@1.0.0\"\n")
        os.makedirs(home)
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("HOME", "PROCESSOR_ARCHITEW6432", "PATH")}
        env.update(USERPROFILE=home, HOMEDRIVE=os.path.splitdrive(home)[0], HOMEPATH=os.path.splitdrive(home)[1],
                   PATH=os.path.dirname(shell), PROCESSOR_ARCHITECTURE="other", PSModulePath="")
        ran = _ct_sp.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", copy], capture_output=True,
                         text=True, timeout=120, env=env)
        assert ran.returncode == 4 and "rokit/releases" in ran.stderr, (ran.returncode, ran.stdout, ran.stderr)
        assert not os.path.exists(os.path.join(home, ".rokit")), "installed something without a rokit"


@check("contract: Install.ps1 -Toolchain also fetches the type definitions the typecheck needs")
def _():
    shell = _ct_powershell()
    if not shell:
        return "skip: Windows PowerShell only"
    ran = _ct_sp.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(_CT_ROOT, "Install.ps1"),
                      "-DryRun", "-Toolchain"], capture_output=True, text=True, timeout=120, cwd=_CT_ROOT,
                     env=dict(os.environ, PSModulePath=""))
    out = ran.stdout
    assert ran.returncode == 0 and "types fetch" in out, (ran.returncode, out[-600:], ran.stderr[-300:])
    assert out.index("install-toolchain.ps1") < out.index("types fetch") < out.index("doctor"), out


@check("contract: the POSIX launcher finds a Python that is only called python3, and reports none as JSON")
def _():
    from shutil import which
    from rbforge import __version__
    git = which("git")
    sh = which("sh") or (git and os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "sh.exe"))
    if not sh or not os.path.isfile(sh):
        return "skip: no POSIX shell on this machine"
    launcher = os.path.join(_CT_ROOT, "rbforge").replace(os.sep, "/")
    real = sys.executable.replace(os.sep, "/")
    with tempdir() as d:
        def run(**stubs):
            """The launcher with a PATH of these stubs only; `dirname` is the one other program it calls."""
            bin_dir = os.path.join(d, "-".join(stubs) or "none")
            for name, body in dict(stubs, dirname='p="$1"; echo "${p%/*}"').items():
                _ct_write(os.path.join(bin_dir, name), "#!/bin/sh\n%s\n" % body)
                os.chmod(os.path.join(bin_dir, name), 0o755)
            env = {k: v for k, v in os.environ.items() if k != "UABS_PYTHON"}
            # The shell itself puts its own folders on PATH under MSYS, so PATH is set inside it.
            unix = _ct_sp.run([sh, "-c", 'cd "$1" && pwd', "sh", bin_dir.replace(os.sep, "/")], capture_output=True,
                              text=True, timeout=60).stdout.strip()
            return _ct_sp.run([sh, "-c", 'PATH="$1"; export PATH; shift; . "$0"', launcher, unix, "--version"],
                              capture_output=True, text=True, timeout=60, env=env)
        works = 'exec "%s" "$@"' % real
        for stubs in ({"python3": works}, {"python": "exit 9", "python3": works},
                      {"python": works, "python3": "exit 9"}):
            ran = run(**stubs)
            assert ran.returncode == 0 and ran.stdout.strip() == "rbforge %s" % __version__, (stubs, ran)
        ran = run()
        assert ran.returncode == 4 and json.loads(ran.stdout)["error"]["code"] == "RBF-TOOLS-001", ran


@check("receipt: a hand-edited observation verifies nothing and crashes nothing")
def _():
    import time
    from rbforge import verification
    with _isolated_home():
        path = verification._observations_path()
        good = {"recorded_at": time.time(), "provenance": "tool", "studio_id": "s", "tests": [], "screenshots": []}
        for field, bad in (("tests", 5), ("tests", ["x"]), ("screenshots", 5), ("screenshots", {"a": 1}),
                           ("screenshots", [{"verified_image": True}]), ("untested", 5), ("capture_error", 5),
                           ("console_errors", "x"), ("recorded_at", "soon")):
            _ct_write(path, json.dumps({"obs-x": dict(good, **{field: bad})}))
            assert verification.load_observation("obs-x") is None, (field, bad)
            verification.receipt("t", observation_id="obs-x", save=False)
        _ct_write(path, json.dumps({"obs-x": good}))
        assert verification.load_observation("obs-x"), "a sound record still loads"

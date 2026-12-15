# Checks for agent MCP wiring by config file. Runs inside tests/run_tests.py's namespace: `check`,
# `tempdir`, `_isolated_home`, `os`, `json` are in scope. Never touches a real agent config.


@contextlib.contextmanager
def _kimi_file(text=None):
    """A Kimi mcp.json in a temp folder, named through RBFORGE_KIMI_MCP; backups go to a temp home."""
    with tempdir() as d, _isolated_home():
        cfg = os.path.join(d, "mcp.json")
        if text is not None:
            with open(cfg, "w", encoding="utf-8") as fh:
                fh.write(text)
        old = os.environ.get("RBFORGE_KIMI_MCP")
        os.environ["RBFORGE_KIMI_MCP"] = cfg
        try:
            yield cfg
        finally:
            if old is None:
                os.environ.pop("RBFORGE_KIMI_MCP", None)
            else:
                os.environ["RBFORGE_KIMI_MCP"] = old


@check("kimi: connect adds only our server, disabled; status reads the file; disconnect restores the bytes")
def _():
    from rbforge import agents
    original = json.dumps({"mcpServers": {"other": {"command": "keep.exe", "args": ["-x"],
                                                    "env": {"K": "v"}}},
                           "theme": "dark"}, indent=2) + "\n"
    with _kimi_file(original) as cfg:
        before = open(cfg, "rb").read()
        assert agents.status("kimi")["kimi"]["configured"] is False
        result = agents.connect("kimi")
        assert "enabled: false" in result["result"], result
        data = json.load(open(cfg, encoding="utf-8"))
        ours = data["mcpServers"]["robloxforge"]
        assert ours["enabled"] is False and ours["args"][-1].endswith("mcp_server/server.py"), ours
        assert data["mcpServers"]["other"] == {"command": "keep.exe", "args": ["-x"], "env": {"K": "v"}}
        assert data["theme"] == "dark"
        st = agents.status("kimi")["kimi"]
        assert st["configured"] is True and st["enabled"] is False and st["path"] == cfg, st
        assert agents.connect("kimi")["result"] == "already configured"
        agents.disconnect("kimi")
        assert open(cfg, "rb").read() == before, "disconnect left more than our entry changed"
        assert agents.disconnect("kimi")["result"] == "nothing to remove"


@check("kimi: no file yet is created; a file that is not JSON is refused and left as it was")
def _():
    from rbforge import agents
    with _kimi_file() as cfg:
        agents.connect("kimi")
        assert list(json.load(open(cfg, encoding="utf-8"))["mcpServers"]) == ["robloxforge"]
    with _kimi_file("{ not json") as cfg:
        result = agents.connect("kimi")
        assert result["error"]["code"] == "RBF-AGENT-004", result
        assert open(cfg, encoding="utf-8").read() == "{ not json"
        assert agents.status("kimi")["kimi"]["configured"] is False


@check("kimi: KIMI_CODE_HOME and the older ~/.kimi home are where the config is looked for")
def _():
    from rbforge import agents
    saved = {k: os.environ.get(k) for k in ("RBFORGE_KIMI_MCP", "KIMI_CODE_HOME")}
    os.environ.pop("RBFORGE_KIMI_MCP", None)
    try:
        with tempdir() as d:
            os.environ["KIMI_CODE_HOME"] = d
            assert agents._kimi_config() == os.path.join(d, "mcp.json")
        os.environ.pop("KIMI_CODE_HOME", None)
        assert agents._kimi_config().endswith(os.path.join(".kimi-code", "mcp.json")) or \
            agents._kimi_config().endswith(os.path.join(".kimi", "mcp.json"))
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

"""Agent integration: connect and disconnect the forge's own MCP server in the agents on this PC, and
report what each agent has: this server (`configured`) and Studio's official one (`studio_mcp`).

Studio's server is Roblox's registration, made from Studio (`studio.QUICK_CONNECT`); it is reported
here, never written. An agent with its own CLI for this (Hermes, Claude) is wired through that CLI;
Codex, Grok and Kimi by editing their config file.

Every edit: parse, build the new text, prove that everything else in it is unchanged, back up,
replace atomically. A file that cannot be read is refused, not guessed at. Repeated connect is a no-op.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

from . import paths, studio
from .errors import ForgeError

PROVIDERS = ("hermes", "claude", "codex", "grok", "kimi")


def _mentions(text):
    """True when output names OUR server. Deliberately does NOT match
    'roblox-studio'/'roblox_studio' - that is the official Studio MCP, a
    different registration, and conflating the two would report the forge
    as configured on machines that only ever added the official one."""
    if not text:
        return False
    return "robloxforge" in text.lower()


# ------------------------------------------------------------------ helpers

def _run(cmd, timeout=120, feed=None):
    """feed: stdin text for CLIs that prompt (e.g. hermes mcp add's Y/n).

    Without a feed, stdin is closed: inside the MCP server it is the JSON-RPC stream, and a child
    that read it would swallow requests. Output is decoded as UTF-8 with replacement, so a CLI that
    prints an emoji cannot raise UnicodeDecodeError past this function.
    """
    kwargs = {"input": feed} if feed is not None else {"stdin": subprocess.DEVNULL}
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, **kwargs)
    except (OSError, subprocess.SubprocessError) as exc:
        return type("R", (), {"returncode": 1, "stdout": "", "stderr": str(exc)})()


# The forge's own MCP registration. Every provider wires it DISABLED so the
# rb_* tool schemas do not ride along in unrelated sessions; users flip
# it on for Roblox work (see README "Token discipline").
FORGE_SERVER = "robloxforge"


def _forge_argv():
    """[python, <repo>/mcp_server/server.py] resolved from THIS checkout,
    so a clone anywhere works. Forward slashes: valid in Windows argv AND
    valid inside TOML basic strings (backslashes would need escaping and
    `\\U` in `C:\\Users` is a unicode escape that bricks codex's config)."""
    script = os.path.join(paths.REPO_ROOT, "mcp_server", "server.py")
    return [_stable_python().replace("\\", "/"), script.replace("\\", "/")]


def _stable_python():
    """An interpreter that outlives the process that wrote the config.

    The MCP server is stdlib-only, so any Python 3 runs it. `sys.executable` alone pinned whatever
    launched `connect`: run from an agent app's private venv it wrote that venv's python.exe into the
    agent config, the app replaced the venv on its next update and the server went dead (field report,
    2026-11-23). Order: UABS_PYTHON (the machine's shared runtime), the base interpreter behind a venv,
    then sys.executable.
    """
    shared = os.environ.get("UABS_PYTHON")
    if shared and os.path.isfile(shared):
        return shared
    if sys.prefix != sys.base_prefix:
        base = getattr(sys, "_base_executable", None)
        if base and os.path.isfile(base) and os.path.normcase(base) != os.path.normcase(sys.executable or ""):
            return base
        for cand in (os.path.join(sys.base_prefix, "python.exe"), os.path.join(sys.base_prefix, "bin", "python3")):
            if os.path.isfile(cand):
                return cand
    return sys.executable or "python"


def _toml_block(name, argv):
    """A TOML table for one stdio MCP server. argv MUST be forward-slashed."""
    safe = [a.replace("\\", "/") for a in argv]
    return ('\n[mcp_servers.%s]\ncommand = "%s"\nargs = ["%s"]\n'
            "enabled = false\n" % (name, safe[0], safe[1]))


def _toml_remove(text, name):
    """`text` without the named server: its table, its sub-tables ([mcp_servers.NAME.env], the
    [mcp_servers.NAME.tools.*] approvals Codex adds) and the blank line `connect` put before it.

    Line-based, so the rest of the file keeps its comments and layout. A line that only looks like a
    header (inside a multi-line string) can fool it: callers compare the parsed result.
    """
    header = re.compile(r"\s*\[\[?\s*mcp_servers\s*\.\s*(['\"]?)%s\1\s*[\].]" % re.escape(name))
    out, held, skipping = [], [], False
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("["):
            ours = bool(header.match(line))
            if ours and not skipping and out and not out[-1].strip():
                out.pop()
            if not ours:
                out += held
            held, skipping = [], ours
        if not skipping:
            out.append(line)
        elif stripped and not stripped.startswith("#"):
            held = []
        else:
            held.append(line)  # comments and blank lines right above the next table belong to that table
    return "".join(out + held)


def _toml_parse(text):
    import tomllib
    return tomllib.loads(text.lstrip("\ufeff"), parse_float=str)  # floats as text: nan never equals nan


def _toml_read(cfg):
    """(text, parsed) of a config file; the text keeps its line ends."""
    try:
        with open(cfg, encoding="utf-8", newline="") as handle:
            text = handle.read()
        return text, _toml_parse(text)
    except (OSError, ValueError) as exc:  # a bad encoding and a TOML error are both ValueErrors
        raise ForgeError("RBF-AGENT-004", "cannot read %s as TOML: %s" % (cfg, exc),
                         hint="nothing was changed; fix the place it names, then run the command again")


def _table(data, key):
    """data[key] when it is a table, else {}."""
    found = data.get(key) if isinstance(data, dict) else None
    return found if isinstance(found, dict) else {}


def _toml_others(data, name):
    """Everything a parsed config says apart from one server: what an edit must leave equal."""
    rest = {k: v for k, v in data.items() if k != "mcp_servers"}
    servers = {k: v for k, v in _table(data, "mcp_servers").items() if k != name}
    return dict(rest, mcp_servers=servers) if servers else rest


def _argv(entry):
    """[command, *args] of one server entry, whatever shape its args have."""
    args = entry.get("args") or []
    return [str(a) for a in [entry.get("command") or ""] + (args if isinstance(args, list) else [args])]


def _gateway(servers):
    """(name, carries more) of the entry that makes the forge reachable without its own entry; (None, False) if none.

    A tool gateway is one server that starts project tools when asked. It is recognised by the ROBLOX_FORGE_ROOT it
    is given, and Studio's server can sit behind it too, so neither costs anything in a chat without Roblox work. An
    entry that launches `mcp_server/server.py` is the forge itself under another name and carries nothing else.
    """
    found = {}
    for name, entry in servers.items():
        if name == FORGE_SERVER or not isinstance(entry, dict) or _switched_off(entry):
            continue
        if "mcp_server/server.py" in " ".join(_argv(entry)).replace("\\", "/"):
            found.setdefault(False, name)
        elif "ROBLOX_FORGE_ROOT" in "%s %s" % (entry.get("env") or "", entry.get("command")):
            found.setdefault(True, name)
    return found.get(True in found), True in found


def _switched_off(entry):
    """Hermes entries arrive as YAML text in `command`, the others as parsed tables."""
    return (entry.get("enabled") is False or entry.get("disabled") is True
            or re.search(r"(?mi)^\s*enabled:\s*(?:false|no|off)\b", str(entry.get("command"))) is not None)


def _studio_mcp(servers):
    """Is Studio's official MCP server among these entries, judged by what they start?"""
    hits = [e for e in servers.values() if isinstance(e, dict) and studio.starts_official_mcp(_argv(e))]
    out = {"studio_mcp": bool(hits)}
    if hits and all(e.get("enabled") is False for e in hits):
        out["studio_mcp_note"] = "registered but disabled"
    return _behind(out, _gateway(servers))


def _behind(out, gateway):
    """Mark what a gateway makes reachable. What it carries is in its own config, so Studio's server is not
    claimed, and not reported as missing either."""
    name, carries_more = gateway
    if name:
        out["reachable_via"] = name
        if carries_more and out["studio_mcp"] is False:
            out.update(studio_mcp=None, studio_mcp_note="on demand via %s" % name)
    return out


def _which(name):
    return paths.which(name)


def _atomic_write(path, text, newline=None):
    """Replace `path` with `text` through a sibling temp file.

    Agent configs are rewritten by the agents themselves while they run (Claude Code rewrites
    ~/.claude.json constantly), so an in-place `open(path, "w")` that is interrupted, or interleaved
    with the agent's own write, leaves a truncated file. os.replace is all-or-nothing. A config that is
    a link into a dotfiles folder stays a link: its target is what gets replaced.
    """
    path = os.path.realpath(path) if os.path.islink(path) else path
    tmp = "%s.rbforge-%d.tmp" % (path, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8", newline=newline) as handle:
            handle.write(text)
        paths.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# ------------------------------------------------------------- provider CLIs

def _tail(done):
    return ((done.stderr or "").strip() or (done.stdout or "").strip() or "it printed nothing")[-300:]


def _ask_cli(cmd):
    """Status from an agent's own `mcp list`, for a config file that is missing or unreadable."""
    done = _run(cmd)
    return {"configured": _mentions(done.stdout), "detail": (done.stdout or done.stderr).strip()[-300:],
            "studio_mcp": studio.starts_official_mcp(done.stdout) if done.returncode == 0 else None}


def _remove_by_cli(agent, cmd, status, code):
    """Remove our entry through the agent's CLI, then look again: the exit code is not the config."""
    if not (status() or {}).get("configured"):
        return "nothing to remove"
    done = _run(cmd)
    if (status() or {}).get("configured"):
        raise ForgeError(code, "%s is still registered in %s: %s" % (FORGE_SERVER, agent, _tail(done)),
                         hint="run it yourself: %s %s" % (agent, " ".join(cmd[1:])))
    return "removed via `%s mcp remove`" % agent


def _hermes():
    exe = _which("hermes")

    def installed():
        return bool(exe)

    def status(_cfg=None):
        if not exe:
            return None
        # The config file answers in a millisecond; `hermes mcp list` starts the whole CLI (8 s
        # measured). The CLI is asked only when no config file can be read.
        for cfg in _hermes_configs():
            try:
                with open(cfg, encoding="utf-8", errors="replace") as handle:
                    blocks = _yaml_servers(handle.read())
            except OSError:
                continue
            servers = {name: {"command": block, "enabled": not re.search(r"(?m)^\s*enabled:\s*false\b", block)}
                       for name, block in blocks.items()}
            return dict(_studio_mcp(servers), configured=FORGE_SERVER in blocks, path=cfg)
        return _ask_cli([exe, "mcp", "list"])

    def connect(_cfg=None):
        st = status()
        if st and st["configured"]:
            return "already configured"
        argv = _forge_argv()
        # `hermes mcp add` prompts "Enable all tools? [Y/n]" interactively;
        # pipe 'y' or it cancels silently.
        done = _run([exe, "mcp", "add", FORGE_SERVER, "--command", argv[0],
                     "--args", *argv[1:]], timeout=180, feed="y\n")
        if "Saved" not in (done.stdout or ""):
            raise ForgeError(
                "RBF-AGENT-002", "hermes mcp add did not save the server",
                hint="run manually: hermes mcp add %s --command %s --args \"%s\" "
                     "(answer Y at the tool-enable prompt), then: "
                     "hermes config set mcp_servers.%s.enabled false "
                     "(off by default; enable for Roblox sessions)"
                     % (FORGE_SERVER, argv[0], argv[1], FORGE_SERVER))
        off = [exe, "config", "set", "mcp_servers.%s.enabled" % FORGE_SERVER, "false"]
        done = _run(off)
        if done.returncode != 0:
            raise ForgeError("RBF-AGENT-002", "hermes has the server but did not switch it off: %s" % _tail(done),
                             hint="run: hermes " + " ".join(off[1:]))
        return "added via `hermes mcp add`, disabled by default"

    def disconnect(_cfg=None):
        return _remove_by_cli("hermes", [exe, "mcp", "remove", FORGE_SERVER], status, "RBF-AGENT-002")

    return {"installed": installed, "status": status, "connect": connect, "disconnect": disconnect}


def _claude():
    exe = _which("claude")

    def installed():
        return bool(exe)

    def status(_cfg=None):
        if not exe:
            return None
        cfg_file = os.path.join(os.path.expanduser("~"), ".claude.json")
        # `connect` registers at user scope, which is the top-level `mcpServers` of ~/.claude.json.
        # `claude mcp list` health-checks every configured server first (5-32 s measured), so it is
        # asked only when that file cannot be read.
        data = _claude_config(cfg_file)
        if data is None:
            out = _ask_cli([exe, "mcp", "list"])
        else:
            servers = _table(data, "mcpServers")
            out = dict(_studio_mcp(servers), configured=FORGE_SERVER in servers, path=cfg_file)
            # `claude mcp add` without a scope registers for one project folder.
            local = sum(_studio_mcp(_table(p, "mcpServers"))["studio_mcp"]
                        for p in _table(data, "projects").values())
            if local and not out["studio_mcp"]:
                out.update(studio_mcp=True, studio_mcp_note="registered in %d project folder(s) only" % local)
        if not out["configured"]:
            _behind(out, _claude_proxy(cfg_file))
        return out

    def connect(_cfg=None):
        st = status()
        if st and st["configured"]:
            return "already configured"
        argv = _forge_argv()
        # user scope so it is not tied to one project directory
        if not _run([exe, "mcp", "add", "--scope", "user", FORGE_SERVER,
                     "--", *argv]).returncode == 0:
            raise ForgeError("RBF-AGENT-003", "claude mcp add failed",
                             hint="run manually: claude mcp add --scope user %s -- %s"
                                  % (FORGE_SERVER, " ".join(argv)))
        # Claude has no global off-switch: seed every known project entry
        # (and future sessions inherit from these) with the disable array.
        # New directories start enabled - documented in README.
        cfg_file = os.path.join(os.path.expanduser("~"), ".claude.json")
        try:
            n = _claude_disable_everywhere(cfg_file)
            return ("added via `claude mcp add --scope user`; disabled in %d "
                    "known project(s) - toggle on per-session with /mcp" % n)
        except (OSError, ValueError):
            return "added via `claude mcp add --scope user` (could not auto-disable)"

    def disconnect(_cfg=None):
        return _remove_by_cli("claude", [exe, "mcp", "remove", "-s", "user", FORGE_SERVER], status,
                              "RBF-AGENT-003")

    return {"installed": installed, "status": status, "connect": connect, "disconnect": disconnect}


def _claude_config(cfg_file):
    """~/.claude.json parsed, or None when it cannot be read as a JSON object."""
    try:
        with open(cfg_file, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _hermes_configs():
    """Hermes config files that exist. HERMES_HOME, when set, is the only home asked."""
    env = os.environ.get("HERMES_HOME")
    homes = [env] if env else [os.path.join(paths.local_appdata(), "hermes"),
                               os.path.join(os.path.expanduser("~"), ".hermes")]
    return [cfg for cfg in (os.path.join(home, "config.yaml") for home in homes) if os.path.isfile(cfg)]


def _yaml_servers(text):
    """{name: its block as text} for the top-level `mcp_servers:` mapping of a YAML document.

    Hermes writes block-style YAML, so the direct children of `mcp_servers:` are the lines at the
    first indent below it. No YAML parser ships with Python, and none is needed for this.
    """
    out, indent, inside, name = {}, None, False, None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        depth = len(line) - len(line.lstrip(" "))
        if depth == 0:
            inside = line.split("#")[0].strip() == "mcp_servers:"
            indent = None
            continue
        if not inside:
            continue
        if indent is None:
            indent = depth
        if depth == indent:
            name = line.strip().split(":")[0].strip("'\"")
            out[name] = ""
        elif name is not None:
            out[name] += line + "\n"
    return out


def _claude_proxy(cfg_file):
    """`_gateway` over Claude's user and project servers. Read-only."""
    data = _claude_config(cfg_file)
    tables = [_table(data, "mcpServers")]
    tables += [_table(p, "mcpServers") for p in _table(data, "projects").values()]
    return next((found for found in map(_gateway, tables) if found[0]), (None, False))


def _claude_disable_everywhere(cfg_file):
    """Add the forge to every known project's disabledMcpServers; returns how many changed.

    Backed up first, then replaced atomically: ~/.claude.json holds every project's history and
    settings, and Claude Code writes it while it runs.
    """
    _backup(cfg_file)
    with open(cfg_file, encoding="utf-8") as handle:
        data = json.load(handle)
    n = 0
    for proj in (data.get("projects") or {}).values():
        if not isinstance(proj, dict):
            continue
        arr = proj.setdefault("disabledMcpServers", [])
        if FORGE_SERVER not in arr:
            arr.append(FORGE_SERVER)
            n += 1
    if n:
        _atomic_write(cfg_file, json.dumps(data, indent=2))
    return n


def _toml_agent(name, turn_on):
    """An agent that keeps its servers as [mcp_servers.NAME] tables in ~/.<name>/config.toml."""
    cfg = os.path.join(os.path.expanduser("~"), "." + name, "config.toml")

    def installed():
        # The agent creates this folder on first run; no folder means no agent to wire.
        return os.path.isdir(os.path.dirname(cfg))

    def read():
        return _toml_read(cfg) if os.path.isfile(cfg) else ("", {})

    def wired(data):
        # Codex keeps [mcp_servers.NAME.tools.*] approvals; left alone they are a server without a command.
        return "command" in _table(_table(data, "mcp_servers"), FORGE_SERVER)

    def status():
        if not installed():
            return None
        try:
            data = read()[1]
        except ForgeError as exc:
            return {"configured": False, "path": cfg, "note": exc.message, "studio_mcp": None}
        servers = _table(data, "mcp_servers")
        out = dict(_studio_mcp(servers), configured=wired(data), path=cfg)
        if out["configured"]:
            out["enabled"] = servers[FORGE_SERVER].get("enabled") is not False
            if not out["enabled"]:
                out["detail"] = "off by default; to use it: %s" % turn_on
        elif FORGE_SERVER in servers:
            out["note"] = "a leftover %s entry has no command; rbforge agent connect %s repairs it" % (
                FORGE_SERVER, name)
        return out

    def save(text, new, keep, by_hand):
        """Write `new` when it parses, has our server or not as `keep` says, and changes nothing else."""
        try:
            after = _toml_parse(new)
            safe = wired(after) == keep and (keep or FORGE_SERVER not in _table(after, "mcp_servers")) and \
                _toml_others(after, FORGE_SERVER) == _toml_others(_toml_parse(text), FORGE_SERVER)
            why = "the entry is written in a form this command does not edit"
        except ValueError as exc:
            safe, why = False, str(exc)
        if not safe:
            raise ForgeError("RBF-AGENT-004", "cannot edit %s: %s" % (cfg, why),
                             hint="nothing was changed; by hand: " + by_hand)
        _backup(cfg)
        _atomic_write(cfg, new, newline="")

    def connect():
        text, data = read()
        if wired(data):
            return "already configured"
        block = _toml_block(FORGE_SERVER, _forge_argv())
        by_hand = "add this table: " + "; ".join(block.split("\n")[1:-1])
        if "\r\n" in text:
            block = block.replace("\n", "\r\n")
        save(text, _toml_remove(text, FORGE_SERVER) + block, True, by_hand)
        return "added [mcp_servers.%s] (enabled = false) to %s (backup saved); %s for Roblox sessions" % (
            FORGE_SERVER, cfg, turn_on)

    def disconnect():
        text, data = read()
        if FORGE_SERVER not in _table(data, "mcp_servers"):
            return "nothing to remove"
        save(text, _toml_remove(text, FORGE_SERVER), False, "delete %s under mcp_servers" % FORGE_SERVER)
        return "removed %s from %s (other entries untouched; backup saved)" % (FORGE_SERVER, cfg)

    return {"installed": installed, "status": status, "connect": connect, "disconnect": disconnect}


def _codex():
    return _toml_agent("codex", "set enabled = true")


def _grok():
    return _toml_agent("grok", "grok mcp enable %s" % FORGE_SERVER)


def _kimi_config():
    """Kimi Code's user-level MCP file: RBFORGE_KIMI_MCP, then $KIMI_CODE_HOME/mcp.json, then
    ~/.kimi-code/mcp.json; an older Kimi CLI home (~/.kimi) only when that is the one that exists."""
    env = os.environ.get("RBFORGE_KIMI_MCP")
    if env:
        return paths.expand(env)
    home = os.environ.get("KIMI_CODE_HOME")
    if home:
        return os.path.join(paths.expand(home), "mcp.json")
    user = os.path.expanduser("~")
    current, older = os.path.join(user, ".kimi-code"), os.path.join(user, ".kimi")
    base = older if (not os.path.isdir(current) and os.path.isdir(older)) else current
    return os.path.join(base, "mcp.json")


def _read_json_config(cfg):
    """The parsed file, {} when it does not exist; RBF-AGENT-004 when it exists and is not a JSON
    object, because rewriting a file we cannot read would drop the user's other servers."""
    if not os.path.isfile(cfg):
        return {}
    try:
        with open(cfg, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise ForgeError("RBF-AGENT-004", "cannot read %s as JSON: %s" % (cfg, exc),
                         hint="fix or move the file, then run: rbforge agent connect kimi")
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        raise ForgeError("RBF-AGENT-004", "%s is not an MCP config object" % cfg,
                         hint="expected {\"mcpServers\": {...}}; fix the file, then retry")
    return data


def _kimi():
    """Kimi Code: the documented `mcpServers` map in mcp.json, written like Claude's but by file.

    The entry is added with `"enabled": false` (Kimi's own switch), so the rb_* schemas do not ride
    along in unrelated sessions (DECISIONS #2). Only our key is ever added or removed; every other
    server and every other top-level key is written back unchanged.
    """
    def installed():
        return os.path.isdir(os.path.dirname(_kimi_config()))

    def status(cfg=None):
        cfg = cfg or _kimi_config()
        if not os.path.isdir(os.path.dirname(cfg)):
            return None
        try:
            servers = _read_json_config(cfg).get("mcpServers") or {}
        except ForgeError as exc:
            return {"configured": False, "path": cfg, "note": exc.message, "studio_mcp": None}
        entry = servers.get(FORGE_SERVER)
        out = dict(_studio_mcp(servers), configured=isinstance(entry, dict), path=cfg)
        if isinstance(entry, dict):
            out["enabled"] = bool(entry.get("enabled", True))
            out["detail"] = "off by default; set \"enabled\": true in %s for Roblox sessions" % cfg
        return out

    def connect(cfg=None):
        cfg = cfg or _kimi_config()
        data = _read_json_config(cfg)
        servers = data.setdefault("mcpServers", {})
        if FORGE_SERVER in servers:
            return "already configured"
        argv = _forge_argv()
        servers[FORGE_SERVER] = {"command": argv[0], "args": argv[1:], "enabled": False}
        _backup(cfg)
        os.makedirs(os.path.dirname(cfg), exist_ok=True)
        _atomic_write(cfg, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        if FORGE_SERVER not in (_read_json_config(cfg).get("mcpServers") or {}):
            raise ForgeError("RBF-AGENT-004", "wrote %s but our entry is not in it" % cfg,
                             hint="restore the backup from %s and report this" % paths.backups_dir())
        return ("added mcpServers.%s (enabled: false) to %s (backup saved); set \"enabled\": true "
                "for Roblox sessions" % (FORGE_SERVER, cfg))

    def disconnect(cfg=None):
        cfg = cfg or _kimi_config()
        if not os.path.isfile(cfg):
            return "nothing to remove"
        data = _read_json_config(cfg)
        servers = data.get("mcpServers") or {}
        if FORGE_SERVER not in servers:
            return "nothing to remove"
        _backup(cfg)
        del servers[FORGE_SERVER]
        _atomic_write(cfg, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        return "removed mcpServers.%s from %s (other servers untouched; backup saved)" % (FORGE_SERVER, cfg)

    return {"installed": installed, "status": status, "connect": connect, "disconnect": disconnect}


# ------------------------------------------------------------------ backup

def _backup(path):
    if not os.path.isfile(path):
        return None
    target_dir = paths.backups_dir()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = os.path.basename(path)
    target = os.path.join(target_dir, "%s.bak-rbforge-%s" % (base, stamp))
    shutil.copy2(path, target)
    return target


# ------------------------------------------------------------------ public API

def _as_names(provider):
    """Accept str | list | None everywhere; validate once."""
    if provider is None:
        return list(PROVIDERS)
    names = [provider] if isinstance(provider, str) else list(provider)
    bad = [n for n in names if n not in PROVIDERS]
    if bad:
        raise ForgeError("RBF-ARG-001", "unknown provider %r" % bad,
                         hint="one of: %s" % ", ".join(PROVIDERS))
    return names


def status(provider=None):
    """Each agent's wiring. The CLI-backed checks take seconds each (`claude mcp list` health-checks
    every server), so they run concurrently; the result keeps the provider order."""
    from concurrent.futures import ThreadPoolExecutor

    names = _as_names(provider)

    def one(name):
        st = globals()["_%s" % name]()["status"]()
        entry = st or {"installed": False}
        entry.setdefault("agent_installed", st is not None)
        return entry

    with ThreadPoolExecutor(max_workers=len(names) or 1) as pool:
        entries = list(pool.map(one, names))
    return dict(zip(names, entries))


def _each(provider, action):
    """Run one action for each named agent. An agent that is absent or fails never stops the rest:
    Uninstall.ps1 runs `disconnect all`."""
    results = {}
    for name in _as_names(provider):
        impl = globals()["_%s" % name]()
        if not impl["installed"]():
            results[name] = {"provider": name, "skipped": "%s is not installed" % name}
            continue
        try:
            results[name] = {"provider": name, "result": impl[action]()}
        except ForgeError as exc:
            results[name] = exc.to_dict()
        except OSError as exc:
            results[name] = ForgeError("RBF-AGENT-004", "cannot write the %s config: %s" % (name, exc),
                                       hint="close %s, then run the command again" % name).to_dict()
    return results


def connect(provider):
    results = _each(provider, "connect")
    for name, entry in results.items():
        if "result" in entry:
            entry["verify"] = "restart %s, then run: rbforge doctor" % name
    return results[provider] if isinstance(provider, str) else results


def disconnect(provider):
    results = _each(provider, "disconnect")
    return results[provider] if isinstance(provider, str) else results

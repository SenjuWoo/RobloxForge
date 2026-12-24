"""Does the installed Studio still accept the calls RobloxForge makes?

Studio updates change its MCP tools: 0.751 made `datamodel_type` required on `screen_capture`, and every
capture then failed until someone read the error. The launcher keeps the schemas it serves in
`tools-cache.json`, so this compares them with what the forge sends by reading one file: no launcher
process, no connection, nothing that can disturb an agent working in Studio.
"""
import json
import os

from . import paths

_DM = ("Edit", "Client", "Server")

# tool -> {argument the forge sends: the values it may send, or None for free values}.
# A test compares this table with the calls in the source.
CALLS = {
    "list_roblox_studios": {},
    "get_studio_state": {"studio_id": None},
    "get_console_output": {"studio_id": None},
    "start_stop_play": {"is_start": None, "studio_id": None},
    "execute_luau": {"code": None, "datamodel_type": _DM, "studio_id": None, "timeout": None},
    "screen_capture": {"capture_id": None, "datamodel_type": ("Edit", "Client"), "studio_id": None,
                       "camera_position": None, "look_at_position": None},
    "save_place": {"studio_id": None, "notes": None},
}
# Sent by some calls only, so Studio must not start requiring them.
OPTIONAL = {"camera_position", "look_at_position", "notes"}
# Sent whenever the installed Studio's schema has it (`offers`): an older build without it is not drift.
IF_OFFERED = {"timeout"}


def cache_path():
    return os.path.join(paths.local_appdata(), "Roblox", "StudioMCP", "tools-cache.json")


def _schemas(path):
    """{tool: inputSchema} from the launcher's cache, or None when it is absent or not in the known shape."""
    try:
        with open(path, encoding="utf-8") as fh:
            tools = json.load(fh)["tools"]
        out = {t["name"]: t["inputSchema"] for t in tools}
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    return out if out and all(_shaped(s) for s in out.values()) else None


def _shaped(schema):
    """Is this a schema `drift` can read? Anything else is reported as unknown, not guessed at."""
    if not isinstance(schema, dict):
        return False
    props, required = schema.get("properties") or {}, schema.get("required") or []
    return (isinstance(props, dict) and isinstance(required, list) and all(isinstance(r, str) for r in required)
            and all(isinstance(p, dict) and isinstance(p.get("enum") or [], list) for p in props.values()))


def drift(schemas):
    """One line per call of the forge's that these schemas would refuse."""
    found = []
    for tool, args in CALLS.items():
        if tool not in schemas:
            found.append("%s: tool is gone" % tool)
            continue
        props = schemas[tool].get("properties") or {}
        always = set(args) - OPTIONAL
        found += ["%s: new required argument %s" % (tool, a)
                  for a in schemas[tool].get("required") or [] if a not in always]
        for name, values in args.items():
            if name not in props:
                if name not in IF_OFFERED:
                    found.append("%s: argument %s is gone" % (tool, name))
                continue
            allowed = props[name].get("enum")
            found += ["%s: %s no longer accepts %s" % (tool, name, v)
                      for v in values or () if allowed and v not in allowed]
    return found


def offers(tool, argument, path=None):
    """Does the installed Studio's schema for `tool` have `argument`? False when there is no readable cache."""
    schema = (_schemas(path or cache_path()) or {}).get(tool) or {}
    return argument in (schema.get("properties") or {})


def status(path=None):
    """{"status": ok|drift|unknown, "tools": count, "drift": [...]}. Unknown is not a pass."""
    schemas = _schemas(path or cache_path())
    if schemas is None:
        return {"status": "unknown", "tools": None, "drift": [],
                "note": "no readable tools-cache.json from Studio's MCP launcher"}
    found = drift(schemas)
    out = {"status": "drift" if found else "ok", "tools": len(schemas), "drift": [line[:160] for line in found[:8]]}
    if found:
        out["fix"] = ("update RobloxForge; until then call the tools named here directly through the Studio "
                      "MCP, with the arguments its tools/list shows")
    return out

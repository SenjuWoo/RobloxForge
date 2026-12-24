"""Drive an open Studio place from a shell, through the official Studio MCP (stdio).

Why this exists: an agent that pastes a 900-line script through its own context
into execute_luau burns tokens, mangles whitespace, and cannot prove what landed.
`push` sets each script's Source from the file bytes, reads it back and compares, so
"synced" is a checked fact rather than an assumption. Each CLI command opens its own
Studio MCP session and closes it; `push` reuses one session for all of its files.

Every call names a studio; when exactly one Studio is open it is picked
automatically, otherwise the error lists the ids.
"""
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import zlib

from . import contract, luau_text, rojo_tree
from . import studio as studio_mod
from .errors import ForgeError


def long_string(text):
    """A Luau long-bracket literal that holds `text` exactly."""
    level = 1
    # `text + "]"`: text ending in `]=` plus the closer `]=]` reads as `]=]=]`, which closes early.
    while ("]" + "=" * level + "]") in text + "]":
        level += 1
    eq = "=" * level
    # Luau drops a newline right after the opening bracket, so add one to keep the text exact.
    return "[" + eq + "[\n" + text + "]" + eq + "]"


def adler(text):
    raw = text.encode("utf-8")
    return "%d:%d" % (len(raw), zlib.adler32(raw))


# execute_luau's own `timeout` (tool schema): 300 s when it is not sent, 900 at most.
LUAU_SECONDS, LUAU_MAX_SECONDS = 300, 900
LUAU_MARGIN = 15  # Studio stops the code this long before the session stops waiting for it


class Session:
    def __init__(self, studio_id=None, timeout=120.0):
        # A detached run owns the one Studio connection: a second StudioMCP would take it over mid-run.
        from . import jobs
        jobs.refuse_if_held()
        self.timeout = timeout
        self.stops_code = contract.offers("execute_luau", "timeout")
        cmd = studio_mod.mcp_command()
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                         bufsize=1)
        except OSError as exc:
            # A launcher that exists but cannot run raised a raw OSError, which the CLI called a bad path.
            raise ForgeError("RBF-MCP-002", "cannot start the Studio MCP launcher: %s" % exc,
                             hint="reinstall or update Roblox Studio, or fix RBFORGE_MCP_LAUNCHER; `rbforge doctor`")
        self.lines, self.next_id = [], 0
        self.studio_name = None
        threading.Thread(target=self._read, daemon=True).start()
        try:
            self.request("initialize", {"protocolVersion": studio_mod.PROTOCOL_VERSION, "capabilities": {},
                                        "clientInfo": {"name": "rbforge-live", "version": "1"}})
            self._send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
            self.studio_id = self._pick_studio(studio_id)
        except BaseException:
            # The constructor failed, so `with` never reaches __exit__: without this, every
            # "two Studios open, pass --studio" answer left a StudioMCP process running.
            self.close()
            raise

    def _read(self):
        try:
            for line in self.proc.stdout:
                self.lines.append(line)
        except (OSError, ValueError):
            pass

    def _send(self, msg):
        try:
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError) as exc:
            code = self.proc.poll()
            raise ForgeError("RBF-MCP-002", "Studio MCP pipe closed: %s%s"
                             % (exc, "" if code is None else " (the launcher exited, code %s)" % code),
                             hint="is Studio open with the MCP server enabled? run `rbforge doctor`")

    def request(self, method, params):
        self.next_id += 1
        rid = self.next_id
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        msg = studio_mod._await_id(self.lines, rid, self.proc, self.timeout)
        if msg is None and self.proc.poll() is not None:
            # A server that exits at once used to be reported as "no response within 120s" after 0.1 s.
            raise ForgeError("RBF-MCP-002", "the Studio MCP launcher exited (code %s) before answering %s"
                             % (self.proc.returncode, method),
                             hint="run the launcher by hand to see its error; `rbforge doctor`")
        if msg is None:
            raise ForgeError("RBF-MCP-003", "no response to %s within %.0fs" % (method, self.timeout),
                             hint="Studio may be busy (a long execute_luau) or closed; code already sent can "
                                  "still be running, so look before sending it again; `rbforge doctor`")
        if "error" in msg:
            raise ForgeError("RBF-MCP-004", "%s failed: %s" % (method, json.dumps(msg["error"])))
        return msg.get("result") or {}

    def call_content(self, tool, args):
        """Every MCP content block, unflattened: (blocks, is_error, text).

        `call` concatenates text and drops image blocks, which is why a screenshot could never be
        proven to exist. Callers that need an image use this.
        """
        res = self.request("tools/call", {"name": tool, "arguments": args})
        blocks = [c for c in (res.get("content") or []) if isinstance(c, dict)]
        text = "".join(b.get("text", "") for b in blocks if b.get("type", "text") == "text")
        return blocks, bool(res.get("isError")), text

    def call(self, tool, args):
        res = self.request("tools/call", {"name": tool, "arguments": args})
        text = "".join(c.get("text", "") for c in res.get("content", []) if isinstance(c, dict))
        if res.get("isError"):
            hint = None
            if "not available" in text and "Play" in text:
                hint = "Studio is in Play mode: stop play (start_stop_play is_start=false) for Edit work"
            raise ForgeError("RBF-STUDIO-002", text.strip()[:600] or "tool error", hint=hint)
        return text

    def _list_studios(self):
        return studio_mod._parse_studios({"result": self.request(
            "tools/call", {"name": "list_roblox_studios", "arguments": {}})}) or []

    def _pick_studio(self, wanted=None):
        """The Studio to address: `wanted`, or the only one open.

        A freshly started StudioMCP lists no Studio until Studio registers it - measured 2.7-3.6 s on
        Windows, against a first answer at ~0.5 s. Asking once made every command that opened its own
        session fail with "0 Studio instances open" while Studio sat at "MCP Ready", so the list is
        polled until it answers (RBFORGE_STUDIO_WAIT seconds, default 15).
        """
        wait = studio_mod.studio_wait()
        deadline = time.time() + wait
        studios = self._list_studios()
        while (not studios or (wanted and not any(s.get("id") == wanted for s in studios))) \
                and time.time() < deadline:
            time.sleep(0.25)
            studios = self._list_studios()
        listing = "; ".join("%s = %s" % (s.get("id"), s.get("name")) for s in studios)
        names = {s.get("id"): s.get("name") for s in studios}
        self.studio_name = names.get(wanted) if wanted else (studios[0].get("name") if len(studios) == 1 else None)
        if wanted:
            if any(s.get("id") == wanted for s in studios):
                return wanted
            raise ForgeError("RBF-STUDIO-001", "Studio %s is not connected (waited %.0fs)" % (wanted, wait),
                             hint=listing or "open the place in Studio and enable the MCP server")
        if len(studios) == 1:
            return studios[0].get("id")
        if not studios:
            raise ForgeError("RBF-STUDIO-001", "no Studio registered with the MCP server (waited %.0fs)" % wait,
                             hint="open the place in Studio and enable the MCP server; `rbforge doctor`")
        raise ForgeError("RBF-STUDIO-001", "%d Studio instances open; pass --studio" % len(studios),
                         hint=listing)

    def luau(self, code, datamodel="Edit"):
        args = {"code": code, "datamodel_type": datamodel, "studio_id": self.studio_id}
        if self.stops_code:
            # Studio stops the code before this side gives up: a "no response" that leaves a world build
            # running gets the build run twice.
            args["timeout"] = max(1, min(LUAU_MAX_SECONDS, int(self.timeout - LUAU_MARGIN)))
        return self.call("execute_luau", args)

    def close(self):
        studio_mod._terminate(self.proc)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# ------------------------------------------------------------------ push

def _project_place_ids(project_file):
    """`servePlaceIds` as ints, or None when the project does not constrain the place.

    Fails closed: a malformed list raises instead of collapsing to "no restriction", because a
    typo in `servePlaceIds` used to silently disable the wrong-place guard. An explicitly empty
    list means "no restriction" and is returned as an empty list.
    """
    try:
        data = rojo_tree.load_json(project_file)
    except (OSError, ValueError):
        return None
    if "servePlaceIds" not in data:
        return None
    raw = data["servePlaceIds"]
    if not isinstance(raw, list):
        raise ForgeError("RBF-ARG-002", "servePlaceIds must be a list, found %s"
                         % type(raw).__name__,
                         hint="use e.g. \"servePlaceIds\": [1234] or remove the field")
    out = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, int):
            if isinstance(value, str) and value.strip().isdigit():
                out.append(int(value.strip()))
                continue
            raise ForgeError("RBF-ARG-002",
                             "servePlaceIds contains %r; place ids must be integers" % (value,),
                             hint="remove the entry or use the numeric place id")
        out.append(value)
    return out


def _rel(path, root):
    """Path relative to `root`, falling back to the absolute path across Windows drives."""
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return os.path.abspath(path)


def _push_code(parent, name, klass, text, classes=None, expects=None, force=False, run_context=None):
    """Luau that applies one script and reports what actually happened.

    States: SYNCED, HIERARCHY, CONFLICT, BACKUP_FAILED, ROLLED_BACK, ROLLBACK_FAILED, MISMATCH,
    UNVERIFIED.

    `parent` is the sequence of instance names from the service down (a name may hold a dot), `classes`
    maps such a sequence to the class it must have. Every string is embedded with `long_string` (JSON
    escapes are not Luau escapes, and the class map used to be pasted as JSON, which is not a table
    literal). A rollback is only reported as ROLLED_BACK after the previous source, or the previous
    instance, has been read back and compared - a successful `pcall` is not proof of restoration.

    `expects` maps a place key to the stamp this tool last wrote there. Studio picks its own key, so
    the guard needs no extra round trip: when the script's current Source is neither that stamp nor
    the new text, someone edited it in Studio since the last push and the write is refused
    (CONFLICT) unless `force`. Any overwrite of a Source this tool did not write - a first push, or a
    forced one - clones the Studio copy into ServerStorage.rbforge_backups before writing.

    An instance of another class (a Folder that became `init.luau`) is replaced: once the new script holds
    the source, the children move under it and only the old container stays in the backups.
    """
    steps = [{"name": n} for n in parent]
    for i, step in enumerate(steps):
        want = (classes or {}).get(tuple(parent[:i + 1]))
        if want:
            step["class"] = want
    expects_json = json.dumps(expects or {}, ensure_ascii=False)
    instantiate = ("Instance.new('%s')" % klass if klass in rojo_tree.SCRIPT_CLASSES
                   else "Instance.new(%s)" % long_string(klass))
    return (
        "local Http = game:GetService('HttpService')\n"
        + "local steps = Http:JSONDecode(%s)\n" % long_string(json.dumps(steps, ensure_ascii=False))
        + "local name = %s\n" % long_string(name)
        + "local run = %s\n" % long_string(run_context or "")
        + "local function stamp(s) local a,b=1,0 for i=1,#s do a=(a+string.byte(s,i))%65521 "
        "b=(b+a)%65521 end return #s..':'..(b*65536+a) end\n"
        + "-- A script that holds other scripts comes from an init file: it has to be pushed, not replaced by a Folder.\n"
        "local function hint(cls)\n"
        "  if cls == 'ModuleScript' or cls == 'Script' or cls == 'LocalScript' then return '; push its init file as well' end\n"
        "  return '; create it or fix the project'\n"
        "end\n"
        "if #steps == 0 then return 'HIERARCHY ' .. name .. ' is a service: a service cannot be a script, "
        "move the file into a folder below it' end\n"
        "local node = game:GetService(steps[1].name)\n"
        "local key = steps[1].name\n"
        "for i = 2, #steps do\n"
        "  local want = steps[i].class\n"
        "  key = key .. '.' .. steps[i].name\n"
        "  local nxt = node:FindFirstChild(steps[i].name)\n"
        "  if nxt then\n"
        "    -- Compare every declared class, including Folder: an existing Model must not satisfy a\n"
        "    -- project that declares a Folder, and nothing is converted silently.\n"
        "    if want and nxt.ClassName ~= want then\n"
        "      return 'HIERARCHY ' .. key .. ' is ' .. nxt.ClassName .. ', the project expects ' .. want .. hint(want)\n"
        "    end\n"
        "  else\n"
        "    local cls = want or 'Folder'\n"
        "    if cls ~= 'Folder' and cls ~= 'Model' and cls ~= 'Configuration' then\n"
        "      return 'HIERARCHY ' .. key .. ' must be a ' .. cls .. hint(cls)\n"
        "    end\n"
        "    nxt = Instance.new(cls) nxt.Name = steps[i].name nxt.Parent = node\n"
        "  end\n"
        "  node = nxt\n"
        "end\n"
        "local target = node:FindFirstChild(name)\n"
        "local backup, backupName, created, copied = nil, nil, nil, nil\n"
        "if target and target.ClassName ~= %s then\n" % long_string(klass)
        + "  local store = game:GetService('ServerStorage')\n"
        "  local backups = store:FindFirstChild('rbforge_backups')\n"
        "  if not backups then backups = Instance.new('Folder') backups.Name = 'rbforge_backups' backups.Parent = store end\n"
        "  backup, backupName = target, target.Name\n"
        "  target.Name = backupName .. '_rbforge_' .. tostring(os.time() * 1000)\n"
        "  target.Parent = backups\n"
        "  -- The moved original is a backup too: without this the report said `synced` and named none.\n"
        "  copied = target.Name\n"
        "  target = nil\n"
        "end\n"
        "if not target then target = %s target.Name = name target.Parent = node created = target end\n"
        % instantiate
        + "local okPrev, prev = pcall(function() return target.Source end)\n"
        "if not okPrev or type(prev) ~= 'string' then prev = nil end\n"
        "local prevRun = nil\n"
        "if run ~= '' and not created then prevRun = target.RunContext end\n"
        "local src = %s\n" % long_string(text)
        + "local placeKey = game.PlaceId ~= 0 and tostring(game.PlaceId) or ('0:' .. game.Name)\n"
        "local expect = Http:JSONDecode(%s)[placeKey] or ''\n" % long_string(expects_json)
        + "local force = %s\n" % ("true" if force else "false")
        + "if prev ~= nil and not created and prev ~= src then\n"
        "  local prevStamp = stamp(prev)\n"
        "  local ours = expect ~= '' and prevStamp == expect\n"
        "  if expect ~= '' and not ours and not force then\n"
        "    return 'CONFLICT ' .. prevStamp .. ' ' .. Http:JSONEncode({place = placeKey, expect = expect})\n"
        "  end\n"
        "  if not ours then\n"
        "    -- Not a Source this tool wrote: keep the Studio copy before replacing it.\n"
        "    local store = game:GetService('ServerStorage')\n"
        "    local backups = store:FindFirstChild('rbforge_backups')\n"
        "    if not backups then backups = Instance.new('Folder') backups.Name = 'rbforge_backups' backups.Parent = store end\n"
        "    local okc, copy = pcall(function() return target:Clone() end)\n"
        "    if not okc or not copy then return 'BACKUP_FAILED ' .. prevStamp end\n"
        "    copy.Name = target.Name .. '_rbforge_' .. tostring(os.time() * 1000)\n"
        "    copy.Parent = backups\n"
        "    copied = copy.Name\n"
        "  end\n"
        "end\n"
        "local function restore(reason)\n"
        "  -- A class change also creates a stand-in, so the backup must win: put the original\n"
        "  -- back first, then remove whatever temporary instance this push made.\n"
        "  if backup then\n"
        "    local removed = true\n"
        "    if created then\n"
        "      pcall(function() created:Destroy() end)\n"
        "      removed = created.Parent == nil\n"
        "    end\n"
        "    local moved = pcall(function() backup.Name = backupName backup.Parent = node end)\n"
        "    if moved and backup.Parent == node and backup.Name == backupName and removed then\n"
        "      return 'ROLLED_BACK ' .. reason .. ' (original restored)'\n"
        "    end\n"
        "    return 'ROLLBACK_FAILED ' .. reason .. ' (original kept in ServerStorage.rbforge_backups)'\n"
        "  end\n"
        "  if created then\n"
        "    pcall(function() created:Destroy() end)\n"
        "    if created.Parent == nil then return 'ROLLED_BACK ' .. reason .. ' (new script removed)' end\n"
        "    return 'ROLLBACK_FAILED ' .. reason .. ' (new script could not be removed)'\n"
        "  end\n"
        "  if prevRun then pcall(function() target.RunContext = prevRun end) end\n"
        "  if prev ~= nil then\n"
        "    local set = pcall(function() target.Source = prev end)\n"
        "    local okRead, now = pcall(function() return target.Source end)\n"
        "    if set and okRead and now == prev then return 'ROLLED_BACK ' .. reason end\n"
        "    return 'ROLLBACK_FAILED ' .. reason .. ' (previous source could not be restored)'\n"
        "  end\n"
        "  return 'ROLLBACK_FAILED ' .. reason .. ' (nothing to restore)'\n"
        "end\n"
        "local wrote, why = pcall(function()\n"
        "  if run ~= '' and target.RunContext ~= Enum.RunContext[run] then target.RunContext = Enum.RunContext[run] end\n"
        "  target.Source = src\n"
        "end)\n"
        "if not wrote then return restore('write failed: ' .. tostring(why)) end\n"
        "local ok, got = pcall(function() return target.Source end)\n"
        "if not ok or type(got) ~= 'string' then return restore('source unreadable: ' .. tostring(got)) end\n"
        "if got ~= src then return restore('readback mismatch ' .. stamp(got)) end\n"
        "local moved, stuck = nil, nil\n"
        "if backup then\n"
        "  -- Last, once nothing can roll back any more: what sat in the old container belongs to the new script.\n"
        "  for _, child in backup:GetChildren() do\n"
        "    if pcall(function() child.Parent = target end) then moved = (moved or 0) + 1 else stuck = (stuck or 0) + 1 end\n"
        "  end\n"
        "end\n"
        "return 'SYNCED ' .. stamp(got) .. ' ' .. Http:JSONEncode({place = placeKey, backup = copied, moved = moved, stuck = stuck})"
    )


# ------------------------------------------------------------------ push ledger
#
# What push last wrote, per project, place and target. It is the "read" half of a read-then-write
# guard: a Studio copy whose stamp is neither the ledger's nor the new file's was edited in Studio.

def _ledger_path():
    from . import paths as paths_mod
    return os.path.join(paths_mod.home(), "push-ledger.json")


def _ledger_load():
    try:
        with open(_ledger_path(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {"version": 1, "projects": {}}
    if not isinstance(data, dict) or not isinstance(data.get("projects"), dict):
        return {"version": 1, "projects": {}}
    return data


def _ledger_expects(ledger, project_key, target):
    """{place key: stamp} this tool last wrote for `target`, across every place it has seen."""
    places = ledger["projects"].get(project_key)
    out = {}
    if isinstance(places, dict):
        for place, entries in places.items():
            entry = entries.get(target) if isinstance(entries, dict) else None
            if isinstance(entry, dict) and isinstance(entry.get("stamp"), str):
                out[place] = entry["stamp"]
    return out


def _ledger_save(project_key, updates):
    """Merge `updates` [(place, target, stamp, file)] under the lock; never loses other projects."""
    if not updates:
        return
    from .jobs import _write_json
    from .verification import _FileLock
    path = _ledger_path()
    with _FileLock(path + ".lock"):
        ledger = _ledger_load()
        places = ledger["projects"].setdefault(project_key, {})
        if not isinstance(places, dict):
            places = ledger["projects"][project_key] = {}
        for place, target, stamp, file in updates:
            if not isinstance(places.get(place), dict):
                places[place] = {}
            places[place][target] = {
                "stamp": stamp, "file": file, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        _write_json(path, ledger)


def _parse_reply(got):
    """(word, stamp, meta) from 'WORD <stamp> {json}'; meta is {} when absent or unreadable."""
    word, _, rest = got.partition(" ")
    stamp, _, tail = rest.partition(" ")
    meta = {}
    if tail.strip().startswith("{"):
        try:
            meta = json.loads(tail)
        except ValueError:
            meta = {}
    return word, stamp, meta if isinstance(meta, dict) else {}


def push(paths, project_file="default.project.json", studio_id=None, force=False):
    """Set each mapped script's Source from disk and verify it inside Studio.

    A script edited in Studio since this tool last pushed it is refused (`conflict`) unless
    `force`; any overwrite of a Source this tool did not write is backed up first.
    """
    if not os.path.isfile(project_file):
        raise ForgeError("RBF-ARG-001", "no Rojo project file at %s" % project_file,
                         hint="run from the project root or pass --project")
    tree = rojo_tree.read(project_file)
    project_root = os.path.dirname(os.path.abspath(project_file))
    project_key = os.path.normcase(os.path.abspath(project_file))
    spelled = dict(tree.spelled)
    if paths == ["ALL"]:
        files = list(tree.targets)
        if not files:
            raise ForgeError("RBF-ARG-001", "%s maps no script files%s" % (
                project_file, "; these $path entries do not exist: %s" % ", ".join(tree.missing)
                if tree.missing else ""),
                hint="fix the $path entries (they are relative to the project file), or use "
                     "{\"optional\": \"dir\"} for a folder that may be absent")
    else:
        files = []
        for p in paths:
            key = os.path.normcase(os.path.abspath(p))
            spelled.setdefault(key, os.path.abspath(p))
            files.append(key)

    def show(f):
        # Keys are normcased for matching; reports use the on-disk spelling.
        return _rel(spelled.get(f, f), project_root)

    # Parents first: a folder's init script must stand before what goes under it.
    jobs = sorted(((f, target) for f in files for target in tree.targets.get(f) or [None]),
                  key=lambda job: len(job[1].parent) if job[1] else 0)
    allowed_places = _project_place_ids(project_file)
    ledger = _ledger_load()
    updates = []
    results = []
    seen = {"playing": False}
    ledger_error = None
    try:
        stop_reason = _push_files(studio_id, allowed_places, jobs, show, project_file, tree.classes, ledger,
                                  project_key, force, results, updates, seen)
    finally:
        # Persist what landed even when a later file raised (Studio entered Play, pipe closed). A failed
        # write (Windows refuses os.replace while another handle has the file open; the lock times out)
        # used to replace the push result, and the CLI then called a push that had landed a path error.
        try:
            _ledger_save(project_key, updates)
        except (OSError, ForgeError) as exc:
            ledger_error = "push ledger not saved: %s: %s" % (type(exc).__name__, exc)
    if stop_reason:
        for f, target in jobs[len(results):]:  # every attempted job left exactly one row
            results.append({"file": show(f), "target": _dotted(target), "state": "not_attempted",
                            "ok": False, "got": None, "want": None, "why": stop_reason})
    synced = [r for r in results if r["state"] == "synced"]
    out = {"pushed": len(synced), "failed": len(results) - len(synced), "mapped_by": tree.source}
    for key, state in (("mismatched", "mismatch"), ("unverified", "unverified"),
                       ("unmapped", "unmapped"), ("unreadable", "unreadable"),
                       ("hierarchy", "hierarchy"), ("conflicts", "conflict"),
                       ("backup_failed", "backup_failed"), ("rolled_back", "rolled_back"),
                       ("rollback_failed", "rollback_failed"), ("errors", "error"),
                       ("not_attempted", "not_attempted")):
        out[key] = [r for r in results if r["state"] == state]
    out["backed_up"] = [{"file": r["file"], "backup": "ServerStorage.rbforge_backups." + r["backup"]}
                        for r in results if r.get("backup")]
    out["results"] = results
    if tree.missing:
        out["missing_paths"] = tree.missing  # $path entries that point at nothing: nothing under them was pushed
    if ledger_error:
        out["ledger_error"] = ledger_error
    out["playtest_running"] = seen["playing"]
    out["note"] = ("a playtest is running on the old sources: stop/start Play before testing this push"
                   if seen["playing"] else
                   "Edit-mode sources changed; stop/start Play to run them, and the owner saves the place")
    if out["conflicts"]:
        out["conflict_hint"] = ("these scripts were edited in Studio after the last push: copy the "
                                "Studio change into the file, or push again with --force (the Studio "
                                "copy is cloned into ServerStorage.rbforge_backups first)")
    return out


def _dotted(target):
    """How a target is shown and keyed in the ledger. Never split again: a name may hold a dot."""
    return ".".join(target.parent + (target.name,)) if target else None


def _push_files(studio_id, allowed_places, jobs, show, project_file, classes, ledger, project_key, force,
                results, updates, seen):
    """The Studio half of `push`; fills `results`, `updates` and `seen`, returns a stop reason or None."""
    with Session(studio_id) as s:
        seen["playing"] = is_playing(preflight_edit(s))
        if allowed_places:
            # Wrong-place protection runs before any source is touched.
            try:
                place_id = int((s.luau("return tostring(game.PlaceId)") or "0").strip() or 0)
            except (TypeError, ValueError):
                place_id = 0
            if place_id not in allowed_places:
                raise ForgeError(
                    "RBF-STUDIO-003",
                    "Studio is on place %s but the project serves %s"
                    % (place_id or "unknown", ", ".join(str(i) for i in allowed_places)),
                    hint="open the intended place, or remove servePlaceIds from the project")
        for f, to in jobs:
            if to is None:
                # Every result carries the same keys: an unmapped path used to produce a row without
                # "state", and the aggregation below then raised KeyError on a mixed batch.
                results.append({"file": show(f), "target": None,
                                "state": "unmapped", "ok": False, "got": None, "want": None,
                                "why": "not mapped by %s" % project_file})
                continue
            target = _dotted(to)
            try:
                # utf-8-sig: a BOM read as utf-8 became U+FEFF at the start of Source, which Luau
                # refuses to parse ("got Unicode character U+feff").
                with open(f, encoding="utf-8-sig") as fh:
                    text = fh.read().replace("\r\n", "\n")
            except (OSError, UnicodeDecodeError) as exc:
                results.append({"file": show(f), "target": target,
                                "state": "unreadable", "ok": False, "got": None, "want": None,
                                "why": str(exc)})
                continue
            want = adler(text)
            expects = _ledger_expects(ledger, project_key, target)
            try:
                got = s.luau(_push_code(to.parent, to.name, to.klass, text, classes, expects=expects,
                                        force=force, run_context=to.run_context)).strip()
            except ForgeError as exc:
                # A timeout or a closed pipe on file N used to escape with the rows of files 1..N-1,
                # so the JSON never said which scripts had already landed in Studio.
                results.append({"file": show(f), "target": target, "state": "error", "ok": False,
                                "got": None, "want": want, "why": "%s: %s" % (exc.code, exc.message)})
                return ("%s failed (%s); Studio may hold its new source or the old one, check it before "
                        "pushing again" % (show(f), exc.code))
            word, stamp, meta = _parse_reply(got)
            # The stamp is compared as a whole token: `endswith` let "SYNCED 13:123" match "3:123".
            state = ("synced" if word == "SYNCED" and stamp == want else
                     "mismatch" if word == "MISMATCH" else
                     "hierarchy" if word == "HIERARCHY" else
                     "conflict" if word == "CONFLICT" else
                     "backup_failed" if word == "BACKUP_FAILED" else
                     "rolled_back" if word == "ROLLED_BACK" else
                     "rollback_failed" if word == "ROLLBACK_FAILED" else "unverified")
            row = {"file": show(f), "target": target,
                   "state": state, "ok": state == "synced", "got": got, "want": want,
                   "why": None if state == "synced" else got or "Studio answered with no text"}
            if state == "conflict":
                row["why"] = ("Studio copy (%s) differs from the last push (%s) and from the file; "
                              "it was edited in Studio" % (stamp, meta.get("expect") or "?"))
            if meta.get("backup"):
                row["backup"] = str(meta["backup"])
            if meta.get("moved"):
                row["children_moved"] = meta["moved"]  # from the container this script replaced
            if meta.get("stuck"):
                row["children_left"] = meta["stuck"]  # still in the backup: Studio refused to move them
            results.append(row)
            if state == "synced" and isinstance(meta.get("place"), str):
                updates.append((meta["place"], target, want, row["file"]))
            if state == "rollback_failed":
                # The place may be damaged or hold an orphaned original: stop writing and say which
                # files were never attempted instead of compounding the failure.
                return ("%s left unrecovered; check ServerStorage.rbforge_backups before "
                        "pushing again" % show(f))
    return None


def _read_source(path, what):
    """File text, or a structured error instead of a traceback for a missing or unreadable file."""
    try:
        with open(path, encoding="utf-8-sig") as fh:  # a leading BOM is not Luau (see _push_files)
            return fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise ForgeError("RBF-ARG-001", "cannot read %s %s: %s" % (what, path, exc),
                         hint="pass the path of an existing UTF-8 .luau file")


def run_file(path, datamodel="Edit", studio_id=None, timeout=LUAU_SECONDS):
    """Run a Luau file as one execute_luau call and return its answer. `timeout` stops the code in Studio
    (a build whose schema has no such argument keeps its own limit)."""
    if timeout > LUAU_MAX_SECONDS:
        raise ForgeError("RBF-ARG-002", "Studio stops one execute_luau after at most %d s, not %d"
                         % (LUAU_MAX_SECONDS, timeout),
                         hint="split the work over several files, or run it inside Play with --shared, which has "
                              "no such limit")
    code = _read_source(path, "Luau file")
    with Session(studio_id, timeout=timeout + LUAU_MARGIN) as s:
        return s.luau(code, datamodel)


_REQUIRE_CALL = re.compile(r"\brequire\s*\(")


def requires_modules(src):
    """True when executable text (not comments or strings) calls require()."""
    return bool(_REQUIRE_CALL.search(luau_text.code_only(src or "")))


SHARED_ATTR = "RbforgeExec"


# Prints what a --shared file returns. A table is written out (its address says nothing): Instances by path,
# other Roblox values with their type, keys of any kind. The reply holds 2000 entries over all tables and
# says per table how many it left out, so a whole registry cannot flood it.
_SHOW = r"""local rbfLeft = 2000
local function rbfShow(v, depth, open)
  local kind = typeof(v)
  if kind == 'Instance' then return v:GetFullName() .. ' (' .. v.ClassName .. ')' end
  if kind == 'string' then return if depth == 0 then v else string.format('%q', v) end
  if kind == 'number' or kind == 'boolean' or kind == 'nil' then return tostring(v) end
  if kind ~= 'table' then return kind .. '(' .. tostring(v) .. ')' end
  if open[v] then return '<a table it is inside of>' end
  if next(v) == nil then return '{}' end
  open[v] = true
  local rows, cut, listed, named = {}, 0, 0, {}
  local function add(key, item)
    if rbfLeft <= 0 then cut = cut + 1 return end
    rbfLeft = rbfLeft - 1
    table.insert(rows, key .. rbfShow(item, depth + 1, open))
  end
  for i, item in ipairs(v) do
    listed = i
    add('', item)
  end
  for k, item in next, v do
    if not (type(k) == 'number' and k % 1 == 0 and k >= 1 and k <= listed) then
      table.insert(named, { if type(k) == 'string' then k else '[' .. rbfShow(k, depth + 1, open) .. ']', item })
    end
  end
  table.sort(named, function(a, b) return a[1] < b[1] end)
  for _, pair in named do add(pair[1] .. ' = ', pair[2]) end
  if cut > 0 then table.insert(rows, '... ' .. cut .. ' more') end
  open[v] = nil
  local pad = string.rep('  ', depth + 1)
  return '{\n' .. pad .. table.concat(rows, ',\n' .. pad) .. '\n' .. string.rep('  ', depth) .. '}'
end
"""


def _shared_source(src):
    """The file's text as the body of a function, run under pcall, what it returns written to the host
    Script's attribute: "OK <value>" (one line or table per value) or "ERR <message>"."""
    body = src.replace("\r\n", "\n")
    return ("local function rbfMain(...)\n%s\nend\n%s"
            "local rbfOut = table.pack(pcall(rbfMain))\n"
            "local rbfText = {}\n"
            "for i = 2, math.max(rbfOut.n, 2) do table.insert(rbfText, rbfShow(rbfOut[i], 0, {})) end\n"
            "script:SetAttribute(%s, (if rbfOut[1] then 'OK ' else 'ERR ') .. table.concat(rbfText, '\\n'))\n"
            % (body, _SHOW, _quote(SHARED_ATTR)))


def run_shared(path, datamodel="Server", studio_id=None, timeout=60):
    """Run a Luau file inside the running game, sharing its module cache, and return its value.

    execute_luau keeps its own module cache: `require` there loads a fresh copy of a game module, so the
    game's live state (a profile table, a service's registry) is invisible to it (live 2026-12-02: the exec
    copy of a counter read 0 while the game's read 2). This runs the file as a temporary Script (Server) or
    LocalScript (Client) - the same host servertest uses - and hands back what it returns. Needs Play.
    """
    if datamodel not in _TEST_HOSTS:
        raise ForgeError("RBF-ARG-002", "--shared runs in Server or Client, not %s" % datamodel,
                         hint="the Edit datamodel has no running game to share")
    source = _shared_source(_read_source(path, "Luau file"))
    with Session(studio_id, timeout=_session_seconds(timeout)) as s:
        preflight_play(s, (datamodel,))
        out = _run_hosted(s, source, SHARED_ATTR, timeout, datamodel)
    out = "" if out is None else str(out)
    if out.startswith("OK "):
        return out[3:]
    if out.startswith("ERR "):
        raise ForgeError("RBF-STUDIO-002", "the script errored in the game: %s" % out[4:].strip()[:600])
    raise ForgeError("RBF-STUDIO-002", "no value came back within %ds (%s)" % (timeout, out.strip()[:200] or "empty"),
                     hint="a script that yields forever never returns; raise --timeout for slow work")


SAVE_CHECK_LINE = re.compile(r"safe to save_place:\s*(yes|no)\b\s*-?\s*(.*)$", re.M)
# save_place's own statuses that did not write the place -> what to do (Saved and NotNeeded are fine).
_NOT_SAVED = {
    "NeedsUserAction": "Studio needs the owner: File > Save once by hand, then rbforge save works",
    "Busy": "a playtest, a save or a publish is running: retry when it has ended",
    "Failed": "nothing was written: fix what the message names, then rbforge save again",
}


def save_place(studio_id=None, overrides=None, override_reason=None, notes=None):
    """`save_place` behind the save-check probe: refused while a test attribute, a stage's marker or a piece
    the hide probe took out is in the Edit place or a playtest runs, with one message. `override_reason`
    saves anyway and records why: a gate asks for evidence, it never forbids the owner's call. An answer
    that does not say the place was written is an error, whatever its wording."""
    from . import probes
    code = probes.render("save-check", overrides)["code"]
    with Session(studio_id) as s:
        state = s.call("get_studio_state", {"studio_id": s.studio_id})
        have = available_datamodels(state)
        if is_playing(have) or (have is not None and "Edit" not in have):
            raise ForgeError("RBF-SAVE-002", "a playtest is running: save from Edit after Stop",
                             hint="start_stop_play(is_start=false), then rbforge save")
        report = s.luau(code, "Edit") or ""
        m = SAVE_CHECK_LINE.search(report)
        if m is None:
            raise ForgeError("RBF-SAVE-003", "save-check gave no verdict; nothing saved", report=report[:800])
        found = [ln.strip() for ln in report.splitlines()[1:] if ln.startswith("  ")]
        if m.group(1) != "yes" and not override_reason:
            raise ForgeError("RBF-SAVE-001", "not saved: %s" % (m.group(2).strip() or "save-check said no"),
                             hint="clear what is listed in Edit (or stop the stage), then rbforge save; "
                                  "--override REASON saves anyway and records why", found=found)
        args = {"studio_id": s.studio_id}
        if notes:
            args["notes"] = notes
        reply = s.call("save_place", args)
    try:
        parsed = json.loads(reply)
    except (TypeError, ValueError):
        parsed = {"reply": reply}
    out = {"saved": parsed, "check": "yes" if m.group(1) == "yes" else "no", "found": found}
    if override_reason and m.group(1) != "yes":
        out["override"] = override_reason
    status = parsed.get("status") if isinstance(parsed, dict) else None
    if status in ("Saved", "NotNeeded"):
        return out
    if status in _NOT_SAVED:
        raise ForgeError("RBF-SAVE-004", "not saved: %s: %s" % (status, parsed.get("message") or "no message"),
                         hint=_NOT_SAVED[status], **out)
    raise ForgeError("RBF-SAVE-005", "not proven saved: Studio's answer has no status this version knows",
                     hint="read `saved` in the details and look at the title bar in Studio", **out)


def run_probe(name, overrides=None, datamodel=None, studio_id=None):
    """Run a probe where the thing it inspects lives and say where that was.

    A probe for any datamodel runs in Edit, and during a playtest in the one its header names (`play:`).
    Studio 0.751 answers Edit during Play too: the console, the player or the frame time read there were
    the editor's, with nothing in the reply to show it.
    """
    from . import probes
    r = probes.render(name, overrides)
    with Session(studio_id, timeout=LUAU_SECONDS + LUAU_MARGIN) as s:
        have = _modes(s)
        playing = None if have is None else is_playing(have)
        if datamodel or r["datamodel"] != "any":
            dms = [datamodel or r["datamodel"]]
        elif playing:
            dms = [dm for dm in r["play"] if dm in have] or sorted(have & _PLAY_DMS, reverse=True)[:1]
        else:
            dms = ["Edit"]
        if have is not None and dms[0] not in have:
            wants_play = dms[0] in _PLAY_DMS
            raise ForgeError("RBF-PLAY-001" if wants_play else "RBF-PLAY-002",
                             "probe %s reads the %s datamodel, which is not available now (available: %s)"
                             % (name, dms[0], ", ".join(sorted(have)) or "none"),
                             hint="start Play first: start_stop_play(is_start=true)" if wants_play else
                                  "stop Play first: start_stop_play(is_start=false)")
        parts = [(dm, s.luau(r["code"], dm)) for dm in dms]
    output = parts[0][1] if len(parts) == 1 else "\n\n".join("== %s ==\n%s" % part for part in parts)
    return {"probe": name, "datamodel": ", ".join(dms), "playing": playing, "output": output}


def _quote(name):
    """A validated attribute name as a Luau string literal (only [A-Za-z0-9_], so nothing to escape)."""
    return '"%s"' % name


def _lua_code_only(src):
    """Executable text only: comments and string literals removed (see `luau_text.code_only`)."""
    return luau_text.code_only(src)


# Roblox attribute names: ASCII letters, digits and underscore, at most 100 characters, and the RBX
# prefix is reserved. Anything else makes SetAttribute throw inside the test, which the runner could
# only report as a TIMEOUT after the full wait.
# `\Z`, not `$`: `$` also matches before a trailing newline, so "CombatTest\n" passed and broke the Luau.
_ATTR_NAME = re.compile(r"^(?!RBX)[A-Za-z0-9_]{1,100}\Z")


_READY_SEGMENT = re.compile(r"^[A-Za-z0-9_]+\Z")


def parse_ready(spec):
    """`workspace.BootStage=players-wired` -> (["workspace"], "BootStage", "players-wired").

    The game is ready when the attribute on that instance, as a string, equals the value. Instance
    names are matched with FindFirstChild from `game`, so they must be plain identifiers.
    """
    if not isinstance(spec, str) or "=" not in spec:
        raise ForgeError("RBF-ARG-002", "--ready %r is not <instance path>.<Attribute>=<value>" % (spec,),
                         hint='for example --ready "workspace.BootStage=players-wired"')
    left, value = spec.split("=", 1)
    parts = left.strip().split(".")
    if len(parts) < 2 or not all(_READY_SEGMENT.match(p) for p in parts[:-1]) or not _ATTR_NAME.match(parts[-1]):
        raise ForgeError("RBF-ARG-002", "--ready %r is not <instance path>.<Attribute>=<value>" % (spec,),
                         hint="path segments are instance names (letters, digits, _); the last one is the attribute")
    path = parts[:-1]
    if path[0] == "game":
        path = path[1:]
    return path, parts[-1], value


def available_datamodels(state_text):
    """The datamodels `get_studio_state` lists as available, or None when its wording is unrecognised."""
    m = re.search(r"Available DataModels:\s*([^\n]*)", state_text or "")
    if not m:
        return None
    return {x.strip() for x in m.group(1).split(",") if x.strip()}


_PLAY_DMS = {"Server", "Client"}


def is_playing(have):
    """Is a playtest running? Judged by Server/Client: since Studio 0.751 Edit stays usable during Play, so
    "Edit is available" no longer means "stopped"."""
    return bool(have and have & _PLAY_DMS)


def view_datamodel(have):
    """The datamodel whose viewport Studio is showing, which is the only one `screen_capture` can take."""
    if have and "Client" in have:
        return "Client"
    return "Edit" if not have or "Edit" in have else "Client"


def preflight_play(session, datamodels=("Server",)):
    """Refuse before running anything when the needed Play datamodel is not up.

    Without this a test started in Edit mode failed deep inside execute_luau with a datamodel error
    that did not say "press Play". An unrecognised state text is not a refusal: the run goes ahead
    and execute_luau gives its own answer.
    """
    state = session.call("get_studio_state", {"studio_id": session.studio_id})
    have = available_datamodels(state)
    if have is None:
        return None
    missing = [dm for dm in datamodels if dm not in have]
    if missing:
        raise ForgeError("RBF-PLAY-001",
                         "start Play first: the %s datamodel is not running (available: %s)"
                         % ("/".join(missing), ", ".join(sorted(have)) or "none"),
                         hint="press Play in Studio, or call start_stop_play(is_start=true); "
                              "servertest runs inside a live playtest")
    return have


def preflight_edit(session):
    """Refuse an Edit-datamodel write when a playtest has taken the Edit datamodel away.

    Before Studio 0.751 `get_studio_state` listed only Client and Server during Play; an Edit
    `execute_luau` then did not raise but answered with text, so every file came back `unverified` and
    the push reported zero files synced with no reason (field report from a production project,
    2026-11). A Studio that lists Edit beside them accepts the write, and `push` reports that the
    running playtest still has the old sources. Unrecognised wording is not a refusal.
    """
    state = session.call("get_studio_state", {"studio_id": session.studio_id})
    have = available_datamodels(state)
    if have is None or "Edit" in have or not have & {"Server", "Client"}:
        return have
    raise ForgeError("RBF-PLAY-002",
                     "stop Play first: push writes the Edit sources and a playtest is running "
                     "(available: %s)" % ", ".join(sorted(have)),
                     hint="press Stop in Studio or call start_stop_play(is_start=false), push, then start "
                          "Play again so the servers run the new sources")


_TEST_HOSTS = {
    # datamodel -> (script class, Luau expression for the parent). A LocalScript runs from the local
    # player's PlayerScripts; Studio lets execute_luau set its Source in the Client datamodel.
    "Server": ("Script", "game:GetService('ServerScriptService')"),
    "Client": ("LocalScript", "game:GetService('Players').LocalPlayer:WaitForChild('PlayerScripts')"),
}


# One execute_luau call may hold a test this long. A longer wait is many short calls (_run_polled): a 300 s
# call came back as a request timeout (live 2026-11-25), and a call Studio cuts never reaches its Destroy.
ONE_CALL_SECONDS = 240
POLL_SECONDS = 20


def _session_seconds(seconds):
    """The Session timeout for a hosted run that may take `seconds`."""
    return min(seconds, ONE_CALL_SECONDS) + 30


def _begin_code(attr, marker):
    # The console has no timestamps and outlives runs; the marker is where this run's output begins,
    # so a failure keeps only what the run printed (console_since).
    return (("print(%s)\n" % long_string(marker) if marker else "")
            + "workspace:SetAttribute(%s, nil)\nlocal t0 = os.clock()\n" % _quote(attr))


def _ready_code(ready, seconds):
    rpath, rattr, rvalue = ready
    return (
        "local function rbfReadyTarget()\n"
        "  local inst = game\n"
        "  for _, n in {%s} do\n"
        "    if inst == game and n == 'workspace' then inst = workspace\n"
        "    elseif inst then inst = inst:FindFirstChild(n) end\n"
        "  end\n"
        "  return inst\n"
        "end\n"
        "local rbfWant = %s\n"
        "local function rbfReady()\n"
        "  local inst = rbfReadyTarget()\n"
        "  return inst ~= nil and tostring(inst:GetAttribute(%s)) == rbfWant\n"
        "end\n"
        "while not rbfReady() and os.clock() - t0 < %d do task.wait(0.25) end\n"
        "if not rbfReady() then return 'NOT_READY ' .. %s end\n"
        % (", ".join(_quote(x) for x in rpath), long_string(rvalue), _quote(rattr), seconds,
           _quote(".".join(rpath + [rattr]) + " never became the expected value"))
    )


def _host_code(src, datamodel, tag=None):
    klass, parent = _TEST_HOSTS[datamodel]
    return (
        "local s = Instance.new('%s')\n" % klass
        + "s.Name = 'RbforgeServerTest'\n"
        "s.Source = %s\n" % long_string(src)
        + ("s:SetAttribute('RbforgeRun', %s)\n" % tag if tag else "")
        + "s.Parent = %s\n" % parent
    )


def _wait_code(attr, seconds):
    # The test may report on workspace or on its own Script (script:SetAttribute), as many existing
    # suites do; both count. `s` is the test Script.
    a = _quote(attr)
    return ("local function rbfResult() return workspace:GetAttribute(%s) or s:GetAttribute(%s) end\n" % (a, a)
            + "while rbfResult() == nil and os.clock() - t0 < %d do task.wait(0.5) end\n" % seconds
            + "local rbfOut = rbfResult()\n")


def _server_test_code(src, attr, timeout, datamodel="Server", ready=None, grace=0.0, keep=False, marker=None):
    """The whole run as one execute_luau call."""
    code = _begin_code(attr, marker)
    if ready:
        code += _ready_code(ready, timeout)
    code += _host_code(src, datamodel) + _wait_code(attr, timeout)
    if grace and grace > 0:
        # Destroying the Script kills every thread it started (so do Parent = nil and Disabled),
        # including task.delay work the test triggered inside game code, such as a delayed body
        # removal after a kill. A grace period lets that deferred work finish before cleanup.
        code += "if rbfOut ~= nil then task.wait(%s) end\n" % repr(float(grace))
    if not keep:
        code += "s:Destroy()\n"
    code += "return tostring(rbfOut or 'TIMEOUT')\n"
    return code


def _run_polled(s, src, attr, timeout, datamodel, ready, grace, keep, marker):
    """The same run as many short calls: one starts the test Script, short ones wait for its result and the
    last destroys it, also when a wait failed. Works on every Studio build and has no upper limit."""
    tag = _quote(_run_id())
    find = ("local s = nil\nfor _, c in (%s):GetChildren() do\n"
            "  if c:GetAttribute('RbforgeRun') == %s then s = c end\nend\n" % (_TEST_HOSTS[datamodel][1], tag))
    deadline = time.time() + timeout

    def slice_seconds():
        return max(1, min(POLL_SECONDS, int(deadline - time.time())))

    begin = _begin_code(attr, marker)
    while ready:
        out = str(s.luau(begin + _ready_code(ready, slice_seconds()) + "return 'READY'\n", datamodel) or "")
        begin = "local t0 = os.clock()\n"  # the marker and the cleared attribute belong to the first call
        if out.startswith("READY"):
            break
        if not out.startswith("NOT_READY") or time.time() >= deadline:
            return out
    try:
        out = str(s.luau(begin + _host_code(src, datamodel, tag) + "return 'STARTED'\n", datamodel) or "")
        wait = (find + "if not s then\n  local early = workspace:GetAttribute(%s)\n"
                "  return if early ~= nil then 'DONE ' .. tostring(early) else 'GONE'\nend\n"
                "local t0 = os.clock()\n" % _quote(attr))
        while out.startswith(("STARTED", "WAIT")):
            if time.time() >= deadline:
                return "TIMEOUT"
            out = str(s.luau(wait + _wait_code(attr, slice_seconds())
                             + "return if rbfOut ~= nil then 'DONE ' .. tostring(rbfOut) else 'WAIT'\n",
                             datamodel) or "")
        if out.startswith("DONE "):
            if grace:
                time.sleep(float(grace))  # deferred work the test started, see _server_test_code
            return out[5:]
        if out.startswith("GONE"):
            return "TIMEOUT: the test Script is gone (destroyed, or Play restarted) and never reported"
        return out  # Studio's own words: an error is the result, never a reason to ask again
    finally:
        if not keep:
            try:
                s.luau(find + "if s then s:Destroy() end\nreturn 'OK'\n", datamodel)
            except ForgeError:
                pass  # Play or the connection ended, and the Script with it; the run's own answer matters


def _run_hosted(s, src, attr, timeout, datamodel, ready=None, grace=0.0, keep=False, marker=None):
    """Run `src` as a temporary Script in the game and return what it reported, as text."""
    if timeout + grace > ONE_CALL_SECONDS:
        return _run_polled(s, src, attr, timeout, datamodel, ready, grace, keep, marker)
    return s.luau(_server_test_code(src, attr, timeout, datamodel, ready, grace, keep, marker), datamodel)


def _classify(out):
    # The test writes "PASS ..." or "FAIL ..."; a substring test let NOT_PASS through as a pass.
    first = next((line.strip() for line in (out or "").splitlines() if line.strip()), "")
    outcome = "pass" if re.match(r"^PASS\b", first) else (
        "fail" if re.match(r"^(FAIL|NOT_PASS|TIMEOUT|NOT_READY)\b", first) else "unknown")
    return first, outcome


def _check_test_args(attr, datamodel, grace):
    if not isinstance(attr, str) or not _ATTR_NAME.match(attr):
        raise ForgeError("RBF-ARG-002", "%r is not a valid Roblox attribute name" % (attr,),
                         hint="use letters, digits and underscores (max 100), not starting with RBX")
    if datamodel not in _TEST_HOSTS:
        raise ForgeError("RBF-ARG-002", "datamodel %r is not Server or Client" % (datamodel,))
    try:
        ok = not isinstance(grace, bool) and float(grace) >= 0
    except (TypeError, ValueError):
        ok = False
    if not ok:
        raise ForgeError("RBF-ARG-002", "grace %r is not a non-negative number of seconds" % (grace,))


CONSOLE_FALLBACK_LINES = 200
_CONSOLE_ERROR = re.compile(r"(?i)\berror\b|stack begin|\bexception\b|attempt to |script '[^']*', line \d+|"
                            r"infinite yield|\bFAIL\b")


def console_since(session, marker):
    """What the Studio console printed from `marker` on: {text, found, tail, errors} or {error}.

    `get_console_output` is plain text, oldest first, with no timestamps, and it outlives a run, so the
    marker printed at the start of the run is the only reliable boundary. Without it (a console Studio
    trimmed, or a run that died before printing) the last CONSOLE_FALLBACK_LINES lines are kept and
    `found` says so.
    """
    try:
        text = session.call("get_console_output", {"studio_id": session.studio_id}) or ""
    except ForgeError as exc:
        return {"error": "%s: %s" % (exc.code, exc.message)}
    lines = text.splitlines()
    start = None
    if marker:
        for i in range(len(lines) - 1, -1, -1):
            if marker in lines[i]:
                start = i
                break
    kept = lines[start:] if start is not None else lines[-CONSOLE_FALLBACK_LINES:]
    meaningful = [ln.rstrip() for ln in kept if ln.strip() and (not marker or marker not in ln)]
    errors = []
    for ln in meaningful:
        if _CONSOLE_ERROR.search(ln) and ln not in errors:
            errors.append(ln)
    return {"text": "\n".join(kept), "found": start is not None, "tail": meaningful[-15:], "errors": errors[:20]}


def _run_id():
    return "%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), os.urandom(3).hex())


def server_test(path, attr, timeout=120, studio_id=None, datamodel="Server", ready=None, grace=0.0,
                keep=False, session=None, forensics=False, source=None):
    """Run a test file as a temporary Script in a running Play session, so it shares the game's module
    cache (execute_luau has its own). The test sets `attr` to "PASS ..." or "FAIL ..." on workspace or on
    its own Script.

    `datamodel="Client"` runs it as a LocalScript in the local player's PlayerScripts. `ready` is a
    `path.Attribute=value` spec waited for before the test starts. Cleanup destroys the test Script,
    which kills every thread it started: `grace` waits that many seconds after the result first, and
    `keep` leaves the Script in place (stopping Play discards it).

    `forensics=True`: the run prints a marker first; a run that does not pass reads the console before
    returning (`console` in the result, see console_since), and an execute_luau error becomes an `error`
    outcome instead of an exception, so a streak or suite keeps its evidence. Nothing is written to disk.
    """
    _check_test_args(attr, datamodel, grace)
    ready_spec = parse_ready(ready) if ready else None
    # `source` is the text snapshotted when the suite was loaded: a branch merged mid-run must not change
    # what a long run tests.
    src = (source if source is not None else _read_source(path, "test file")).replace("\r\n", "\n")
    # A test that never writes the attribute cannot report: the runner would sit for the full timeout
    # and call it TIMEOUT, which hides the real mistake. Only executable text counts - a mention in a
    # comment or a string is not a report - and a dynamically built attribute name is fine, because
    # the decision is "does this file call SetAttribute at all", not "does it contain this literal".
    if "SetAttribute" not in _lua_code_only(src):
        return {
            "test": path,
            "result": "INVALID: the test never calls SetAttribute for %s" % attr,
            "outcome": "fail",
            "passed": False,
            "reason": "a test that cannot report cannot pass; end it with "
                      'workspace:SetAttribute("%s", "PASS ...") or "FAIL ..." '
                      "(script:SetAttribute works too)" % attr,
        }
    run_id = _run_id()
    marker = "[rbforge] run %s begins: %s" % (run_id, os.path.basename(path)) if forensics else None

    def go(s):
        try:
            out = _run_hosted(s, src, attr, timeout, datamodel, ready_spec, float(grace), keep, marker)
        except ForgeError as exc:
            if not forensics:
                raise
            res = {"test": path, "result": "ERROR %s: %s" % (exc.code, exc.message), "outcome": "error",
                   "passed": False}
        else:
            first, outcome = _classify(out)
            res = {"test": path, "result": first, "outcome": outcome, "passed": outcome == "pass"}
        if forensics:
            res["run_id"] = run_id
            if not res["passed"]:
                # Read now: the next run, a restart or the agent's Stop would take this state away.
                res["console"] = console_since(s, marker)
        return res

    if session is not None:
        return go(session)
    with Session(studio_id, timeout=_session_seconds(timeout + float(grace))) as s:
        preflight_play(s, (datamodel,))
        return go(s)


def _entry_keys(entry):
    """Names `--only` accepts for an entry: its name, its file's basename, and that basename without the
    script suffix (`Combat.server.luau` -> `Combat`)."""
    base = os.path.basename(entry["file"])
    keys = {entry["name"], base}
    for suffix in rojo_tree.SCRIPT_SUFFIXES:
        if base.endswith(suffix):
            keys.add(base[: -len(suffix)])
            break
    return keys


def select_entries(entries, only):
    """Keep the entries `only` names (a comma list or a list), in manifest order. A name that matches
    nothing is an argument error that lists the names there are: zero suites run must never read as a pass."""
    if not only:
        return entries
    wanted = [w.strip() for w in (only.split(",") if isinstance(only, str) else only) if w and w.strip()]
    if not wanted:
        raise ForgeError("RBF-ARG-002", "--only is empty")
    unknown = [w for w in wanted if not any(w in _entry_keys(e) for e in entries)]
    if unknown:
        raise ForgeError("RBF-ARG-002", "--only: no suite named %s" % ", ".join(unknown),
                         hint="names in this manifest: %s" % ", ".join(e["name"] for e in entries))
    return [e for e in entries if any(w in _entry_keys(e) for w in wanted)]


def worst_case_seconds(entries, repeat=1, restart=False, play_timeout=90.0):
    """Upper bound of a run: every entry's timeout and grace, per run, plus a Play restart per run."""
    per_run = sum(e["timeout"] + e["grace"] for e in entries)
    return (per_run + (play_timeout if restart else 0)) * max(1, repeat or 1)


def budget(results):
    """Where the time went, slowest first: per name the seconds (summed over runs), share of the total,
    runs, and the timeout it was given. Delete or split what tops this list."""
    per = {}
    for r in results:
        b = per.setdefault(r.get("name") or r.get("test"), {"seconds": 0.0, "runs": 0, "timeout": r.get("timeout")})
        b["seconds"] += float(r.get("seconds") or 0)
        b["runs"] += 1
    total = sum(b["seconds"] for b in per.values())
    rows = [{"name": n, "seconds": round(b["seconds"], 2), "runs": b["runs"],
             "share": round(b["seconds"] / total, 3) if total else 0.0, "timeout": b["timeout"]}
            for n, b in per.items()]
    rows.sort(key=lambda x: -x["seconds"])
    return {"total_seconds": round(total, 2), "suites": rows}


def render_budget(b, top=8):
    """One stderr line per slow suite, for deleting or splitting the ones that cost the most."""
    lines = ["budget: %.1fs over %d suite(s), slowest first:" % (b["total_seconds"], len(b["suites"]))]
    for row in b["suites"][:top]:
        lines.append("  %6.1fs %4.0f%%  %s%s" % (row["seconds"], row["share"] * 100, row["name"],
                                                 " (x%d)" % row["runs"] if row["runs"] > 1 else ""))
    if len(b["suites"]) > top:
        lines.append("  ... %d more (all in the JSON `budget`)" % (len(b["suites"]) - top))
    return "\n".join(lines)


def load_suite(manifest, only=None):
    """Validated suite entries from a JSON manifest: a list, or {"suites": [...]}.

    Each entry: file (relative to the manifest), attr, and optionally datamodel (Server/Client),
    timeout (seconds, default 120), ready, grace, keep and name. `only` keeps the named entries.
    """
    try:
        with open(manifest, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ForgeError("RBF-ARG-001", "cannot read suite manifest %s: %s" % (manifest, exc))
    entries = data.get("suites") if isinstance(data, dict) else data
    if not isinstance(entries, list) or not entries:
        raise ForgeError("RBF-ARG-002", "suite manifest %s has no suites" % manifest,
                         hint='{"suites": [{"file": "tests/Combat.server.luau", "attr": "CombatTest"}]}')
    base = os.path.dirname(os.path.abspath(manifest))
    out = []
    for i, e in enumerate(entries):
        if not isinstance(e, dict) or not isinstance(e.get("file"), str):
            raise ForgeError("RBF-ARG-002", "suite #%d needs a \"file\"" % (i + 1))
        dm = e.get("datamodel", "Server")
        grace = e.get("grace", 0)
        _check_test_args(e.get("attr"), dm, grace)
        timeout = e.get("timeout", 120)
        if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
            raise ForgeError("RBF-ARG-002", "suite #%d timeout %r is not a positive integer" % (i + 1, timeout))
        if e.get("ready"):
            parse_ready(e["ready"])
        path = e["file"] if os.path.isabs(e["file"]) else os.path.join(base, e["file"])
        out.append({"name": e.get("name") or e["file"], "file": path, "attr": e["attr"], "datamodel": dm,
                    "timeout": timeout, "ready": e.get("ready"), "grace": float(grace),
                    "keep": bool(e.get("keep"))})
    return [_snapshot(e) for e in select_entries(out, only)]


def _snapshot(entry):
    """Read the test once, now, and keep its text and digest on the entry. Every run of a long suite or
    streak then executes what was on disk when it started, and the report says which bytes those were.
    An unreadable file stays an entry so that suite fails alone (`source` None, read again at run time)."""
    try:
        text = _read_source(entry["file"], "test file").replace("\r\n", "\n")
    except ForgeError:
        entry["source"], entry["sha256"] = None, None
        return entry
    entry["source"] = text
    entry["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return entry


def manifest_digest(path):
    """sha256 of a suite manifest's bytes, or None when it cannot be read."""
    try:
        with open(path, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()
    except OSError:
        return None


def _run_entries(sess, suites, forensics=False, report=None):
    """Every entry once in an open session; one broken entry is that entry's failure, not the run's."""
    results = []
    for suite in suites:
        t0 = time.time()
        try:
            r = server_test(suite["file"], suite["attr"], suite["timeout"], datamodel=suite["datamodel"],
                            ready=suite["ready"], grace=suite["grace"], keep=suite["keep"], session=sess,
                            forensics=forensics, source=suite.get("source"))
        except ForgeError as exc:
            # One broken suite (a script error, a missing file) is that suite's failure, not the run's.
            r = {"test": suite["file"], "result": "ERROR %s: %s" % (exc.code, exc.message),
                 "outcome": "error", "passed": False}
        r["name"] = suite["name"]
        r["datamodel"] = suite["datamodel"]
        r["timeout"] = suite["timeout"]
        if suite.get("sha256"):
            r["source_sha256"] = suite["sha256"]
        r["seconds"] = round(time.time() - t0, 2)
        results.append(r)
        if report:
            report("%-5s %s (%s, %.1fs) %s" % (r["outcome"].upper(), r["name"], r["datamodel"],
                                               r["seconds"], r["result"]))
            for line in ((r.get("console") or {}).get("errors") or [])[:5]:
                report("      console: %s" % line)
    return results


def run_suite(manifest, studio_id=None, report=None, forensics=False, only=None, suites=None):
    """Run every suite in one Studio session. `report(line)` gets one line per suite as it finishes.
    `only` keeps the named suites; `suites` passes entries already loaded (and snapshotted)."""
    suites = suites if suites is not None else load_suite(manifest, only)
    longest = max(s["timeout"] + s["grace"] for s in suites)
    with Session(studio_id, timeout=_session_seconds(longest)) as sess:
        preflight_play(sess, sorted({s["datamodel"] for s in suites}))
        results = _run_entries(sess, suites, forensics, report)
    failed = sum(1 for r in results if not r["passed"])
    return {"manifest": manifest, "suites": results, "passed": len(results) - failed, "failed": failed,
            "budget": budget(results)}


# ------------------------------------------------------------------ streaks
#
# "Three passes in a row, Play restarted between runs" was done by hand: Stop, Play, wait, run, count.
# A streak run owns that loop, and keeps the console of the run that broke it.

def _modes(session):
    return available_datamodels(session.call("get_studio_state", {"studio_id": session.studio_id}))


def _wait_modes(session, want, what, timeout, poll):
    deadline = time.time() + timeout
    have = None
    while True:
        have = _modes(session)
        if have is not None and want(have):
            return have
        if time.time() >= deadline:
            raise ForgeError("RBF-PLAY-003", "Studio did not reach %s within %.0fs (available: %s)"
                             % (what, timeout, ", ".join(sorted(have or ())) or "unknown"),
                             hint="look at Studio: a dialog, a compile error or a long load can hold Play; "
                                  "raise --play-timeout for a slow place")
        time.sleep(poll)


def restart_play(session, datamodels=("Server",), timeout=90.0, poll=0.5):
    """Stop any running playtest, start a fresh one and wait until `datamodels` exist.

    `start_stop_play` can answer before the datamodels are up, so the state is polled. Unrecognised
    state wording is a refusal here (unlike the preflights): restarting blind could stop Play mid-load.
    """
    have = _modes(session)
    if have is None:
        raise ForgeError("RBF-PLAY-003", "cannot read get_studio_state; Play was not restarted",
                         hint="restart Play by hand and run without --restart")
    if have & _PLAY_DMS:
        session.call("start_stop_play", {"is_start": False, "studio_id": session.studio_id})
        _wait_modes(session, lambda h: "Edit" in h and not h & _PLAY_DMS, "Edit", timeout, poll)
    session.call("start_stop_play", {"is_start": True, "studio_id": session.studio_id})
    return _wait_modes(session, lambda h: all(dm in h for dm in datamodels),
                       "Play (%s)" % "/".join(datamodels), timeout, poll)


def single_entry(path, attr="RbforgeTest", timeout=120, datamodel="Server", ready=None, grace=0.0, keep=False):
    """One test file as a suite entry, validated the same way a manifest entry is."""
    _check_test_args(attr, datamodel, grace)
    if ready:
        parse_ready(ready)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        raise ForgeError("RBF-ARG-002", "timeout %r is not a positive integer" % (timeout,))
    _read_source(path, "test file")
    return _snapshot({"name": path, "file": path, "attr": attr, "datamodel": datamodel, "timeout": timeout,
                      "ready": ready, "grace": float(grace), "keep": bool(keep)})


def run_streak(entries, repeat, restart=False, keep_going=False, studio_id=None, report=None,
               play_timeout=90.0, poll=0.5):
    """Run `entries` (from load_suite or single_entry) `repeat` times in one Studio session.

    A run passes when every entry passes. Without `keep_going` the first failed run ends the streak
    and Play is left as that run left it, so the failure can be inspected. `restart` gives every run,
    the first included, a fresh Play session (and starts Play from Edit). Every non-passing entry
    carries the console it printed (server_test forensics).
    """
    if isinstance(repeat, bool) or not isinstance(repeat, int) or not 1 <= repeat <= 100:
        raise ForgeError("RBF-ARG-002", "--repeat %r is not a whole number from 1 to 100" % (repeat,))
    if not entries:
        raise ForgeError("RBF-ARG-002", "nothing to run")
    dms = sorted({e["datamodel"] for e in entries})
    longest = max(e["timeout"] + e["grace"] for e in entries)
    batch = _run_id()
    runs = []
    with Session(studio_id, timeout=max(_session_seconds(longest), play_timeout + 30)) as sess:
        if not restart:
            preflight_play(sess, dms)
        for i in range(1, repeat + 1):
            t0 = time.time()
            if restart:
                try:
                    restart_play(sess, dms, play_timeout, poll)
                except ForgeError as exc:
                    runs.append({"run": i, "passed": False, "restarted": False, "seconds": 0.0,
                                 "error": "%s: %s" % (exc.code, exc.message), "tests": []})
                    if report:
                        report("run %d/%d: Play restart failed: %s" % (i, repeat, exc.message))
                    break
            tests = _run_entries(sess, entries, True,
                                 (lambda line, i=i: report("  [%d] %s" % (i, line))) if report else None)
            ok = all(t["passed"] for t in tests)
            runs.append({"run": i, "passed": ok, "restarted": restart, "seconds": round(time.time() - t0, 2),
                         "tests": tests})
            if report:
                report("run %d/%d: %s" % (i, repeat, "PASS" if ok else "FAIL"))
            if not ok and not keep_going:
                break
    best = cur = 0
    for r in runs:
        cur = cur + 1 if r["passed"] else 0
        best = max(best, cur)
    passes = sum(1 for r in runs if r["passed"])
    return {"batch": batch, "wanted": repeat, "restart": restart, "runs": runs, "ran": len(runs),
            "passes": passes, "failures": len(runs) - passes, "best_streak": best,
            "passed": len(runs) == repeat and passes == repeat,
            "play_left": "running as the last run left it" if runs else "untouched",
            "budget": budget([t for r in runs for t in r["tests"]])}

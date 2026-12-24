"""Static reviews: architecture + security.

Heuristics over Luau sources. Honest about their ceiling: these are LEADS
for a reader, not verdicts. Live-place review defers to the official MCP's
script_grep rather than pretending the disk has the whole game.
"""
import os
import re

from .errors import ForgeError
from . import luau_scope
from . import luau_text
from . import project as project_mod

_WRITE = r"\s*(?:[-+*/%^]|//)?=(?!=)"
_CURRENCY = frozenset({"coin", "coins", "cash", "money", "gem", "gems"})
_HEALTH_WRITE = re.compile(r"([\w\])]+)\s*\.\s*Health" + _WRITE)
_VALUE_WRITE = re.compile(r"([\w.]+)\s*\.\s*Value" + _WRITE)
_DAMAGE_CALL = re.compile(r":\s*TakeDamage\s*\(")
_ATTRIBUTE_WRITE = re.compile(r":\s*SetAttribute\s*\(\s*[\"'](\w+)[\"']")
_MAKES_LEADERSTATS = re.compile(r"\.\s*Name\s*=\s*[\"']leaderstats[\"']")
_ASSIGN = re.compile(r"(?<![\w.])(\w+)\s*(?::[^=\n]*)?=(?!=)([^\n]*)")


def _holders(code, source):
    """Variables of this file whose value comes from an expression that matches `source`, directly or
    through another such variable. A table that merely holds one is not one."""
    found, assigned = set(), [(name, value) for name, value in _ASSIGN.findall(code) if "{" not in value]
    while True:
        more = {name for name, value in assigned
                if source.search(value) or found.intersection(re.findall(r"(?<![\w.])\w+", value))}
        if more <= found:
            return found
        found |= more


def client_writes(code):
    """(what, line) for each kind of server-owned state that this client code writes. `code` is
    `luau_text.masked(text, keep_strings=True)`: a comment that names leaderstats writes nothing.

    Reading a balance, drawing it, or keeping it in the HUD's own table is what a client is for; the
    leads are writes to a humanoid, to the value objects of leaderstats and to currency attributes.
    """
    humanoids = _holders(code, re.compile(r"Humanoid\b"))
    stats = _holders(code, re.compile(r"leaderstats"))
    # A NumberValue the client made itself, to tween a counter, is not replicated state.
    own = {name for name, value in _ASSIGN.findall(code) if re.match(r"\s*Instance\.new\s*\(", value)}
    hits = []

    def add(what, pos):
        if all(what != seen for seen, _line in hits):
            hits.append((what, code.count("\n", 0, pos) + 1))

    for m in _HEALTH_WRITE.finditer(code):
        holder = m.group(1)
        if holder in humanoids or "hum" in luau_scope.words(holder) or "humanoid" in holder.lower() \
                or (holder[-1] in ")]" and "Humanoid" in code[max(0, m.start(1) - 60):m.end(1)]):
            add("sets Humanoid.Health directly", m.start())
    m = _DAMAGE_CALL.search(code)
    while m and re.search(r"\bfunction\s+[\w.]*$", code[max(0, m.start() - 80):m.start()]):
        m = _DAMAGE_CALL.search(code, m.end())  # a method of that name, not a call
    if m:
        add("applies damage", m.start())
    for m in _VALUE_WRITE.finditer(code):
        path = m.group(1).split(".")
        if path[0] in own:
            continue
        if path[0] in stats or "leaderstats" in path:
            add("writes a leaderstats value", m.start())
        elif _CURRENCY.intersection(luau_scope.words(path[-1])):
            add("writes a currency value", m.start())
    for m in _ATTRIBUTE_WRITE.finditer(code):
        if _CURRENCY.intersection(luau_scope.words(m.group(1))):
            add("writes a currency attribute", m.start())
    m = _MAKES_LEADERSTATS.search(code)
    if m:
        add("creates leaderstats", m.start())
    return hits


# Calls that hand the thread back to the scheduler: task.wait, any event's :Wait() (RunService.Heartbeat
# included), the engine's yielding *Async methods, a remote's answer, a promise and coroutine.yield.
_YIELD = re.compile(r"\btask\.wait\s*\(|:\s*(?:Wait|await|expect|InvokeServer|InvokeClient|\w+Async)\s*\(|"
                    r"(?<![\w.:])wait\s*\(|\bcoroutine\.yield\s*\(")
_LEAVES = re.compile(r"\breturn\b|(?<![\w.:])error\s*\(")


# Calls that never yield, and words that look like calls (`if (`): they say nothing about a loop's pace.
_NO_YIELD = re.compile(r"(?:math|table|string|os|bit32|utf8|buffer|debug|task|coroutine|vector|Vector[23]|CFrame|"
                       r"Color3|UDim2?|Instance|Random)\.\w+$|(?:print|warn|tostring|tonumber|type|typeof|pairs|"
                       r"ipairs|next|select|assert|unpack|setmetatable|rawget|rawset|if|elseif|while|until|and|or|"
                       r"not|in|then|do|else|return|function)$")


def _blank(text, spans):
    for a, b in spans:
        text = text[:a] + " " * (b - a) + text[b:]
    return text


def _own(body, kinds=("function",)):
    """The text of a block without its inner blocks of these kinds: what the block itself runs."""
    return _blank(body, [(a, b) for kind, a, b in luau_text.blocks(body) if a > 0 and kind in kinds])


def _busy_loops(text):
    """(line, unknown calls) for each `while true do` that neither yields nor ends as far as this file shows.

    What the loop runs counts: not the body of a function it creates, but the body of a function of this
    file that it calls. A `break` inside an inner loop leaves that loop only. A call to another module may
    yield, so it is named instead of being called a hang.
    """
    bare = luau_text.masked(text)
    scope, out = luau_scope.Scope(bare), []
    for m in re.finditer(r"\bwhile\s+true\s+do\b", bare):
        do_at = m.end() - 2
        body = bare[do_at:luau_text.block_end(bare, do_at)]
        own = _own(body)
        if _YIELD.search(own) or _LEAVES.search(own) or re.search(
                r"\bbreak\b", _own(body, ("function", "loop", "repeat"))):
            continue
        calls = {name: scope.find(name) for name in re.findall(r"([A-Za-z_][\w.:]*)\s*\(", own)}
        if any(i is not None and _YIELD.search(_own(scope.body(i))) for i in calls.values()):
            continue
        out.append((bare.count("\n", 0, m.start()) + 1,
                    sorted(name for name, i in calls.items() if i is None and not _NO_YIELD.match(name))))
    return out


def _collect_sources(path, include_snapshots=False):
    if path:
        det = project_mod.detect(path)
        root = det["path"]
        files = list(project_mod._walk_sources(root))
        if not include_snapshots:
            # Recovery copies and git-ignored files are not the game being shipped.
            files, _skipped = project_mod.shipped_sources(root, files)
    else:
        raise ForgeError("RBF-ARG-001",
                         "no source path; for live places use the official MCP's "
                         "script_grep with the patterns this review reports")
    return [(os.path.relpath(f, root).replace("\\", "/"), f) for f in files], root


def _read(rel_full):
    try:
        with open(rel_full[1], encoding="utf-8", errors="replace") as fh:
            return rel_full[0], fh.read()
    except OSError:
        return rel_full[0], ""


def security(path=None, live=False, sources=None):
    """Find client-authority writes and remote handlers worth reading.

    `sources` is an already collected `[(rel, full)]` list of shipped files (audit passes its own, so
    the tree is not walked and git-checked twice); by default they are collected from `path`.
    """
    if live:
        from .errors import ForgeError as FE
        raise FE("RBF-VERIFY-004",
                 "live security review should use the official MCP's script_grep "
                 "(patterns: OnServerEvent, .Health =, leaderstats)",
                 hint="run script_grep via the Roblox Studio MCP, then read hits")
    if sources is None:
        sources, _root = _collect_sources(path)

    findings = []
    client_files = []
    for rel, full in sources:
        code = luau_text.masked(_read((rel, full))[1], keep_strings=True)
        low = code.lower()
        if project_mod.side(rel) == "client":
            client_files.append(rel)
            for why, line in client_writes(code):
                findings.append({"severity": "high", "file": rel, "line": line, "why": "client code %s" % why})
        if "onserverevent" in low:
            # server-side handler: look for the absence of guards nearby
            has_guard = any(g in low for g in ("typeof(", "if not", "tonumber(",
                                               "math.clamp", "os.clock", "tick()"))
            findings.append({"severity": "info" if has_guard else "medium",
                             "file": rel,
                             "why": ("remote handler present; guard heuristics seen"
                                     if has_guard else
                                     "remote handler without obvious type/rate guard - READ IT")})

    sev_rank = {"high": 0, "medium": 1, "low": 2, "info": 3}
    findings.sort(key=lambda f: (sev_rank[f["severity"]], f["file"]))
    return {
        "scope": path or "(cwd)",
        "files_scanned": len(sources),
        "client_scripts": len(client_files),
        "findings": findings[:50],
        "rule": "RemoteEvent != authorization. Every handler validates types, ranges, ownership, state, rate.",
        "limits": ["static heuristic scan - findings are leads, verify by reading the code"],
    }


def architecture(path=None, live=False):
    """Placement/monolith/ownership review over filesystem sources."""
    sources, root = _collect_sources(path)
    findings = []
    big = []
    for rel, full in sources:
        text = _read((rel, full))[1]
        lines = text.count("\n") + 1
        if lines > 300:
            big.append({"file": rel, "lines": lines,
                        "why": "monolith candidate - split by system"})
        if re.search(r"Instance\.new\(\s*[\"']Script[\"']\s*\)", luau_text.masked(text, keep_strings=True)):
            findings.append({"severity": "low", "file": rel,
                             "why": "creates Script instances at runtime - usually a design smell"})
        for line, unknown in _busy_loops(text):
            findings.append({
                "severity": "medium" if unknown else "high", "file": rel, "line": line,
                "why": "while true do with no yield in this file - hang risk unless %s waits" % ", ".join(unknown[:3])
                       if unknown else "while true do whose body never yields - hang risk"})

    big.sort(key=lambda b: -b["lines"])
    return {
        "scope": path or "(cwd)",
        "files_scanned": len(sources),
        "findings": findings[:50],
        "monoliths": big[:10],
        "ownership_rule": "SERVER owns truth; CLIENT owns input/presentation; SHARED owns contracts/config.",
        "limits": ["static heuristic scan - findings are leads, not verdicts"],
    }

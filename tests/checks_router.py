# Checks for the router skill, its references, the kit notes and the knowledge files: a guide that names a
# command, flag, probe, tool or file that does not exist sends every agent down a dead end. Runs inside
# tests/run_tests.py's namespace: `check`, `os`, `sys`, `re` are already in scope.
import argparse as _router_ap

_ROUTER_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ROUTER_SKILL = os.path.join(_ROUTER_ROOT, "skills", "roblox-game-development")


def _router_read(*parts):
    with open(os.path.join(_ROUTER_ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _router_docs():
    """(relative path, text) of the router, its references, the kit notes and the knowledge files."""
    out = []
    for top in ("skills/roblox-game-development", "templates/kits", "knowledge"):
        for base, _, names in os.walk(os.path.join(_ROUTER_ROOT, *top.split("/"))):
            for name in sorted(names):
                if name.endswith(".md"):
                    rel = os.path.relpath(os.path.join(base, name), _ROUTER_ROOT)
                    out.append((rel.replace(os.sep, "/"), _router_read(rel)))
    assert len(out) > 25, "the guides moved: %d found" % len(out)
    return out


def _router_commands():
    import rbforge_cli
    for action in rbforge_cli.build_parser()._actions:
        if isinstance(action, _router_ap._SubParsersAction):
            return {name: {o for a in p._actions for o in a.option_strings}
                    for name, p in action.choices.items()}
    raise AssertionError("the CLI has no subcommands")


def _router_code(text):
    """Every fenced line and inline code span; a `\\` at a line end continues the command."""
    text = re.sub(r"\\\r?\n\s*", " ", text)
    for block in re.findall(r"(?ms)^\s*```[^\n]*\n(.*?)^\s*```", text):
        for line in block.splitlines():
            yield line
    prose = re.sub(r"(?ms)^\s*```[^\n]*\n.*?^\s*```", "", text)
    for span in re.findall(r"`([^`]+)`", prose):
        yield " ".join(span.split())


@check("router: every command, flag, probe and MCP tool the guides name exists")
def _():
    from rbforge import probes
    commands = _router_commands()
    # The evidence and receipt commands arrive with the observation store's CLI; drop this line with them in.
    commands = dict({"evidence": None, "receipt": None}, **commands)
    known_probes = {p["name"] for p in probes.catalog()}
    tools = set(re.findall(r"\brb_[a-z_]+", _router_read("mcp_server", "server.py")))
    bad, seen = [], 0
    for rel, text in _router_docs():
        for tool in re.findall(r"\brb_[a-z_]+[a-z]\b", text):
            if tool not in tools:
                bad.append("%s: MCP tool %s" % (rel, tool))
        for code in _router_code(text):
            for name, rest in re.findall(r"\brbforge ([a-z]+)\b([^|;#]*)", code):
                seen += 1
                if name not in commands:
                    bad.append("%s: rbforge %s" % (rel, name))
                    continue
                flags = commands[name]
                for flag in re.findall(r"(?<!\S)--[a-z][a-z-]*", rest):
                    if flags is not None and flag not in flags:
                        bad.append("%s: rbforge %s %s" % (rel, name, flag))
                probe = re.match(r"\s+([a-z]+(?:-[a-z]+)*)\b", rest) if name == "probe" else None
                if probe and probe.group(1) not in known_probes:
                    bad.append("%s: probe %s" % (rel, probe.group(1)))
    assert seen > 60, "the command pattern no longer matches the guides: %d" % seen
    assert not bad, "guides name what does not exist: %s" % bad


@check("router: the table sends each common request to a guide that exists, with room under the size cap")
def _():
    skill = _router_read("skills", "roblox-game-development", "SKILL.md")
    table = skill.split("| Building |", 1)[1].split("\n\n", 1)[0]
    rows = []
    for line in table.splitlines()[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        assert len(cells) == 3, line
        targets = set(re.findall(r"`([^`]+)`", cells[1] + cells[2]))
        assert targets, "a row that leads nowhere: %s" % line
        for target in targets:
            if target.startswith("references/"):
                assert os.path.isfile(os.path.join(_ROUTER_SKILL, *target.split("/"))), target
            elif target.startswith("roblox-"):
                assert os.path.isfile(os.path.join(_ROUTER_ROOT, "skills", target, "SKILL.md")), target
        rows.append((cells[0].lower(), targets))
    # What people ask for, by the word they use, and the guide that holds the answer.
    wants = {"shop": "roblox-game-systems", "pets": "roblox-game-systems", "daily reward": "roblox-game-systems",
             "weapons": "roblox-game-systems", "leaderboard": "roblox-data-stores", "saving": "roblox-data-stores",
             "cutscene": "roblox-input", "camera": "roblox-input", "gamepad": "roblox-input",
             "vr": "roblox-input", "mesh": "references/assets.md", "texture": "references/assets.md",
             "blender": "references/assets.md", "terrain": "roblox-world-building",
             "particles": "roblox-world-building", "vehicles": "roblox-physics", "ragdoll":
             "roblox-characters-animation", "viewmodel": "roblox-characters-animation", "enemies": "roblox-npc-ai",
             "music": "roblox-audio", "voice": "roblox-audio", "passes": "roblox-monetization",
             "bans": "roblox-security", "party|parties": "roblox-teleport-matchmaking", "lag": "roblox-performance",
             "badge": "roblox-analytics-liveops", "webhook": "roblox-open-cloud", "loading screen":
             "roblox-architecture", "menu": "roblox-ui", "localization": "roblox-docs"}
    lost = [word for word, guide in wants.items()
            if not any(re.search(r"\b(%s)" % word, asked) and guide in targets for asked, targets in rows)]
    assert not lost, "no row takes these requests to their guide: %s" % lost
    assert len(skill) <= 15500, "leave room under the 16,000 cap for the next fact: %d" % len(skill)


@check("router: shipped text uses a neutral drive in example paths, and quoted section names resolve")
def _():
    import subprocess
    done = subprocess.run(["git", "-C", _ROUTER_ROOT, "ls-files", "-z"], capture_output=True)
    if done.returncode:
        return "skip: not a git checkout"
    bad = []
    for rel in done.stdout.decode("utf-8").split("\0"):
        if not rel.endswith((".md", ".py", ".luau", ".json", ".ps1", ".toml", ".yml")) or rel.startswith("tests/"):
            continue
        if not os.path.isfile(os.path.join(_ROUTER_ROOT, *rel.split("/"))):
            continue
        for drive in re.findall(r"(?<![\w])([D-Z]):\\{1,2}\w", _router_read(*rel.split("/"))):
            bad.append("%s: %s:" % (rel, drive))
    assert not bad, "a private drive letter in an example path: %s" % bad
    # `"Section" in `references/x.md`` must be a heading (or a bold lead) of that file.
    for rel, text in _router_docs():
        flat = " ".join(text.split())
        for section, target in re.findall(r"\"([A-Z][^\"]{3,60}?),?\" in `(?:references/)?([a-z-]+\.md)`", flat):
            path = os.path.join(_ROUTER_SKILL, "references", target)
            assert os.path.isfile(path), "%s names %s" % (rel, target)
            with open(path, encoding="utf-8") as fh:
                there = fh.read()
            if not re.search(r"(?m)^(#+ |\*\*|- \*\*)[^\n]*%s" % re.escape(section), there):
                bad.append("%s: \"%s\" in %s" % (rel, section, target))
    assert not bad, "a pointer to a section that is gone: %s" % bad

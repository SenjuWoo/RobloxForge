"""Scaffold a new project: a working starter kit, not an empty folder.

`templates/starter` is a complete small game loop - explicit service loader, a named remote registry,
a rate limiter, a data service that cannot overwrite a profile it failed to read, a cleanup helper, a
HUD, and offline specs for every pure module. A new project starts from code that already passes the
gate and already runs, so the first session changes a working loop instead of inventing plumbing.
"""
import os
import re

from .errors import ForgeError
from . import paths
from . import planning
from . import types

_CHECKLIST = """# Verification checklist ({genre})

What you start with (already working - change it, do not rebuild it):

- `src/server/Main.server.luau` - starts services in a fixed order, owns the player lifecycle
- `src/server/Services/DataService.luau` - load/save; a failed read is never treated as a new player
- `src/server/Services/GameService.luau` - the sample loop: intent -> validate -> change -> publish
- `src/shared/Net.luau` - every remote, named in one list
- `src/shared/RateLimiter.luau`, `Cleaner.luau`, `Rules.luau` - reusable, unit tested
- `src/client/Main.client.luau` - HUD and input; shows server state, sends intents
- `tests/*.spec.luau` - offline specs (Lune); `tests/suites.json` - the live checks: `smoke`
  (`tests/Starter.server.luau`) and `pilot` (`tests/Pilot.client.luau`, the player's own input)

Run `rbforge check .` first - format, lint, types, unit specs and structure without opening Studio.
Then put the code in a place - `rbforge push ALL --project default.project.json` into an open Studio
Baseplate, or `rojo build dev.project.json -o game.rbxl` for a standalone test place with a floor and
a spawn - press Play and run `rbforge servertest --suite tests/suites.json` (`--only smoke` for one).

Slice 1 is DONE only when every box below has real evidence:
- [ ] `rbforge check .` reports pass (or states exactly what it skipped)
- [ ] `rbforge servertest --suite tests/suites.json` reports PASS in a Play session
- [ ] player spawns
- [ ] core action works end-to-end (playtested)
- [ ] progression step works
- [ ] failure/death behavior works
- [ ] console clean during all of the above
- [ ] screenshot captured AND inspected
- [ ] the owner played it (final acceptance; no automated run ticks this box, and work goes on meanwhile)

Expand only after proof. One system per change; add a spec for every new pure module, and a live suite
only when a spec cannot reach the thing (`rbforge templates qa-minimal`).
"""

# Pinned toolchain so the gate means the same thing on every machine.
# `rokit install` reads this; absent tools are reported as skips, not failures.
_ROKIT_HEAD = """# Pinned Luau toolchain (rbforge scaffold). Optional: the gate degrades to
# the structural rung when these are absent.
[tools]
"""
_ROKIT_TOOLS = ("rojo", "selene", "stylua", "luau-lsp", "lune")


def _rokit():
    """The scaffold's rokit.toml, pinned to the versions in the forge's own rokit.toml.

    The repository's rokit.toml is the one place a pin lives; copying its lines (rather than keeping a
    second list here) means a new project can never drift from the toolchain the forge is tested with.
    """
    source = os.path.join(paths.REPO_ROOT, "rokit.toml")
    try:
        with open(source, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise ForgeError("RBF-ARG-002", "cannot read the toolchain pins in %s: %s" % (source, exc),
                         hint="reinstall RobloxForge; rokit.toml ships with it")
    pins = dict(re.findall(r'(?m)^([\w-]+)\s*=\s*("[^"\n]+")', text))
    missing = [t for t in _ROKIT_TOOLS if t not in pins]
    if missing:
        raise ForgeError("RBF-ARG-002", "%s pins no version for %s" % (source, ", ".join(missing)),
                         hint="restore rokit.toml from the RobloxForge release")
    return _ROKIT_HEAD + "".join("%s = %s\n" % (t, pins[t]) for t in _ROKIT_TOOLS)

# No `aliases`: Roblox resolves a string require only from ./ ../ @self/ and @game/, while luau-lsp and Lune
# honour an alias, so code using one passes every offline check and has no module to load in the engine.
_LUAURC = """{
  "languageMode": "strict",
  "lint": { "*": true }
}
"""

_SELENE = 'std = "roblox"\n'

_STYLUA = """indent_type = "Tabs"
column_width = 120
quote_style = "AutoPreferDouble"
"""

_GITIGNORE = """# Build output and editor state
*.rbxl
*.rbxlx
*.rbxl.lock
*.rbxlx.lock
sourcemap.json
/build/
"""

# Each service gets its own folder node instead of a `$path` on the service itself: Rojo then owns
# only `Shared`, `Server` and `Client`, and leaves everything else in the place alone - the map,
# the lighting, models placed by hand.
_PROJECT = """{
  "name": "{genre}-game",
  "tree": {
    "$className": "DataModel",
    "ReplicatedStorage": {
      "Shared": { "$path": "src/shared" }
    },
    "ServerScriptService": {
      "Server": { "$path": "src/server" }
    },
    "StarterPlayer": {
      "StarterPlayerScripts": {
        "Client": { "$path": "src/client" }
      }
    }
  }
}
"""


# A standalone test place: the same code plus a floor and a spawn, so `rojo build` gives something
# a character can stand in. `default.project.json` stays code-only on purpose.
# Placement goes through `CFrame`: Rojo writes only serialized properties and silently drops `Position`,
# which left the floor and the spawn both at the origin with the spawn buried in the floor (found by
# the world-audit probe, 2026-11-18).
_DEV_PROJECT = """{
  "name": "{genre}-game-dev",
  "tree": {
    "$className": "DataModel",
    "Workspace": {
      "Baseplate": {
        "$className": "Part",
        "$properties": {
          "Anchored": true,
          "Size": [512, 4, 512],
          "CFrame": [0, -2, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1],
          "Color": [0.36, 0.38, 0.42],
          "Material": "Concrete"
        }
      },
      "SpawnLocation": {
        "$className": "SpawnLocation",
        "$properties": {
          "Anchored": true,
          "Size": [8, 1, 8],
          "CFrame": [0, 0.5, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]
        }
      }
    },
    "ReplicatedStorage": {
      "Shared": { "$path": "src/shared" }
    },
    "ServerScriptService": {
      "Server": { "$path": "src/server" }
    },
    "StarterPlayer": {
      "StarterPlayerScripts": {
        "Client": { "$path": "src/client" }
      }
    }
  }
}
"""


def starter_dir():
    return os.path.join(paths.templates_dir(), "starter")


def _starter_files():
    """(relative path, text) for every file of the starter kit."""
    root = starter_dir()
    out = []
    for base, _dirs, names in paths.walk(root):
        for name in sorted(names):
            full = os.path.join(base, name)
            with open(full, encoding="utf-8") as fh:
                out.append((os.path.relpath(full, root).replace(os.sep, "/"), fh.read()))
    if not out:
        raise ForgeError("RBF-ARG-002", "starter kit is missing: %r" % root,
                         hint="reinstall RobloxForge; templates/starter ships with it")
    return sorted(out)


# Thin QA by default: one manifest with a server smoke run (the starter loop test) and one client pilot.
# Pure rules stay in tests/*.spec.luau under Lune. More live suites are added only when a spec cannot reach
# the thing; no receipt template ships (0.24.0): the run ledger and the commit are the record.
_SUITES = """{
  "suites": [
    { "name": "smoke", "file": "Starter.server.luau", "attr": "RbforgeTest",
      "ready": "workspace.ServerReady=true", "timeout": 60 },
    { "name": "pilot", "file": "Pilot.client.luau", "attr": "PilotTest", "datamodel": "Client", "timeout": 60 }
  ]
}
"""


def _kit_file(kit, rel):
    with open(os.path.join(paths.templates_dir(), "kits", kit, *rel.split("/")), encoding="utf-8") as fh:
        return fh.read()


# What shows that a folder already holds a game: the starter would add a second entry script and a second
# Rojo map to it, under names that need not collide with anything.
_GAME_FILES = (".project.json", ".luau", ".lua", ".rbxl", ".rbxlx")


def _game_file(path):
    """The first file that shows a game lives in `path`, else None. Folders whose name starts with a dot
    (.git, .claude, .vscode) are tool state: an agent's installed skills hold .luau files too."""
    for base, dirs, names in paths.walk(path):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            if name.lower().endswith(_GAME_FILES):
                return os.path.relpath(os.path.join(base, name), path).replace(os.sep, "/")
    return None


def _in_the_way(path, rels):
    """What already stands where one of `rels` has to go: the file itself, or a file named like its folder."""
    taken = set()
    for rel in rels:
        parts = rel.split("/")
        for n in range(1, len(parts) + 1):
            full = os.path.join(path, *parts[:n])
            if os.path.lexists(full) and (n == len(parts) or not os.path.isdir(full)):
                taken.add("/".join(parts[:n]))
                break
    return sorted(taken)


def _check_target(path, rels):
    """Refuse before the first write, so a refused scaffold leaves the folder as it was."""
    if not os.path.lexists(path):
        return
    if not os.path.isdir(path):
        raise ForgeError("RBF-ARG-002", "not a folder: %r" % path, hint="name a folder, new or without a game in it")
    game = _game_file(path)
    if game:
        raise ForgeError("RBF-ARG-002", "%r already holds a game (%s)" % (path, game),
                         hint=('rbforge audit "%s"' if " " in path else "rbforge audit %s") % path)
    taken = _in_the_way(path, rels)
    if taken:
        raise ForgeError("RBF-ARG-002", "%r already has files the starter writes: %s" % (path, ", ".join(taken)),
                         hint="move them out of the way, or choose another folder")


def _extend_gitignore(full):
    """Append the starter's patterns a user's .gitignore lacks; returns them. A line that un-ignores a
    pattern (`!*.rbxl`) is the user's decision and stays the last word."""
    with open(full, "rb") as fh:
        old = fh.read()
    have = {line.strip() for line in old.decode("utf-8-sig", "replace").splitlines()}
    missing = [line for line in _GITIGNORE.splitlines()
               if line and not line.startswith("#") and line not in have and "!" + line not in have]
    if missing:
        eol = b"\r\n" if b"\r\n" in old else b"\n"
        lines = ["# Build output and editor state (rbforge)"] + missing
        with open(full, "ab") as fh:
            fh.write((b"" if not old or old.endswith(b"\n") else eol)
                     + b"".join(line.encode("ascii") + eol for line in lines))
    return missing


def scaffold(path, genre="generic", reserve=()):
    """Write the starter kit into `path`: a new folder, or one that holds no game yet (a fresh repository,
    an agent's own files). `reserve` names files the caller writes next, so they are checked for as well."""
    genre = planning.resolve(genre)
    files = {rel: text for rel, text in _starter_files()}
    files.update({
        "VERIFY.md": _CHECKLIST,
        "tests/suites.json": _SUITES,
        "tests/Pilot.client.luau": _kit_file("qa-minimal", "tests/Pilot.client.luau"),
        "rokit.toml": _rokit(),
        ".luaurc": _LUAURC,
        "selene.toml": _SELENE,
        "stylua.toml": _STYLUA,
        ".gitignore": _GITIGNORE,
        # Rojo map: without it every `require` is unknown to the typechecker, and the project cannot
        # be built from disk at all.
        "default.project.json": _PROJECT,
        "dev.project.json": _DEV_PROJECT,
    })
    result = {"path": os.path.abspath(path), "genre": genre}
    gitignore = os.path.join(path, ".gitignore")
    if os.path.isfile(gitignore):
        del files[".gitignore"]
    _check_target(path, list(files) + list(reserve))
    if ".gitignore" not in files:
        result["gitignore"] = {"kept": True, "added": _extend_gitignore(gitignore)}
    for rel, content in files.items():
        full = os.path.join(path, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content.replace("{genre}", genre))
    result.update(files=sorted(files),
                  next="rbforge check <path>, then put it in a place and run the live server test (VERIFY.md)")
    return result


def new_project(path, genre=None, premise=""):
    """One entry point for "make me a game": scaffold + slice plan + next steps.

    A user with no Roblox experience cannot sequence scaffold -> plan -> gate ->
    playtest. This does the first three and returns an ordered list of what the
    agent should do next, so the first session starts with intent instead of
    setup. Without `genre` the premise names it, as in `rbforge plan`.
    """
    from . import optimize

    genre, source = (planning.resolve(genre), "named") if genre else planning.read_genre(premise)
    result = scaffold(path, genre, reserve=("PLAN.md",))
    plan = planning.vertical_slice(genre, premise or "a first playable slice", source)
    # A new project starts small: the profile is computed from the real source, so it reports
    # level A only and says so instead of attaching a pipeline nobody needs yet.
    guidance = optimize.profile(path, premise or genre)

    lines = [
        "# Plan: %s" % (premise or "first slice"),
        "",
        "Genre: %s (%s). Built by RobloxForge; read this before touching the place." % (genre, source),
        "",
    ]
    if "note" in plan:
        lines += [plan["note"], ""]
    lines += [
        "## What already works",
        "The scaffold is a running loop, not a stub: a service loader, named remotes, a rate limiter, safe",
        "load/save, a HUD and tests (see VERIFY.md). Replace the sample action in",
        "`src/server/Services/GameService.luau` with this game's and keep the shape: intent in, server",
        "decides, state published, client shows it.",
        "",
        "## Scope",
        "%s - all of it. The loop below is what gets built and proven first, not where the work stops: add a"
        % (premise or "whatever the game is meant to be; write it here"),
        "row under \"After the loop\" for every other thing the request names.",
        "",
        "## Core loop",
        plan.get("core_loop", ""),
        "",
        "## Who owns the truth",
    ]
    for what, who in (plan.get("authority") or {}).items():
        lines.append("- **%s**: %s" % (what, who))
    lines += ["", "## Build order"]
    for i, item in enumerate(plan.get("build_order") or [], 1):
        lines.append("%d. %s" % (i, item))
    lines += ["", "## Prove it, then expand"]
    for item in plan.get("verification") or []:
        lines.append("- [ ] %s" % item)
    lines += [
        "",
        "## After the loop",
        "- [ ] (one row per system, map, screen or feature the scope names; prove each one in Studio)",
        "",
        "Often next: %s." % plan["after_the_loop"],
        "",
    ]
    if plan["guides"]:
        lines += ["Guides for what the premise names (`specialists/` in the roblox-game-development skill):", ""]
        lines += ["- %s: %s" % (", ".join(g["for"]), g["guide"]) for g in plan["guides"]] + [""]
    lines += [
        plan["anti_pattern"],
        "",
        "## Optimization (recheck when a new system lands)",
        optimize.render(guidance),
        "",
        "## Commands",
        "```",
        "rbforge check .        # offline gate; run before every playtest",
        "rbforge audit .        # ranked health report; run before changing code you did not write",
        'rbforge optimize --premise "<what this game is>"   # levels for THIS project',
        "```",
        "Rungs 1-3 must be clean (or their skips named) before any Studio playtest.",
        "",
    ]

    plan_path = os.path.join(path, "PLAN.md")
    with open(plan_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))

    result.update({
        "optimization": guidance,
        "genre_source": source,
        "recipe": plan["recipe"],
        "guides": plan["guides"],
        "files": result["files"] + ["PLAN.md"],
        "plan": plan_path,
        "next_steps": [
            "Open Roblox Studio -> New -> Baseplate (leave it open).",
            "In Studio: Assistant -> '...' -> Manage MCP Servers -> Enable Studio as MCP server.",
            "In Studio: Assistant Settings -> MCP Servers -> Quick connect -> your agent, then restart the agent.",
            "rbforge doctor            # confirm the handshake before building",
            *([] if types.readiness(path)["ready"] else
              ["rbforge types fetch       # once per machine; the typecheck needs it"]),
            "rbforge check <path>      # gate before any Studio work",
            "rbforge push ALL --project <path>/default.project.json   # put the starter kit in the place",
            "Play, then: rbforge servertest --suite <path>/tests/suites.json   (smoke + pilot)",
            "Build PLAN.md's loop by changing the working starter loop, playtest it, then build the rest of the scope.",
        ],
        "free": "No purchase is needed for any step. See references/free-stack.md.",
    })
    if "note" in plan:
        result["note"] = plan["note"]
    del result["next"]  # next_steps says it in order
    return result

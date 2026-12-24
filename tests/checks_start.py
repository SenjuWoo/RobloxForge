# Checks for what an agent gets when it starts: `rbforge new` / `scaffold`, `rbforge plan`, the genre recipes
# and the starter kit's own scripts. Runs inside tests/run_tests.py's namespace: `check`, `tempdir`, `os`,
# `sys`, `json`, `re`, `err_mod` and the helpers of the other checks files are already in scope.
import subprocess as _start_sp

_START_LUNE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lune")


def _start_write(root, files):
    for rel, text in files.items():
        full = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(text.encode("utf-8"))


def _start_tree(root):
    """{relative path: bytes} of everything under root."""
    out = {}
    for base, _dirs, names in os.walk(root):
        for name in names:
            full = os.path.join(base, name)
            with open(full, "rb") as fh:
                out[os.path.relpath(full, root).replace(os.sep, "/")] = fh.read()
    return out


def _start_run(harness):
    """(skip reason, parsed output) of a tests/lune harness on a fresh scaffold."""
    need = _gate_need("lune")
    if need:
        return need, None
    from rbforge import scaffold
    with tempdir() as d:
        root = os.path.join(d, "g")
        scaffold.scaffold(root, "obby")
        done = _start_sp.run(["lune", "run", os.path.join(_START_LUNE, harness), root.replace(os.sep, "/")],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert done.returncode == 0, done.stdout[-1500:] + done.stderr[-1500:]
    return None, json.loads(done.stdout)


@check("new: works in a folder that holds no game, keeps what is there, and passes its own gate")
def _():
    from rbforge import check as check_mod
    here = {".git/HEAD": "ref: refs/heads/main\n", ".github/workflows/ci.yml": "on: push\n",
            "CLAUDE.md": "rules\n", "AGENTS.md": "rules\n", "README.md": "# My game\n", "LICENSE": "MIT\n",
            # a project-level skill install carries Luau files; they are the agent's, not a game
            ".claude/skills/roblox/probes/console.luau": "--!strict\nreturn 1\n",
            ".gitignore": "node_modules/\r\n*.rbxl\r\n!*.rbxlx"}
    with tempdir() as d:
        root = os.path.join(d, "repo")
        _start_write(root, here)
        code, out, _err = _cli(["new", root, "--premise", "reach the end"])
        res = json.loads(out)
        assert code == 0, res
        after = _start_tree(root)
        assert set(res["files"]) == set(after) - set(here), sorted(set(after) ^ set(res["files"]))
        for rel, text in here.items():
            if rel != ".gitignore":
                assert after[rel] == text.encode("utf-8"), rel
        # The user's ignore file keeps its lines, its line endings and its last word on *.rbxlx.
        text = after[".gitignore"].decode("utf-8")
        assert text.startswith(here[".gitignore"] + "\r\n") and "\n" not in text.replace("\r\n", ""), repr(text)
        lines = text.splitlines()
        assert "sourcemap.json" in lines and lines.count("*.rbxl") == 1 and "*.rbxlx" not in lines, lines
        assert res["gitignore"]["added"] == lines[4:], res["gitignore"]
        report = check_mod.run(root)
        bad = [(c["id"], c["detail"][:300]) for r in report["rungs"] for c in r["checks"]
               if c["status"] in ("fail", "warn")]
        assert not bad, bad


@check("new: refuses a folder with a game or with a file it would write, and leaves it untouched")
def _():
    for files, code_hint, named in (
            ({"game.project.json": "{}"}, "rbforge audit ", "game.project.json"),
            ({"src/game/init.server.luau": "return 1"}, "rbforge audit ", "src/game/init.server.luau"),
            ({"scripts/Old.lua": "return 1", "README.md": "x"}, "rbforge audit ", "scripts/Old.lua"),
            ({"Place.rbxl": "x"}, "rbforge audit ", "Place.rbxl"),
            ({"Place.RBXLX": "x"}, "rbforge audit ", "Place.RBXLX"),
            ({"PLAN.md": "mine"}, "move", "PLAN.md"),
            ({"selene.toml": "mine", ".gitignore": "x\n"}, "move", "selene.toml"),
            ({"tests": "a file where a folder goes"}, "move", "tests")):
        with tempdir() as d:
            root = os.path.join(d, "g")
            _start_write(root, files)
            code, out, err = _cli(["new", root, "--premise", "obby"])
            error = json.loads(out)["error"]
            assert code == 2 and err == "" and error["code"] == "RBF-ARG-002", (files, out)
            assert named in error["message"] and error["hint"].startswith(code_hint), (files, error)
            assert _start_tree(root) == {rel: text.encode("utf-8") for rel, text in files.items()}, files
    with tempdir() as d:
        root = os.path.join(d, "a game")
        assert _cli(["new", root])[0] == 0
        code, out, _err = _cli(["new", root])
        assert code == 2 and json.loads(out)["next"] == 'rbforge audit "%s"' % root, out  # runs as printed
        plain = os.path.join(d, "file")
        _start_write(d, {"file": "x"})
        code, out, _err = _cli(["new", plain])
        assert code == 2 and json.loads(out)["error"]["code"] == "RBF-ARG-002", out


@check("new, plan: both read the genre from the same words and say how they found it")
def _():
    from rbforge import planning
    for request, genre, source in (
            ("anime tower defense with gacha units", "towerdefense", "read from the request"),
            ("murder mystery style game", "round", "read from the request"),
            ("a 1v1 sword fighting game", "generic", "none matched")):
        plan = json.loads(_cli(["plan", request])[1])
        with tempdir() as d:
            root = os.path.join(d, "g")
            new = json.loads(_cli(["new", root, "--premise", request])[1])
            text = open(new["plan"], encoding="utf-8").read()
        for got in (plan, new):
            assert (got["genre"], got["genre_source"]) == (genre, source), (request, got["genre"], got["genre_source"])
            assert os.path.isfile(got["recipe"]) and os.path.basename(got["recipe"]) == genre + ".md", got["recipe"]
            # An unrecognised request is told so, with every recipe by name.
            assert ("note" in got) == (source == "none matched"), (request, got.get("note"))
            assert source != "none matched" or all(g in got["note"] for g in planning.GENRES[1:]), got["note"]
        assert plan["core_loop"] in text and plan["after_the_loop"] in text, request
    with tempdir() as d:  # a genre the caller names wins over the words
        named = json.loads(_cli(["new", os.path.join(d, "g"), "--genre", "td", "--premise", "a horror game"])[1])
        assert (named["genre"], named["genre_source"]) == ("towerdefense", "named"), named["genre"]
    for blank in ("", "   "):
        code, out, _err = _cli(["plan", blank])
        assert code == 2 and json.loads(out)["error"]["code"] == "RBF-ARG-001", (blank, out)


@check("plan: a genre and a quoted premise, or a sentence sent without quotes")
def _():
    for argv, genre, scope in (
            (["obby", "reach the end"], "obby", "reach the end"),
            (["FPS", "two teams"], "shooter", "two teams"),
            (["story", "a haunted school"], "horror", "a haunted school"),
            (["round", "last", "one", "standing"], "round", "last one standing"),
            (["story", "driven", "rpg"], "rpg", "story driven rpg"),
            (["generic", "base decorating"], "generic", "base decorating"),
            (["tycoon"], "tycoon", "tycoon")):
        plan = json.loads(_cli(["plan"] + argv)[1])
        assert (plan["kind"], plan["genre"], plan["scope"]) == ("game", genre, scope), (argv, plan["genre"], plan["scope"])


@check("plan: one change to an existing game gets its guides, not a whole-game design")
def _():
    from rbforge import planning
    for request, guide in (
            ("add a leaderboard", "roblox-data-stores"), ("make a leaderboard for my obby", "roblox-data-stores"),
            ("can you add a shop with gamepasses?", "roblox-monetization"), ("obby checkpoint system",
             "roblox-game-systems/references/progression.md"), ("my data is not saving", "roblox-data-stores"),
            ("fix the lag when enemies spawn", "roblox-npc-ai"), ("a trading system", "roblox-security"),
            ("Add bosses to my rpg", "roblox-npc-ai"), ("implement trading", "roblox-security"),
            ("the shop button is broken", "roblox-ui"), ("make my game run faster", None),
            ("investigate the memory leak", "roblox-performance"), ("there's a bug in the round system", None),
            ("my obby's checkpoints reset", None), ("the enemies don't spawn anymore", "roblox-npc-ai"),
            ("create a shop for my game", "roblox-game-systems/references/inventory-shop.md")):
        plan = json.loads(_cli(["plan", request])[1])
        assert plan["kind"] == "feature" and plan["scope"] == request, (request, plan["kind"])
        assert not {"genre", "core_loop", "build_order"} & set(plan), sorted(plan)
        assert guide is None or guide in [g["guide"] for g in plan["guides"]], (request, plan["guides"])
        assert all(os.path.isfile(g["path"]) and g["for"] for g in plan["guides"]), plan["guides"]
        assert plan["verification"], request
    # Anything that could be a game stays one; the guides still name its systems.
    for request in ("a tycoon where you build a ramen shop with pets and daily rewards", "pet simulator with trading",
                    "a cooking game with a shop system", "murder mystery with 12 players",
                    "i want to make a horror game in a mall", "a solar system exploration game",
                    "debug the matrix, a puzzle game", "add ice to snow: a game about freezing", "make my own obby",
                    "a restaurant where players cook orders together", "broken bones simulator"):
        plan = planning.plan(request)
        assert plan["kind"] == "game" and "--change" in plan["if_wrong"], request
    # Words that fit both are not guessed at: each reading has its command, and the guides come along.
    for request in ("speed up your car and race your friends", "improve your kingdom", "balance the game",
                    "upgrade the tycoon", "make the obstacle course harder", "slow down the tower defense", "the doors stay open after a round ends",
                    "stop the zombies from reaching your base", "the timer is stuck at zero", "cops and robbers",
                    "make players fight waves of slimes and level up", "let players drop items", "a ramen shop with pets",
                    "the game freezes when a lot of zombies spawn", "raise a pet dragon", "a hangout with voice chat"):
        got = planning.plan(request)
        assert got["kind"] == "unclear" and "core_loop" not in got and "decide" not in got, (request, got["kind"])
        assert got["whole_game"].startswith("rbforge plan ") and "--change" in got["one_change"], got
    assert planning.plan("a ramen shop with pets")["guides"], "the guides do not depend on the reading"
    assert "plan rpg" in planning.plan("add bosses to my rpg")["if_wrong"]
    for word in ("clicker", "minigames", "td", "round", "horror"):  # a genre alone is a game, not a loop of commands
        assert planning.plan(word)["kind"] == "game", word
    # Whoever knows better than the words says so.
    code, out, _err = _cli(["plan", "--change", "raise a pet dragon"])
    assert code == 0 and json.loads(out)["kind"] == "feature", out
    assert _cli(["plan", "--change", "obby", "a second stage"])[0] == 0
    assert planning.plan("fix the door", "obby")["kind"] == "game"
    ramen = planning.plan("a tycoon where you build a ramen shop with pets and daily rewards")
    assert ramen["genre"] == "tycoon"
    assert ramen["guides"][0] == dict(ramen["guides"][0], guide="roblox-game-systems/references/inventory-shop.md",
                                      **{"for": ["shop", "pets"]}), ramen["guides"]
    assert planning.plan("add glorbs")["guides"] == [], "no guide is better than a guessed one"
    for guide, _words in planning._GUIDES:  # every guide the table names ships
        parts = guide.split("/") if "/" in guide else [guide, "SKILL.md"]
        assert os.path.isfile(os.path.join(rbforge.paths.skills_source_dir(), *parts)), guide


@check("plan: every genre recipe is complete, and templates/genre holds exactly the genres")
def _():
    from rbforge import paths, planning
    names = sorted(n[:-3] for n in os.listdir(os.path.join(paths.templates_dir(), "genre")))
    assert names == sorted(planning.GENRES), names
    for genre in planning.GENRES:
        got = planning.recipe(genre)
        assert " -> " in got["core_loop"] and "\n" not in got["core_loop"], (genre, got["core_loop"])
        assert "server" in got["authority"].values() and got["after_the_loop"], (genre, got["authority"])
        assert len(got["build_order"]) >= 4 and len(got["verification"]) >= 3, genre
        # the parser dropped nothing: every list line of the file is in the plan
        text = open(planning.recipe_path(genre), encoding="utf-8").read()
        lines = len(re.findall(r"(?m)^(?:-|\d+\.) ", text))
        assert lines == sum(len(got[k]) for k in ("authority", "build_order", "verification")), genre


@check("scaffold: .luaurc declares no require alias, because the engine resolves none")
def _():
    from rbforge import scaffold
    with tempdir() as d:
        scaffold.scaffold(os.path.join(d, "g"))
        config = json.load(open(os.path.join(d, "g", ".luaurc"), encoding="utf-8"))
    assert config["languageMode"] == "strict" and "aliases" not in config, config


@check("starter: its live server test passes on every run and gives the tester's profile back (Lune)")
def _():
    need, got = _start_run("starter_server.luau")
    if need:
        return need
    # Three runs in one Play session, one in the next, on a saved profile with coins and an upgrade.
    assert len(got["results"]) == 4 and all(r.startswith("PASS") for r in got["results"]), got["results"]
    assert got["attributes"] == [{"coins": 7, "power": 3}] * 4, got["attributes"]
    assert got["saved"] == {"Schema": 1, "Coins": 7, "Upgrades": {"Power": 3}}, got["saved"]


@check("starter: every device presses the action once, typing never does, and the HUD fits the screen (Lune)")
def _():
    need, got = _start_run("starter_client.luau")
    if need:
        return need
    for source in ("key", "gamepad", "button", "after_typing"):
        assert got[source] == ["DoAction"], (source, got[source])
    assert got["upgrade"] == ["BuyUpgrade Power"], got["upgrade"]
    assert got["typing"] == {"chat": 0, "game": 0}, got["typing"]
    labels = got["labels"]
    assert "[E]" in labels["KeyboardAndMouse"] and "ButtonX" in labels["Gamepad"], labels
    assert "[" not in labels["Touch"], labels
    for width in got["widths"]:
        assert 240 <= width["panel"] <= min(width["screen"] - 24, 400), width

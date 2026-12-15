# Checks for the router install, content-hash status and the bounded status output. Runs inside
# tests/run_tests.py's namespace: `check`, `tempdir`, `installed_tree`, `os`, `json` are in scope.


def _real_skills_root():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills")


@check("skills router: one skill per root; every specialist rides inside it byte-identical, never as a SKILL.md")
def _():
    from rbforge import skills
    src_root = _real_skills_root()
    with tempdir() as root:
        orig = skills.roots_for
        skills.roots_for = lambda agent: [root]
        try:
            result = skills.install(["hermes"])
        finally:
            skills.roots_for = orig
        assert sorted(os.listdir(root)) == [skills.ROUTER], os.listdir(root)
        router = os.path.join(root, skills.ROUTER)
        nested = [base for base, _d, files in os.walk(router) if base != router and "SKILL.md" in files]
        assert not nested, "a recursive skill loader would list these again: %s" % nested
        for name in skills.SPECIALISTS:
            src = os.path.join(src_root, name)
            dst = os.path.join(router, skills.SPECIALIST_DIR, name)
            for rel in skills._manifest_files(src):
                got = os.path.join(dst, skills.SPECIALIST_FILE if rel == "SKILL.md" else rel)
                assert open(got, "rb").read() == open(os.path.join(src, rel), "rb").read(), (name, rel)
        licence = os.path.join(router, skills.SPECIALIST_DIR, skills.LICENCE)
        assert open(licence, "rb").read() == open(os.path.join(src_root, skills.LICENCE), "rb").read(), \
            "the MIT licence must travel with the adopted specialists"
        assert skills.state_of(router) == "current", skills.state_of(router)
        assert "installed 1" in result["hermes"], result


@check("skills router: the router names every specialist file it carries")
def _():
    from rbforge import skills
    text = open(os.path.join(_real_skills_root(), skills.ROUTER, "SKILL.md"), encoding="utf-8").read()
    assert "specialists/<name>/SPECIALIST.md" in text, "the router never says where the specialists are"
    for name in skills.SPECIALISTS:
        assert "`%s`" % name in text, "the router never routes to %s" % name


@check("skills router: upgrading from the full set removes only untouched copies and reports edited ones")
def _():
    from rbforge import skills
    with installed_tree() as (src, root, home, agent):
        skills.install([agent], full=True)
        edited = os.path.join(root, "roblox-audio", "SKILL.md")
        open(edited, "w").write("# my own audio notes")
        open(os.path.join(root, "roblox-ui", "MINE.md"), "w").write("mine")
        # An untouched copy from an older release is just as provably ours.
        with open(os.path.join(root, "roblox-physics", skills.STAMP), "w") as fh:
            fh.write("0.0.1")
        manifest = json.load(open(os.path.join(root, "roblox-physics", skills.MANIFEST)))
        manifest["version"] = "0.0.1"
        json.dump(manifest, open(os.path.join(root, "roblox-physics", skills.MANIFEST), "w"))
        # Without our stamp the folder is somebody else's: never touched, never mentioned.
        os.remove(os.path.join(root, "roblox-npc-ai", skills.STAMP))
        result = skills.install([agent])[agent]
        left = sorted(n for n in os.listdir(root) if n.startswith("roblox-"))
        assert left == ["roblox-audio", "roblox-game-development", "roblox-npc-ai", "roblox-ui"], left
        assert open(edited).read() == "# my own audio notes", "an edited copy was touched"
        assert os.path.isfile(os.path.join(root, "roblox-ui", "MINE.md"))
        assert os.path.isfile(os.path.join(root, "roblox-npc-ai", "SKILL.md"))
        assert "roblox-npc-ai" not in result, result
        assert "removed 21 separate specialist copies" in result, result
        assert "kept edited specialist copies: roblox-audio (modified" in result, result
        assert "roblox-ui (modified (extra files kept))" in result, result
        status = skills.status()[agent]
        assert status["mode"] == "router + 2 separate copies", status
        assert {p["skill"] for p in status["problems"]} == {"roblox-audio", "roblox-ui"}, status
        # Nothing of ours to take back the second time: the report is stable.
        again = skills.install([agent])[agent]
        assert "already current 1" in again and "removed" not in again, again


@check("skills router: a pre-0.13.11 specialist copy with a folder the manifest never saw is kept")
def _():
    from rbforge import skills

    def user_dir(root):
        os.makedirs(os.path.join(root, "roblox-docs", "my-folder"))
    with installed_tree(old_schema=True, extra=user_dir) as (src, root, home, agent):
        result = skills.install([agent])[agent]
        assert os.path.isfile(os.path.join(root, "roblox-docs", "SKILL.md")), result
        assert "kept edited specialist copies: roblox-docs" in result, result
    with installed_tree(old_schema=True) as (src, root, home, agent):
        result = skills.install([agent])[agent]
        assert not os.path.isdir(os.path.join(root, "roblox-docs")), result
        assert "removed 1 separate specialist" in result, result


@check("skills status: same content under an older stamp is current; a real difference is stale")
def _():
    from rbforge import skills
    with installed_tree() as (src, root, home, agent):
        skills.install([agent], full=True)
        target = os.path.join(root, "roblox-docs")
        for name in (skills.STAMP,):
            open(os.path.join(target, name), "w").write("0.0.1")
        manifest = json.load(open(os.path.join(target, skills.MANIFEST)))
        manifest["version"] = "0.0.1"
        json.dump(manifest, open(os.path.join(target, skills.MANIFEST), "w"))
        assert skills.state_of(target) == "current", skills.state_of(target)
        result = skills.install([agent], full=True)[agent]
        assert "already current 25" in result and "installed" not in result, result
        open(os.path.join(src, "roblox-docs", "SKILL.md"), "w").write("# roblox-docs, next release")
        assert skills.state_of(target) == "stale (0.0.1 -> %s)" % skills_version(), skills.state_of(target)
        # The router carries the specialist, so it went stale with it.
        assert skills.state_of(os.path.join(root, skills.ROUTER)).startswith("stale"), "router missed it"
        result = skills.install([agent], full=True)[agent]
        assert "installed 2" in result and "kept user copies" not in result, result
        assert skills.state_of(target) == "current"


@check("skills status: the default is a bounded summary under 8 KB even when every skill is broken")
def _():
    from rbforge import skills
    import rbforge_cli  # noqa: F401 - the same compact JSON the CLI emits
    with tempdir() as base:
        roots = []
        for i in range(3):
            r = os.path.join(base, "a-rather-long-profile-folder-name-%d" % i, "skills")
            for name in skills.OUR_SKILLS:
                d = os.path.join(r, name)
                os.makedirs(d)
                open(os.path.join(d, skills.STAMP), "w").write("0.0.1")
            roots.append(r)
        orig = skills.roots_for
        skills.roots_for = lambda agent: roots
        try:
            short = skills.status()
            full = skills.status(full=True)
        finally:
            skills.roots_for = orig
    size = len(json.dumps(short, separators=(",", ":")))
    assert size < 8192, "default skills status is %d bytes" % size
    one = short["claude"]
    assert one["problems_total"] == 75 and len(one["problems"]) == skills.PROBLEMS_SHOWN, one
    assert one["fix"] == "rbforge skills update claude" and one["current"] is False, one
    assert "skills" not in one and "by_root" not in one
    assert len(full["claude"]["by_root"]) == 25 and len(full["claude"]["skills"]) == 25


@check("doctor: installed-skill drift is reported by content hash, with its fix, and never fails the forge")
def _():
    from rbforge import doctor, skills
    with installed_tree() as (src, root, home, agent):
        skills.install([agent])
        assert skills.drift()[agent] == {"state": "current", "current": True}, skills.drift()[agent]
        open(os.path.join(src, skills.ROUTER, "SKILL.md"), "w").write("# router, next release")
        brief = skills.drift()[agent]
        assert brief["state"].startswith("stale") and brief["problems"] == 1, brief
        assert brief["fix"] == "rbforge skills update %s" % agent, brief
        text = doctor.render({"version": "x", "studio": {"studio_installed": True, "studio_version": "1",
                                                         "studio_process": {}, "mcp_enabled_setting": {},
                                                         "mcp_launcher_found": True},
                              "mcp_probe": {"responding": None}, "docs": {"present": False},
                              "toolchain": {}, "agents": {}, "capabilities_by_status": {},
                              "skills": {agent: brief}})
        assert "rbforge skills update %s" % agent in text, text


@check("cli: listing commands stay under 8 KB by default (capabilities, doctor, skills status, probe)")
def _():
    for argv in (["capabilities", "--json"], ["doctor", "--no-probe", "--json"], ["skills", "status", "--json"],
                 ["probe", "--json"], ["probe"]):
        code, out, err = _cli(argv)
        assert code == 0 and err == "", (argv, code, err)
        json.loads(out)
        assert len(out.encode("utf-8")) < 8192, "%s printed %d bytes" % (" ".join(argv), len(out.encode()))
    code, out, _ = _cli(["probe", "--full"])
    listing = json.loads(out)["probes"]
    assert listing and all("params" in p for p in listing), "--full keeps every field"
    code, out, _ = _cli(["probe"])
    assert all(set(p) == {"name", "datamodel", "purpose"} for p in json.loads(out)["probes"])


@check("doctor --json with a live probe, long paths and every tool found keeps 1 KB under the 8 KB ceiling")
def _():
    # The no-probe run above cannot see the live variant: a responding Studio MCP adds its tool list,
    # sessions and paths. Build the worst plausible machine here instead of trusting this PC's.
    from rbforge import capabilities, doctor, studio as studio_mod, tooling
    real_snapshot, real_status = studio_mod.snapshot, tooling.status
    deep = "C:\\Users\\a-rather-long-account-name\\AppData\\Local\\Programs\\some-tool-manager\\bin\\"
    tools = sorted(capabilities._LIVE_CONTROL_TOOLS | capabilities._PLAYTEST_TOOLS | capabilities._INPUT_TOOLS
                   | capabilities._VISUAL_TOOLS | capabilities._SUBAGENT_TOOLS)
    tools += ["tool_number_%02d_with_a_long_name" % i for i in range(60 - len(tools))]

    def snapshot(probe=True, timeout=25.0):
        snap = real_snapshot(probe=False)
        snap.update(studio_installed=True, studio_path=deep + "RobloxStudioBeta.exe",
                    studio_version="0.700.0.7000000", mcp_launcher_found=True,
                    mcp_launcher_path=deep + "mcp.bat", active_places=["A place", "Another place"],
                    multiple_studio_sessions=True)
        snap["mcp_probe"] = {"launcher": deep + "mcp.bat", "spawned": True, "responding": True,
                             "tool_count": len(tools), "tools": tools,
                             "server_info": {"name": "RobloxStudio", "version": "1.0.0"},
                             "studios": [{"id": "1", "name": "A place"}, {"id": "2", "name": "Another place"}],
                             "error": None}
        return snap

    def status():
        return {name: {"found": True, "purpose": meta["purpose"], "path": deep + name + ".exe",
                       "version": "10.20.30"} for name, meta in tooling.TOOLS.items()}
    studio_mod.snapshot, tooling.status = snapshot, status
    try:
        report = doctor.collect(probe=True)
        matrix = capabilities.compute(host_vision=None)
    finally:
        studio_mod.snapshot, tooling.status = real_snapshot, real_status
    size = len(json.dumps(report, separators=(",", ":"), default=str).encode("utf-8"))
    assert "tools" not in report["mcp_probe"] and report["mcp_probe"]["tool_count"] == 60, report["mcp_probe"]
    official = report["capabilities"]["official_studio_mcp"]
    assert official["status"] == "verified" and "60 tools" in official["note"], official
    assert report["capabilities"]["studio_live_control"]["status"] == "verified", report["capabilities"]
    assert size < 8192 - 1024, "doctor --json with a live probe is %d bytes" % size
    # `rbforge capabilities` keeps the full live tool list; it must fit as well.
    assert "screen_capture" in matrix["official_studio_mcp"]["tools"], matrix["official_studio_mcp"]
    size = len(json.dumps(matrix, separators=(",", ":"), default=str).encode("utf-8"))
    assert size < 8192 - 1024, "capabilities --json with a live probe is %d bytes" % size


@check("cli: a usage error under --json carries error, fix and the exact next command; stderr stays empty")
def _():
    cases = (
        (["bogus", "--json"], "rbforge --help"),
        (["doctr", "--json"], "rbforge doctor --help"),
        (["doctor", "--nope", "--json"], "rbforge doctor --help"),
        (["skills", "status", "--json", "--nope"], "rbforge skills --help"),
        (["docs", "search", "--json"], 'rbforge docs search "TweenService:Create"'),
        (["skills", "status", "notanagent", "--json"], "rbforge skills --help"),
    )
    for argv, want in cases:
        code, out, err = _cli(argv)
        assert code == 2 and err == "", (argv, code, err)
        payload = json.loads(out)
        assert payload["ok"] is False and payload["error"]["code"].startswith("RBF-ARG"), payload
        assert payload["fix"] and payload["next"] == want, (argv, payload)
        assert "\n" not in out.strip(), "one compact envelope when a program reads stdout"

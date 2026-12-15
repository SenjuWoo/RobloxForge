# Checks for the agent contract files, public text and the release archive. Runs inside
# tests/run_tests.py's namespace: `check`, `os`, `re`, `json`, `sys` are in scope.

_RELEASE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Named by the docs on purpose but kept in the repository: maintainer records, tests and CI.
_REPO_ONLY = ("tests/", ".github/", "STATE.md", "PLAN.md", "QUALITY.md", "docs/archive/")


def _tracked():
    import subprocess
    done = subprocess.run(["git", "-C", _RELEASE_ROOT, "ls-files", "-z"], capture_output=True)
    if done.returncode != 0:
        return None
    return [p for p in done.stdout.decode("utf-8", "replace").split("\0") if p]


def _named_files():
    """Repository files the agent-facing docs name, as repo-relative paths."""
    docs = {"README.md": "", "AI-INTEGRATION.md": "", "AGENTS.md": "",
            "skills/roblox-game-development/SKILL.md": "skills/roblox-game-development/"}
    token = re.compile(r"(?:\]\(|`)([A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:md|py|ps1|bat|cmd|json|toml|txt|svg|png))")
    names = set()
    for doc, base in docs.items():
        text = open(os.path.join(_RELEASE_ROOT, doc), encoding="utf-8").read()
        for ref in token.findall(text):
            for cand in (ref, base + ref):
                if os.path.isfile(os.path.join(_RELEASE_ROOT, *cand.split("/"))):
                    names.add(cand)
                    break
    return names


@check("contract: CLAUDE.md is the one line @AGENTS.md, AGENTS.md is under 6 KB and makes no stale claim")
def _():
    claude = open(os.path.join(_RELEASE_ROOT, "CLAUDE.md"), encoding="utf-8").read()
    assert claude.strip() == "@AGENTS.md", claude
    raw = open(os.path.join(_RELEASE_ROOT, "AGENTS.md"), "rb").read().replace(b"\r\n", b"\n")
    assert len(raw) < 6144, "AGENTS.md is %d bytes" % len(raw)
    text = raw.decode("utf-8")
    for stale in ("test_agent_contract", "forge_mcp", "full dump behind", "Agent contract (all forges)"):
        assert stale not in text, stale
    for path in re.findall(r"`(tests/checks_[a-z]+\.py)`", text):
        assert os.path.isfile(os.path.join(_RELEASE_ROOT, path)), "AGENTS.md names a missing test file: " + path
    import subprocess
    listed = subprocess.run([sys.executable, os.path.join(_RELEASE_ROOT, "mcp_server", "server.py")],
                            input='{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n',
                            capture_output=True, text=True, timeout=60)
    tools = {t["name"] for t in json.loads(listed.stdout.splitlines()[0])["result"]["tools"]}
    for name in re.findall(r"`(rb_[a-z_]+)`", text):
        assert name in tools, "AGENTS.md names an MCP tool the server does not have: " + name


@check("contract: --help and --version print and exit 0 without starting anything")
def _():
    from rbforge import __version__
    code, out, err = _cli(["--version"])
    assert code == 0 and out.strip() == "rbforge %s" % __version__, (code, out, err)
    code, out, err = _cli(["--help"])
    assert code == 0 and "usage: rbforge" in out, (code, out[:200])
    code, out, err = _cli(["skills", "--help"])
    assert code == 0 and "--full-set" in out and "--full " in out, out


@check("records: STATE, CHANGELOG and QUALITY name the version in src/rbforge/__init__.py")
def _():
    from rbforge import __version__
    quality = open(os.path.join(_RELEASE_ROOT, "QUALITY.md"), encoding="utf-8").read()
    assert re.search(r"(?m)^Version:\s*%s\s*$" % re.escape(__version__), quality), "QUALITY.md version"
    changelog = open(os.path.join(_RELEASE_ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    assert re.search(r"(?m)^## %s - \d{4}-\d{2}-\d{2}$" % re.escape(__version__), changelog), "CHANGELOG"
    state = open(os.path.join(_RELEASE_ROOT, "STATE.md"), encoding="utf-8").read()
    assert "%s (pre-1.0" % __version__ in state, "STATE.md version"
    plan = open(os.path.join(_RELEASE_ROOT, "PLAN.md"), encoding="utf-8").read()
    rows = [l for l in plan.splitlines() if re.match(r"^\| [A-Z]\d+ \|", l)]
    assert rows and not [r for r in rows if re.search(r"\|\s*done\s*\|", r)], "PLAN.md keeps live rows only"
    assert not os.path.exists(os.path.join(_RELEASE_ROOT, "ROADMAP.md")), "open ideas are PLAN rows"


@check("public text: no machine user name, home path or drive layout in any tracked file")
def _():
    tracked = _tracked()
    if tracked is None:
        return "skip: not a git checkout"
    needles = set()
    home = os.path.expanduser("~")
    if len(home) > 4:
        needles.update({home, home.replace("\\", "/"), home.replace("\\", "\\\\")})
    parent = os.path.dirname(_RELEASE_ROOT)
    if len(parent) > 4:
        needles.update({parent, parent.replace("\\", "/"), parent.replace("\\", "\\\\")})
    user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    generic = {"runner", "runneradmin", "user", "root", "admin", "administrator", "vscode", "codespace"}
    word = re.compile(r"(?i)\b%s\b" % re.escape(user)) if len(user) >= 4 and user.lower() not in generic else None
    hits = []
    for rel in tracked:
        try:
            text = open(os.path.join(_RELEASE_ROOT, rel), encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        if any(n in text for n in needles) or (word and word.search(text)):
            hits.append(rel)
    assert not hits, "personal machine details in tracked files: %s" % hits


@check("release: every file the agent docs name ships in the archive (or is listed as repository-only)")
def _():
    sys.path.insert(0, os.path.join(_RELEASE_ROOT, "scripts"))
    import build_release
    named = _named_files()
    assert "mcp_server/server.py" in named and "scripts/build_release.py" in named, sorted(named)
    uncovered = sorted(n for n in named if not n.startswith(_REPO_ONLY) and n not in _REPO_ONLY
                       and not any(n == p or n.startswith(p + "/") for p in build_release.PATHS))
    assert not uncovered, "named by the docs but not in build_release.PATHS: %s" % uncovered
    tracked = _tracked()
    if tracked is None:
        return "skip: not a git checkout"
    import io as _io
    import subprocess
    import tempfile as _tempfile
    import zipfile
    # Build from what would be committed now (tracked and new files, through a throwaway index), so
    # the gate proves the archive before the commit as well as after it.
    with _tempfile.TemporaryDirectory(prefix="rbf-index-") as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"),
                   GIT_AUTHOR_NAME="archive-test", GIT_AUTHOR_EMAIL="archive-test@invalid",
                   GIT_COMMITTER_NAME="archive-test", GIT_COMMITTER_EMAIL="archive-test@invalid")

        def git(*args):
            done = subprocess.run(["git", "-C", _RELEASE_ROOT] + list(args), capture_output=True,
                                  text=True, env=env)
            assert done.returncode == 0, (args, done.stderr)
            return done.stdout.strip()
        # Start from a copy of the real index: its stat cache lets `add -A` hash only what changed
        # (a fresh index re-hashed the whole tree, which took most of a minute on a slow disk).
        import shutil as _shutil
        real_index = subprocess.run(["git", "-C", _RELEASE_ROOT, "rev-parse", "--git-path", "index"],
                                    capture_output=True, text=True).stdout.strip()
        real_index = real_index if os.path.isabs(real_index) else os.path.join(_RELEASE_ROOT, real_index)
        if os.path.isfile(real_index):
            _shutil.copyfile(real_index, env["GIT_INDEX_FILE"])
        else:
            git("read-tree", "HEAD")
        git("add", "-A")
        tree = git("write-tree")
        snapshot = git("commit-tree", tree, "-p", "HEAD", "-m", "archive test snapshot")
    head = subprocess.run(["git", "-C", _RELEASE_ROOT, "ls-tree", "-r", "--name-only", snapshot],
                          capture_output=True, text=True).stdout.split("\n")
    try:
        blob = build_release.archive(snapshot, "RobloxForge-test")
    except SystemExit as exc:  # the builder exits on a git error; here that is a failed check
        raise AssertionError("the release archive did not build: %s" % exc)
    zipped = zipfile.ZipFile(_io.BytesIO(blob))
    inside = {n.split("/", 1)[1] for n in zipped.namelist() if "/" in n}
    for must in ("AGENTS.md", "CLAUDE.md", "mcp_server/server.py", "Install.ps1", "AI-INTEGRATION.md"):
        named.add(must)
    missing = sorted(n for n in named if n in head and not n.startswith(_REPO_ONLY)
                     and n not in _REPO_ONLY and n not in inside)
    assert not missing, "named by the docs, committed, but not in the built archive: %s" % missing

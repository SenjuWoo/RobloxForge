# Checks for the agent contract files, public text and the release archive. Runs inside
# tests/run_tests.py's namespace: `check`, `os`, `re`, `json`, `sys` are in scope.

_RELEASE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_AGENT_DOCS = {"README.md": "", "AI-INTEGRATION.md": "", "AGENTS.md": "",
               "skills/roblox-game-development/SKILL.md": "skills/roblox-game-development/"}
# A doc may name a file the zip does not carry only where it says so in the same sentence or row.
_REPO_ONLY_PHRASE = "not in the release zip"


def _tracked():
    import subprocess
    done = subprocess.run(["git", "-C", _RELEASE_ROOT, "ls-files", "-z"], capture_output=True)
    if done.returncode != 0:
        return None
    return [p for p in done.stdout.decode("utf-8", "replace").split("\0") if p]


def _blocks(text):
    """Paragraphs, with every table row and list item its own block (wrapped lines rejoined)."""
    blocks, cur = [], []
    for line in text.splitlines():
        if not line.strip() or re.match(r"^\s*(\||[-*] |\d+\. |```)", line):
            if cur:
                blocks.append(" ".join(cur))
            cur = [line] if line.strip() else []
        else:
            cur.append(line)
    if cur:
        blocks.append(" ".join(cur))
    return blocks


def _repo_only_declared(text):
    """What a doc itself declares repository-only: the backticked paths in a block that says so."""
    declared = set()
    for block in _blocks(text):
        if _REPO_ONLY_PHRASE in block:
            declared.update(re.findall(r"`([A-Za-z0-9_.][A-Za-z0-9_./*-]*)`", block))
    return declared


def _named_files():
    """{repo-relative file: {docs that name it}} for every repository file the agent docs name."""
    token = re.compile(r"(?:\]\(|`)([A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:md|py|ps1|bat|cmd|json|toml|txt|svg|png))")
    names = {}
    for doc, base in _AGENT_DOCS.items():
        text = open(os.path.join(_RELEASE_ROOT, doc), encoding="utf-8").read()
        for ref in token.findall(text):
            for cand in (ref, base + ref):
                if os.path.isfile(os.path.join(_RELEASE_ROOT, *cand.split("/"))):
                    names.setdefault(cand, set()).add(doc)
                    break
    return names


def _covered(name, entries):
    """Is `name` one of `entries`, or under one that is a directory (`tests/`)?"""
    return any(name == e or (e.endswith("/") and name.startswith(e)) for e in entries)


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


@check("pins: source-manifest.json and typing-luau.md name the rokit.toml versions")
def _():
    # A pin move must carry the shipped knowledge with it; both files were left on the old
    # versions once (the manifest still named Rojo 7.7.0, StyLua 2.6.0, luau-lsp 1.70.1 at 0.26.1).
    text = open(os.path.join(_RELEASE_ROOT, "rokit.toml"), encoding="utf-8").read()
    pins = {m.group(1).split("/")[-1].lower(): m.group(2)
            for m in re.finditer(r'(?m)^[\w-]+\s*=\s*"([^"@]+)@([^"]+)"', text)}
    with open(os.path.join(_RELEASE_ROOT, "knowledge", "source-manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    stale = []
    for tool in manifest["toolchain"]:
        repo = tool["url"].rstrip("/").split("/")[-1].lower()
        if repo in pins and tool.get("version_snapshot") != pins[repo]:
            stale.append("%s %s (rokit.toml %s)" % (tool["name"], tool.get("version_snapshot"), pins[repo]))
    assert not stale, "source-manifest.json is behind rokit.toml: %s" % ", ".join(stale)
    doc = open(os.path.join(_RELEASE_ROOT, "skills", "roblox-game-development", "references",
                            "typing-luau.md"), encoding="utf-8").read()
    named = re.search(r"pinned\s+`luau-lsp`\s+\(([\d.]+)\)", doc)
    assert named and named.group(1) == pins["luau-lsp"], \
        "typing-luau.md names luau-lsp %s, rokit.toml pins %s" % (named and named.group(1), pins["luau-lsp"])
    verified = re.findall(r"verified on ([\d.]+)", doc)
    assert verified and all(v == pins["luau-lsp"] for v in verified), (verified, pins["luau-lsp"])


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


@check("release: the shipped docs say which named files are repository-only, and that claim is true")
def _():
    sys.path.insert(0, os.path.join(_RELEASE_ROOT, "scripts"))
    import build_release
    # The block splitter: a wrapped paragraph and a table row each declare; a neighbouring row does not.
    text = ("Intro.\n\n`A.md` and `b/` are repository-only:\nin git, not in the release zip.\n\n"
            "| `c.py` | the suite (in the repository, not in the release zip) |\n| `d.py` | shipped |\n")
    assert _repo_only_declared(text) == {"A.md", "b/", "c.py"}, _repo_only_declared(text)
    agents = open(os.path.join(_RELEASE_ROOT, "AGENTS.md"), encoding="utf-8").read()
    declared = _repo_only_declared(agents)
    for must in ("STATE.md", "PLAN.md", "QUALITY.md", "tests/"):
        assert must in declared, "AGENTS.md ships in the zip but does not say %s is repository-only" % must
    for doc in _AGENT_DOCS:
        for entry in _repo_only_declared(open(os.path.join(_RELEASE_ROOT, doc), encoding="utf-8").read()):
            if "*" in entry:
                continue
            assert os.path.exists(os.path.join(_RELEASE_ROOT, *entry.rstrip("/").split("/"))), (doc, entry)
            shipped = [p for p in build_release.PATHS
                       if entry.rstrip("/") == p or entry.startswith(p + "/") or p.startswith(entry)]
            assert not shipped, "%s calls %s repository-only, but PATHS ships %s" % (doc, entry, shipped)


@check("release: every file the agent docs name ships in the archive, unless that doc says it does not")
def _():
    sys.path.insert(0, os.path.join(_RELEASE_ROOT, "scripts"))
    import build_release
    named = _named_files()
    assert "mcp_server/server.py" in named and "scripts/build_release.py" in named, sorted(named)
    declared = {doc: _repo_only_declared(open(os.path.join(_RELEASE_ROOT, doc), encoding="utf-8").read())
                for doc in _AGENT_DOCS}

    def excused(name):
        # Every doc that names it must say it is repository-only: one doc's note does not excuse another.
        return all(_covered(name, declared[doc]) for doc in named.get(name, ()))
    uncovered = sorted(n for n in named if not excused(n)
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
        named.setdefault(must, set())
    missing = sorted(n for n in named if n in head and not (named[n] and excused(n)) and n not in inside)
    assert not missing, "named by the docs, committed, but not in the built archive: %s" % missing


@check("launcher: the POSIX `rbforge` script runs the CLI (LF endings, or /bin/sh refuses it)")
def _():
    import shutil
    import subprocess
    from rbforge import __version__
    shim = os.path.join(_RELEASE_ROOT, "rbforge")
    assert b"\r" not in open(shim, "rb").read(), "CRLF in the POSIX launcher"
    git = shutil.which("git")
    sh = shutil.which("sh") or (git and os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "sh.exe"))
    if not sh or not os.path.isfile(sh):
        return "skip: no POSIX shell on this machine"
    ran = subprocess.run([sh, shim.replace(os.sep, "/"), "--version"], capture_output=True, text=True, timeout=60,
                         env=dict(os.environ, UABS_PYTHON=sys.executable.replace(os.sep, "/")))
    assert ran.returncode == 0 and ran.stdout.strip() == "rbforge %s" % __version__, (ran.stdout, ran.stderr)

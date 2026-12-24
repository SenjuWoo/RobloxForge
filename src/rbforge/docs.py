"""Current-knowledge system: a local cache of Roblox's official creator-docs.

Why this exists: model memory about Roblox is stale, and the official Studio
MCP's own `http_get` only reaches allow-listed doc URLs one page at a time.
A local corpus can be *searched and ranked* offline, so an agent reads three
relevant sections instead of guessing or dumping a whole page into context.

Upstream:  https://github.com/Roblox/creator-docs  (branch main)
License:   CC-BY-4.0 for prose, MIT-style LICENSE-CODE for code samples.
           The cache is downloaded to the user's machine at runtime; this
           repository never vendors Roblox documentation.

Freshness is always reported honestly. Offline refresh failure degrades to the
cached copy and says so - it never silently claims to be current.
"""
import glob
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time

from . import paths
from .errors import ForgeError

REPO_URL = "https://github.com/Roblox/creator-docs.git"
BRANCH = "main"
CONTENT_SUBDIR = os.path.join("content", "en-us")
STALE_AFTER_HOURS = 24.0

_MD_EXT = (".md", ".yaml", ".yml")
_SKIP_DIRS = {".git", "includes", "assets", "img", "images"}


# ------------------------------------------------------------------ state

def _state_path():
    return paths.docs_state_file()


def read_state():
    try:
        with open(_state_path(), "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def write_state(**kw):
    """Merge `kw` into the state file. Written to a temp file and swapped in, so a crash or a
    concurrent reader never sees half a JSON document."""
    state = read_state()
    state.update(kw)
    path = _state_path()
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    handle, temp = tempfile.mkstemp(prefix=".docs-state-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2)
        paths.replace(temp, path)
        temp = None
    finally:
        if temp and os.path.exists(temp):
            os.remove(temp)
    return state


def cache_present():
    return os.path.isdir(os.path.join(paths.docs_cache_dir(), CONTENT_SUBDIR))


def freshness():
    """Honest freshness report. Never guesses."""
    state = read_state()
    present = cache_present()
    fetched = state.get("fetched_at")
    age_hours = None
    if fetched:
        age_hours = max(0.0, (time.time() - float(fetched)) / 3600.0)
    return {
        "present": present,
        "path": paths.docs_cache_dir() if present else None,
        "method": state.get("method"),
        "commit": state.get("commit"),
        "fetched_at": fetched,
        "age_hours": round(age_hours, 2) if age_hours is not None else None,
        "stale": (age_hours is None or age_hours > STALE_AFTER_HOURS) if present else None,
        "indexed_documents": state.get("indexed_documents"),
        "last_refresh_error": state.get("last_refresh_error"),
    }


# ------------------------------------------------------------- acquisition

def _git():
    return paths.which("git")


def _run_git(args, cwd=None, timeout=600):
    # stdin is closed so git can never prompt (or read the MCP server's JSON-RPC stream), and
    # localized git messages cannot raise UnicodeDecodeError past the callers' error handling.
    # A hang or a git that cannot start is a ForgeError like any other refresh failure, so the
    # callers' "keep the cache, record the error" path covers it instead of a traceback.
    try:
        return subprocess.run([_git()] + args, cwd=cwd, capture_output=True, stdin=subprocess.DEVNULL,
                              text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ForgeError("RBF-DOCS-003", "git %s timed out after %ss" % (args[0], timeout),
                         hint="the cached copy is still usable; retry when online: rbforge docs update")
    except (OSError, subprocess.SubprocessError) as exc:
        raise ForgeError("RBF-DOCS-003", "git %s could not run: %s" % (args[0], exc),
                         hint="check that git works (git --version), then: rbforge docs update")


def _git_commit(cache):
    try:
        done = _run_git(["rev-parse", "HEAD"], cwd=cache, timeout=60)
        if done.returncode == 0:
            return done.stdout.strip()
    except (OSError, subprocess.SubprocessError, ForgeError):
        pass
    return None


# A plain `git clone --depth 1` of creator-docs costs ~20 GB, because
# content/en-us/assets carries 4k PNGs, 1.3k JPGs and 800 MP4s, and the
# blobs come down with it. Blobless + sparse checkout of just the prose
# and the engine reference costs ~27 MB - the same 1007 .md and 1232 .yaml
# files an agent can actually read. Measured, not assumed.
SPARSE_PATTERNS = [
    "/content/en-us/**/*.md",
    "/content/en-us/**/*.yaml",
    "/LICENSE*",
    "/README.md",
]


def _write_sparse(cache):
    info_dir = os.path.join(cache, ".git", "info")
    os.makedirs(info_dir, exist_ok=True)
    with open(os.path.join(info_dir, "sparse-checkout"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(SPARSE_PATTERNS) + "\n")


def _cache_is_lean(cache):
    """True when the checkout was made with our sparse rules.

    A cache cloned by an older/naive path would be enormous; we re-clone it
    rather than let it sit on the user's disk.
    """
    marker = os.path.join(cache, ".git", "info", "sparse-checkout")
    if not os.path.isfile(marker):
        return False
    return not os.path.isdir(os.path.join(cache, CONTENT_SUBDIR, "assets"))


def _rmtree(path):
    """Remove a tree that may hold git's read-only object files (Windows refuses to delete those)."""
    def retry(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass
    # A few passes: a folder that was renamed a moment ago can still be held open by the indexer or
    # Defender, and one pass then leaves a half-deleted tree behind.
    for _attempt in range(10):
        if not os.path.isdir(path):
            return
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=retry)
        else:  # 3.11: onexc does not exist yet
            shutil.rmtree(path, onerror=retry)
        if os.path.isdir(path):
            time.sleep(0.1)


def _clone_git(cache):
    """Clone into a staging folder and swap it in only once the checkout succeeded.

    The old cache is moved aside, never deleted first: an offline or failed clone leaves the
    working cache exactly as it was.
    """
    parent = os.path.dirname(cache)
    os.makedirs(parent, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".creator-docs-stage-", dir=parent)
    try:
        done = _run_git(["clone", "--filter=blob:none", "--no-checkout", "--depth", "1",
                         "--single-branch", "--branch", BRANCH, REPO_URL, stage])
        if done.returncode != 0:
            raise ForgeError("RBF-DOCS-002", "git clone of creator-docs failed",
                             hint="check network access to github.com; the existing cache was kept",
                             stderr=done.stderr.strip()[-800:])
        _run_git(["sparse-checkout", "init", "--no-cone"], cwd=stage, timeout=120)
        _write_sparse(stage)
        done = _run_git(["checkout", BRANCH], cwd=stage)
        if done.returncode != 0:
            raise ForgeError("RBF-DOCS-002", "sparse checkout of creator-docs failed",
                             hint="check disk space and that the cache path is writable",
                             stderr=done.stderr.strip()[-800:])
        commit = _git_commit(stage)
        old = None
        # Every rename here retries briefly (paths.replace): Defender or the indexer holds a handle on
        # a folder for a moment right after it moves, and a single try at the restore step used to
        # leave the user with no docs cache at all.
        if os.path.isdir(cache):
            old = "%s.old-%d" % (cache, os.getpid())
            try:
                paths.replace(cache, old)
            except OSError as exc:
                raise ForgeError("RBF-DOCS-004", "cannot replace the creator-docs cache: %s" % exc,
                                 hint="close anything holding files in %s and retry" % cache)
        try:
            paths.replace(stage, cache)
        except OSError as exc:
            # The old cache is already aside: put it back, or the user is left with no docs at all.
            kept = "the existing cache was kept"
            if old:
                try:
                    paths.replace(old, cache)
                except OSError:
                    kept = "the previous cache is at %s; rename it back to %s" % (old, cache)
            raise ForgeError("RBF-DOCS-004", "cannot move the new creator-docs cache into place: %s" % exc,
                             hint="%s; close anything holding files in %s and retry" % (kept, parent))
        stage = None
        # Ours, plus any `.old-<pid>` an interrupted earlier run left behind.
        for leftover in glob.glob(glob.escape(cache) + ".old-*"):
            _rmtree(leftover)
    finally:
        if stage:
            _rmtree(stage)
    return {"method": "git-sparse", "commit": commit}


def _pull_git(cache):
    _write_sparse(cache)  # keep the checkout lean even if upstream adds trees
    done = _run_git(["fetch", "--depth", "1", "origin", BRANCH], cwd=cache)
    if done.returncode != 0:
        raise ForgeError("RBF-DOCS-003", "git fetch of creator-docs failed",
                         hint="the cached copy is still usable; retry when online",
                         stderr=done.stderr.strip()[-800:])
    done = _run_git(["reset", "--hard", "FETCH_HEAD"], cwd=cache)
    if done.returncode != 0:
        raise ForgeError("RBF-DOCS-003", "git reset to fetched creator-docs failed",
                         stderr=done.stderr.strip()[-800:])
    return {"method": "git-sparse", "commit": _git_commit(cache)}


def _require_git():
    """git is a hard requirement for the docs cache, and that is deliberate.

    The obvious alternative - GitHub's zipball - is the full working tree,
    which for creator-docs means ~10 GB of images and videos with no way to
    ask for a subset. Sparse blobless git fetches the same 2.2k text files in
    ~27 MB. Rather than ship a fallback that quietly eats a user's disk, we
    report the missing dependency and say how to fix it.
    """
    if _git():
        return
    raise ForgeError(
        "RBF-DOCS-006", "git is required to fetch the Roblox creator-docs cache",
        hint="install Git for Windows (https://git-scm.com/download/win), reopen "
             "your terminal, then run: rbforge docs update. Everything else in "
             "RobloxForge works without git.")


def ensure(refresh=False, allow_network=True):
    """Make the cache usable. Returns a freshness dict.

    First use with no cache clones. A fresh cache is left alone. `refresh=True`
    attempts an update; if that fails while a cache exists, the cached copy is
    kept and the failure is recorded rather than raised - being offline must
    never destroy working knowledge.
    """
    cache = paths.docs_cache_dir()

    if cache_present() and not _cache_is_lean(cache):
        # A checkout made without our sparse rules; replace it rather than
        # leave gigabytes of assets on disk.
        if allow_network and _git():
            try:
                write_state(fetched_at=time.time(), last_refresh_error=None, **_clone_git(cache))
                build_index(force=True)
                return freshness()
            except ForgeError as exc:
                # The clone failed, and _clone_git kept the old cache: use it and say so.
                write_state(last_refresh_error={"code": exc.code, "message": exc.message,
                                                "at": time.time()})

    if not cache_present():
        if not allow_network:
            raise ForgeError("RBF-DOCS-001",
                             "no creator-docs cache and network use is disabled",
                             hint="run: rbforge docs update")
        _require_git()
        info = _clone_git(cache)
        write_state(fetched_at=time.time(), last_refresh_error=None, **info)
        build_index(force=True)
        return freshness()

    if refresh and allow_network:
        try:
            _require_git()
            info = (_pull_git(cache) if os.path.isdir(os.path.join(cache, ".git"))
                    else _clone_git(cache))
            write_state(fetched_at=time.time(), last_refresh_error=None, **info)
            build_index(force=True)
        except ForgeError as exc:
            # Offline or upstream trouble: keep the cache, tell the truth.
            write_state(last_refresh_error={"code": exc.code, "message": exc.message,
                                            "at": time.time()})
    build_index(force=False)
    return freshness()


# ------------------------------------------------------------------- index

def _index_path():
    return os.path.join(paths.home(), "docs-index.json")


_FRONT_TITLE = re.compile(r"^title:\s*(.+?)\s*$", re.M)
_H_LINE = re.compile(r"^(#{1,3})\s+(.+?)\s*$", re.M)
_YAML_NAME = re.compile(r"^name:\s*(\S+)\s*$", re.M)
_SECTION = re.compile(r"^(properties|methods|events|callbacks|functions|items|constructors|constants|inherits):\s*$")
_SECTION_ITEM = re.compile(r"^(\s+)-\s+(name:\s*)?(\S+)\s*$")

# Raise it when what build_index stores changes: an index written by an older forge is then rebuilt
# even though the docs commit is the same.
INDEX_FORMAT = 2


def _content_root():
    return os.path.join(paths.docs_cache_dir(), CONTENT_SUBDIR)


def _iter_doc_files():
    root = _content_root()
    for dirpath, dirnames, filenames in paths.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for name in filenames:
            if name.lower().endswith(_MD_EXT):
                yield os.path.join(dirpath, name)


def _parse_yaml_reference(text):
    """(API name, its own members, the classes it inherits from) of an engine reference YAML.

    These files are machine-generated with a stable shape, so a line scan is both sufficient and
    dependency-free. Only the outermost items of a section count: deeper `- name:` lines are the
    parameters of a method, not members.
    """
    name_match = _YAML_NAME.search(text)
    api_name = name_match.group(1) if name_match else None
    members, inherits, section, indent = set(), [], None, None
    for line in text.splitlines():
        if line and not line[0].isspace():
            top = _SECTION.match(line)
            section, indent = (top.group(1) if top else None), None
            continue
        item = _SECTION_ITEM.match(line) if section else None
        if not item:
            continue
        indent = indent or item.group(1)
        if item.group(1) != indent:
            continue
        if section == "inherits":
            inherits.append(item.group(3))
        elif item.group(2):
            # Reference YAML qualifies members as `Owner:Method` or `Owner.Property`; queries use the
            # bare name, so store that.
            members.add(_SPLIT.split(item.group(3))[-1])
    return api_name, sorted(members), inherits


def build_index(force=False):
    """Build the search index, or reuse the one on disk when it was built by this version of the forge
    from the docs that are cached now."""
    if not cache_present():
        raise ForgeError("RBF-DOCS-001", "creator-docs cache is not present",
                         hint="run: rbforge docs update")
    state = read_state()
    index_file = _index_path()
    if not force and os.path.isfile(index_file):
        try:
            with open(index_file, "r", encoding="utf-8") as handle:
                cached = json.load(handle)
            if isinstance(cached, dict) and cached.get("format") == INDEX_FORMAT and \
                    cached.get("commit") == state.get("commit") and cached.get("documents"):
                return cached
        except (OSError, ValueError):
            pass

    root = paths.docs_cache_dir()
    documents = []
    for full in _iter_doc_files():
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError:
            continue
        rel = os.path.relpath(full, root).replace("\\", "/")
        is_reference = "/reference/engine/" in "/" + rel
        entry = {"path": rel, "size": len(text)}
        if is_reference and rel.lower().endswith((".yaml", ".yml")):
            api_name, members, inherits = _parse_yaml_reference(text)
            entry["kind"] = "engine-reference"
            entry["title"] = api_name or os.path.splitext(os.path.basename(rel))[0]
            entry["api"] = api_name
            entry["members"] = members
            entry["inherits"] = inherits
            entry["headings"] = []
        else:
            title = _FRONT_TITLE.search(text[:2000])
            headings = [h[1] for h in _H_LINE.findall(text)][:40]
            entry["kind"] = "guide"
            entry["title"] = (title.group(1).strip('"\'') if title
                              else (headings[0] if headings else
                                    os.path.splitext(os.path.basename(rel))[0]))
            entry["api"] = None
            entry["members"] = []
            entry["headings"] = headings
        documents.append(entry)

    index = {"format": INDEX_FORMAT, "commit": state.get("commit"), "built_at": time.time(),
             "documents": documents}
    with open(index_file, "w", encoding="utf-8") as handle:
        json.dump(index, handle)
    write_state(indexed_documents=len(documents))
    return index


# ------------------------------------------------------------------ search

# split API paths *and* prose: "TweenService:Create", "RunService.Heartbeat",
# and "checkpoint respawn" all decompose the same way.
_SPLIT = re.compile(r"[.:\s]+")


_WORDS = re.compile(r"\w+")
# Prose filler that matches nearly every page; dropping it lets the words that carry the question rank.
_STOPWORDS = frozenset(
    "how the for and what can does with use using why when get you your from that this are not into "
    "way should which who will there make about".split())

MAX_QUERY_CHARS = 500   # an API name or a question; anything longer is not a search
MAX_LIMIT = 50
MAX_READ_CHARS = 50000
_SEARCH_HINT = 'rbforge docs search "TweenService:Create"  (or a question: "how do I tween a part")'


def _query_parts(query):
    """Classify a query: ("qualified", owner, member, terms), ("single", name, name, terms) or
    ("prose", None, None, terms).

    Only one whitespace-free token with `.` or `:` between names is an API path: `TweenService:Create`.
    A bare single token is treated as *both* an owner and a member candidate, because `ProcessReceipt`
    and `StreamingEnabled` are members whose owning class the caller usually does not know - that is
    why they are asking. Anything with spaces is prose: every word is a term, none is an owner.
    """
    query = query.strip()
    words = [w.lower() for w in _WORDS.findall(query)]
    if not re.search(r"\s", query):
        parts = [p for p in _SPLIT.split(query) if p and _WORDS.search(p)]
        if len(parts) >= 2 and parts[0].lower() == "enum":
            # `Enum.Material` is the page of the enum itself, not a member of a class called Enum.
            return "single", parts[1].lower(), parts[1].lower(), [parts[1].lower()]
        if len(parts) >= 2:
            return "qualified", parts[0].lower(), parts[-1].lower(), [p.lower() for p in parts if len(p) > 2]
        if len(parts) == 1:
            return "single", parts[0].lower(), parts[0].lower(), [parts[0].lower()]
    terms = [w for w in words if len(w) > 2 and w not in _STOPWORDS]
    seen = []
    for term in terms or words:
        if term not in seen:
            seen.append(term)
    return "prose", None, None, seen


MIN_SCORE = 10


def _scan_bodies(terms, limit):
    """Full-text pass over the cached corpus for prose queries.

    The sparse cache is ~27 MB of text, so scanning it costs well under a
    second and is always current - cheaper to maintain than an inverted index
    that has to be invalidated. Only runs when identity ranking came up short.
    """
    if not terms:
        return {}
    root = paths.docs_cache_dir()
    hits = {}
    for full in _iter_doc_files():
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as handle:
                body = handle.read().lower()
        except OSError:
            continue
        score = 0
        for term in terms:
            found = body.count(term)
            if not found:
                score = 0
                break  # require every term to appear
            score += min(found, 10)
        if score:
            rel = os.path.relpath(full, root).replace("\\", "/")
            hits[rel] = score
    return dict(sorted(hits.items(), key=lambda kv: (-kv[1], kv[0]))[:limit * 3])


def _body_counts(terms, patterns):
    """{path: {term: occurrences}} over every cached body, for prose ranking (one pass, ~27 MB)."""
    root = paths.docs_cache_dir()
    counts = {}
    for full in _iter_doc_files():
        try:
            with open(full, "r", encoding="utf-8", errors="replace") as handle:
                body = handle.read().lower()
        except OSError:
            continue
        # Word starts only: "tween" finds TweenService and tweening, never "between".
        found = {term: len(pattern.findall(body)) for term, pattern in patterns.items()}
        found = {t: n for t, n in found.items() if n}
        if found:
            counts[os.path.relpath(full, root).replace("\\", "/")] = found
    return counts


def _words_of(text):
    """`TweenService.yaml` -> ['tween', 'service', 'yaml']: camelCase and punctuation both split."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text or "")
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
    return [w.lower() for w in re.split(r"[^A-Za-z0-9]+", spaced) if w]


def _rank_prose(index, terms, kind):
    """Score every term against title, path, headings and body, weighted by how rare the term is.

    A question like "how do I tween a part" is about the rare word (tween), not the one on every page
    (part); inverse document frequency makes that so without a hand-made synonym list. Pages that
    cover more of the (weighted) terms outrank pages that hit one term hard.
    """
    import math
    patterns = {t: re.compile(r"\b" + re.escape(t)) for t in terms}
    bodies = _body_counts(terms, patterns)
    total = max(1, len(index["documents"]))
    df = {t: sum(1 for c in bodies.values() if t in c) for t in terms}
    weight = {t: math.log((total + 1.0) / (df[t] + 1.0)) + 0.1 for t in terms}
    all_weight = sum(weight.values())
    scored = []
    for doc in index["documents"]:
        if kind and doc["kind"] != kind:
            continue
        title_words = _words_of(doc.get("title"))
        api_l = (doc.get("api") or "").lower()
        path_words = _words_of(doc["path"])
        heading_words = [_words_of(h) for h in doc.get("headings") or []]
        body = bodies.get(doc["path"], {})
        raw, covered, why = 0.0, 0.0, set()
        for term in terms:
            s = 0
            if term == "".join(title_words) or (api_l and term == api_l):
                s += 40
                why.add("exact title")
            elif any(w.startswith(term) for w in title_words):
                s += 15
                why.add("title match")
            if any(any(w.startswith(term) for w in words) for words in heading_words):
                s += 8
                why.add("heading match")
            if any(w.startswith(term) for w in path_words):
                s += 5
                why.add("path match")
            if body.get(term):
                s += min(body[term], 10)
                why.add("body text match")
            if s:
                covered += weight[term]
                raw += s * weight[term]
        if not covered:
            continue
        coverage = covered / all_weight
        score = int(round(raw * coverage * coverage))
        if score > 0:
            scored.append((score, doc, sorted(why)))
    return scored


def search(query, limit=8, kind=None):
    """Rank documents for a query. Exact API identity always outranks prose."""
    if not isinstance(query, str) or not query.strip():
        raise ForgeError("RBF-ARG-001", "search query is empty", hint=_SEARCH_HINT)
    query = query.strip()
    if len(query) > MAX_QUERY_CHARS:
        raise ForgeError("RBF-ARG-001", "search query is %d characters; the limit is %d"
                         % (len(query), MAX_QUERY_CHARS), hint=_SEARCH_HINT)
    if not _WORDS.search(query):
        raise ForgeError("RBF-ARG-001", "search query has no letters or digits", hint=_SEARCH_HINT)
    try:
        limit = max(1, min(int(limit), MAX_LIMIT))
    except (TypeError, ValueError):
        raise ForgeError("RBF-ARG-001", "limit must be a whole number", hint=_SEARCH_HINT)
    mode, owner_l, member_l, terms = _query_parts(query)
    index = build_index()
    if mode == "prose":
        scored = _rank_prose(index, terms, kind)
    else:
        scored = _rank_identity(index, mode, owner_l, member_l, terms, kind, limit)
    scored.sort(key=lambda item: (-item[0], item[1]["path"]))
    results = []
    for score, doc, why in scored[:limit]:
        results.append({
            "path": doc["path"], "title": doc["title"], "kind": doc["kind"],
            "score": score, "why": sorted(set(why)),
            "url": _doc_url(doc["path"]),
        })
    fresh = freshness()
    return {"query": query, "results": results, "total_matches": len(scored),
            "freshness": {"stale": fresh["stale"], "age_hours": fresh["age_hours"],
                          "commit": fresh["commit"], "method": fresh["method"],
                          "last_refresh_error": fresh["last_refresh_error"]},
            "source": "Roblox/creator-docs (official)"}


def _declaring_class(index, owner_l, member_l):
    """(the class page `owner` inherits the member from, the owner's own spelling): Part.Touched ->
    (BasePart, "Part"). (None, None) when the owner declares it itself or nothing in its chain does.

    Only pages under classes/ are walked: Instance is also the name of a datatype page.
    """
    classes = {(d.get("api") or "").lower(): d for d in index["documents"]
               if "/reference/engine/classes/" in d["path"]}
    queue, seen = [owner_l], set()
    while queue:
        name = queue.pop(0)
        if name in seen or name not in classes:
            continue
        seen.add(name)
        if any(m.lower() == member_l for m in classes[name].get("members") or []):
            return (classes[name], classes[owner_l]["api"]) if name != owner_l else (None, None)
        queue += [parent.lower() for parent in classes[name].get("inherits") or []]
    return None, None


def _rank_identity(index, mode, owner_l, member_l, terms, kind, limit):
    """API-shaped queries: exact identity first. For `Owner:member` the member bonus needs the owner,
    so `TweenService:Create` does not rank every library that happens to have a `create`. A member the
    owner inherits is documented on the class that declares it, so that page leads and the owner follows."""
    scored = []
    declaring, heir = _declaring_class(index, owner_l, member_l) if mode == "qualified" else (None, None)
    for doc in index["documents"]:
        if kind and doc["kind"] != kind:
            continue
        if doc is declaring:
            scored.append((160, doc, ["declares member %s (inherited by %s)" % (
                _member_display(doc, member_l), heir)]))
            continue
        score, why = 0, []
        api = (doc.get("api") or "")
        api_l = api.lower()
        title_l = (doc.get("title") or "").lower()
        base = os.path.basename(doc["path"]).lower()
        members_l = [m.lower() for m in doc.get("members") or []]

        owner_hit = False
        if api_l and api_l == owner_l:
            score += 100
            owner_hit = True
            why.append("exact API name")
        elif base.split(".")[0] == owner_l:
            score += 70
            owner_hit = True
            why.append("exact file name")
        elif api_l and owner_l in api_l:
            score += 30
            why.append("API name contains query")

        member_ok = member_l and (mode == "single" or owner_hit)
        if member_ok and member_l in members_l:
            score += 60
            why.append("declares member %s" % _member_display(doc, member_l))
        elif declaring and owner_hit:
            why.append("inherits %s from %s" % (_member_display(declaring, member_l), declaring["api"]))
        elif member_ok and any(member_l in m for m in members_l):
            score += 20
            why.append("member name match")

        if title_l == owner_l:
            score += 40
            why.append("exact title")
        elif owner_l in title_l:
            score += 12
            why.append("title match")

        for heading in doc.get("headings") or []:
            if owner_l in heading.lower():
                score += 6
                why.append("heading match")
                break

        for term in terms:
            if term in doc["path"].lower():
                score += 4
        if doc["kind"] == "engine-reference" and member_l:
            score += 3  # API-shaped query: prefer the API reference

        if score >= MIN_SCORE:
            scored.append((score, doc, why))

    if len(scored) < limit:
        by_path = {d["path"]: d for d in index["documents"]}
        prose_terms = terms or [owner_l]
        for rel, body_score in _scan_bodies(prose_terms, limit).items():
            doc = by_path.get(rel)
            if not doc or any(s[1]["path"] == rel for s in scored):
                continue
            if kind and doc["kind"] != kind:
                continue
            scored.append((min(body_score, 40), doc, ["body text match"]))
    return scored


def _member_display(doc, member_l):
    """The member as the reference spells it (`Create`), for the `why` text."""
    for name in doc.get("members") or []:
        if name.lower() == member_l:
            return name
    return member_l


_DOCS_URL = "https://create.roblox.com/docs"
# Engine reference YAML lives one folder per kind; each page is served at reference/engine/<kind>/<Name>.
_REFERENCE_KINDS = ("classes", "enums", "datatypes", "libraries", "globals")


def _doc_url(rel):
    """Best-effort creator-hub URL for a cached file. Reference pages differ."""
    if not rel.startswith("content/en-us/"):
        return None
    tail = rel[len("content/en-us/"):]
    for kind in _REFERENCE_KINDS:
        prefix = "reference/engine/%s/" % kind
        if tail.startswith(prefix) and tail.lower().endswith((".yaml", ".yml")):
            return "%s/%s%s" % (_DOCS_URL, prefix, os.path.splitext(os.path.basename(tail))[0])
    if tail.lower().endswith(".md"):
        page = tail[:-3]
        # The site serves a folder's index.md at the folder URL; `/index` itself is a 404.
        if page == "index":
            return _DOCS_URL
        if page.endswith("/index"):
            page = page[:-len("/index")]
        return "%s/%s" % (_DOCS_URL, page)
    return None


_PAGE_URL = re.compile(
    r"^https?://create\.roblox\.com/(?:[a-z]{2}-[a-z]{2}/)?docs(?:/[a-z]{2}-[a-z]{2}(?=/|$))?/?", re.I)


def _find_page(root, name):
    """The cached file behind a cache path, a site path (`input/actions`) or a page URL, or None."""
    if _PAGE_URL.match(name):
        name = re.split(r"[?#]", _PAGE_URL.sub("", name))[0].strip("/")
    inside = os.path.normpath(root) + os.sep
    if not (os.path.normpath(os.path.join(root, name)) + os.sep).startswith(inside):
        raise ForgeError("RBF-ARG-003", "path escapes the docs cache: %r" % name)
    # The site and the skills name a page without content/en-us and without an extension.
    for base in (root, os.path.join(root, CONTENT_SUBDIR)):
        for tail in (name, name + ".yaml", name + ".md", os.path.join(name, "index.md")):
            full = os.path.normpath(os.path.join(base, tail))
            if full.startswith(inside) and os.path.isfile(full):
                return full
    if re.fullmatch(r"\w+", name):  # a bare API name: BasePart, Color3, task
        for kind in ("classes", "datatypes", "enums", "libraries", "globals"):
            folder = os.path.join(root, CONTENT_SUBDIR, "reference", "engine", kind)
            for page in (os.listdir(folder) if os.path.isdir(folder) else ()):
                if page.lower() == name.lower() + ".yaml":  # basepart too; the answer has the real spelling
                    return os.path.join(folder, page)
    return None


def _declaration(text, phrase):
    """Where a reference page declares the member `phrase` names (`Touched`, `BasePart.Touched`), or -1."""
    phrase = phrase.strip()
    if not phrase or re.search(r"\s", phrase):
        return -1
    member = _SPLIT.split(phrase)[-1]
    found = re.search(r"(?im)^ {1,4}-\s+name:\s*(?:\w+[.:])?%s\s*$" % re.escape(member), text)
    return found.start() if member and found else -1


def read(rel_path, max_chars=8000, around=None, offset=None):
    """Read one cached document, `max_chars` at a time, from the start, from `offset`, or around a phrase.

    On an engine reference page `around` first looks for the member of that name and starts at its
    declaration: the text of other members mentions it too, often earlier in the file.
    """
    try:
        max_chars = int(max_chars)
        offset = None if offset is None else int(offset)
    except (TypeError, ValueError):
        max_chars = 0
    if max_chars < 1:
        raise ForgeError("RBF-ARG-001", "max_chars must be at least 1 and offset a whole number",
                         hint="rbforge docs read <path> --max-chars %d" % MAX_READ_CHARS)
    if around and offset is not None:
        raise ForgeError("RBF-ARG-001", "around and offset both say where to start",
                         hint="rbforge docs read <path> --offset N, or --around \"phrase\"")
    max_chars = min(max_chars, MAX_READ_CHARS)
    root = paths.docs_cache_dir()
    full = _find_page(root, rel_path)
    if not cache_present():
        raise ForgeError("RBF-DOCS-001", "creator-docs cache is not present",
                         hint="run: rbforge docs update")
    if full is None:
        raise ForgeError("RBF-DOCS-005", "no such cached document: %r" % rel_path,
                         hint="run rbforge docs search first and use a returned path")
    rel_path = os.path.relpath(full, root).replace(os.sep, "/")
    with open(full, "r", encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    start, around_found = offset or 0, None
    if start and not 0 < start < len(text):
        raise ForgeError("RBF-ARG-001", "offset %d is outside this document (%d characters)" % (start, len(text)),
                         hint="use the next_offset of the previous read")
    if around:
        at = _declaration(text, around) if "/reference/engine/" in rel_path else -1
        if at >= 0:
            start = at
        else:
            at = text.lower().find(around.lower())
            start = max(0, at - max_chars // 3)
        around_found = at >= 0
    end = min(len(text), start + max_chars)
    out = {"path": rel_path, "url": _doc_url(rel_path), "size": len(text), "offset": start,
           "truncated": start > 0 or end < len(text), "max_chars": max_chars,
           "content": text[start:end], "source": "Roblox/creator-docs (official)"}
    if end < len(text):
        out["next_offset"] = end
    if around:
        # Not found: the start of the page is returned, and the caller is told so.
        out["around_found"] = around_found
    return out

"""Roblox type definitions for luau-lsp: fetch the maintained file, verify it, cache it.

luau-lsp cannot invent Roblox globals. Without definitions it reports `Unknown global 'Instance'` for
every line, which is why the typecheck rung used to skip on every machine. The definitions are
published in the luau-lsp repository itself (`scripts/globalTypes.d.luau`); this module pins one
release, verifies the exact bytes before caching, and never executes what it downloads.
"""
import hashlib
import os
import shutil
import subprocess
import tempfile
import urllib.request

from . import paths
from .errors import ForgeError

# Pinned to a luau-lsp release. Definitions and analyzer are published together, so the pairing is
# the upstream one rather than something invented here.
REF = "1.71.0"
URL = "https://raw.githubusercontent.com/JohnnyMorganz/luau-lsp/%s/scripts/globalTypes.d.luau" % REF
SHA256 = "e722cb7e0c4f50402f29c1d60d45fa9be107a5166627b0d3fa503c307df4069f"

# Project-local files win over the cache: a place may pin its own API surface.
PROJECT_CANDIDATES = (
    "globalTypes.d.luau",
    os.path.join("types", "globalTypes.d.luau"),
    os.path.join(".rbforge", "globalTypes.d.luau"),
)


def cache_dir():
    return os.path.join(paths.home(), "types")


def cached_path(ref=REF):
    return os.path.join(cache_dir(), "globalTypes-%s.d.luau" % ref)


def installed_version():
    """The luau-lsp version on PATH, or None. Used to say when the pin is older than the tool."""
    if not shutil.which("luau-lsp"):
        return None
    try:
        out = subprocess.run(["luau-lsp", "--version"], capture_output=True, stdin=subprocess.DEVNULL,
                             text=True, encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    text = (out.stdout or out.stderr).strip().splitlines()
    return text[0].strip() if text else None


def discover(root, ref=REF):
    """(path, source) for the definitions to use, or (None, reason)."""
    env = os.environ.get("RBFORGE_LUAU_DEFINITIONS")
    if env:
        # An explicit setting that points nowhere is a mistake to report, not a reason to quietly
        # fall back to some other file (or to none, and skip the typechecker).
        if not os.path.isfile(env):
            raise ForgeError("RBF-TYPES-003", "RBFORGE_LUAU_DEFINITIONS points to %s, which is not a file" % env,
                             hint="set RBFORGE_LUAU_DEFINITIONS to a globalTypes.d.luau, or unset it and run "
                                  "`rbforge types fetch`")
        if os.path.getsize(env) == 0:
            raise ForgeError("RBF-TYPES-003", "RBFORGE_LUAU_DEFINITIONS points to %s, which is empty" % env,
                             hint="set RBFORGE_LUAU_DEFINITIONS to a globalTypes.d.luau, or unset it and run "
                                  "`rbforge types fetch`")
        return env, "env"
    for rel in PROJECT_CANDIDATES:
        candidate = os.path.join(root, rel)
        if os.path.isfile(candidate) and os.path.getsize(candidate) > 1024:
            return candidate, "project"
    cached = cached_path(ref)
    if os.path.isfile(cached):
        if _verified(cached):
            return cached, "cache"
        return None, ("cached definitions do not match the pinned digest; run `rbforge types fetch "
                      "--force` (or set RBFORGE_LUAU_DEFINITIONS for your own file)")
    return None, ("no Roblox type definitions found; run `rbforge types fetch` "
                  "(or set RBFORGE_LUAU_DEFINITIONS)")


def fetch(ref=REF, force=False):
    """Download and verify the pinned definitions. Returns (path, sha256, bytes)."""
    target = cached_path(ref)
    if os.path.isfile(target) and not force:
        digest = _sha(target)
        if digest == SHA256:
            return target, digest, os.path.getsize(target)
    url = URL if ref == REF else URL.replace(REF, ref)
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            blob = response.read()
    except Exception as exc:  # noqa: BLE001 - surfaced as a ForgeError with the URL
        raise ForgeError("RBF-TYPES-001", "could not download %s: %s" % (url, exc),
                         hint="check the network, or set RBFORGE_LUAU_DEFINITIONS to a local file")
    digest = hashlib.sha256(blob).hexdigest()
    if ref == REF and digest != SHA256:
        raise ForgeError("RBF-TYPES-002",
                         "downloaded definitions do not match the pinned digest",
                         hint="expected %s, got %s - refusing to cache them" % (SHA256, digest))
    os.makedirs(cache_dir(), exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=cache_dir(), suffix=".part")
    try:
        with os.fdopen(handle, "wb") as fh:
            fh.write(blob)
        os.replace(temp, target)
    finally:
        if os.path.exists(temp):
            os.remove(temp)
    return target, digest, len(blob)


def readiness(root, luau_lsp=True):
    """For doctor: will the typecheck rung find definitions here? No process is started."""
    try:
        found, source = discover(root)
    except ForgeError as exc:
        return {"ready": False, "note": exc.message, "fix": exc.hint}
    if found:
        return {"ready": True, "source": source}
    if os.path.isfile(cached_path()):  # discover() refused it: the digest does not match the pin
        return {"ready": False, "note": "the cached file does not match the pinned digest",
                "fix": "rbforge types fetch --force"}
    out = {"ready": False, "note": "not fetched; rbforge check skips the typecheck without them"}
    if luau_lsp:  # without the analyzer the definitions change nothing
        out["fix"] = "rbforge types fetch"
    return out


def status(ref=REF):
    path = cached_path(ref)
    error = None
    try:
        found, source = discover(os.getcwd(), ref)
    except ForgeError as exc:
        # status is a report: it says what is wrong instead of failing.
        found, source, error = None, exc.message, exc.to_dict()["error"]
    out = {
        "ref": ref,
        "cached": path if os.path.isfile(path) else None,
        "cached_sha256": _sha(path) if os.path.isfile(path) else None,
        "pinned_sha256": SHA256,
        "using": found,
        "source": source,
        "luau_lsp": installed_version(),
    }
    if error:
        out["error"] = error
    return out


_DIGESTS = {}


def _verified(path, expected=None):
    """True when this file matches its pin. Memoised on (path, size, mtime) so one check does not
    rehash 850 KB several times; a touched file invalidates itself."""
    expected = expected or SHA256
    try:
        stat = os.stat(path)
    except OSError:
        return False
    key = (os.path.normcase(os.path.abspath(path)), stat.st_size, stat.st_mtime_ns)
    digest = _DIGESTS.get(key)
    if digest is None:
        digest = _sha(path)
        _DIGESTS[key] = digest
    return digest == expected


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

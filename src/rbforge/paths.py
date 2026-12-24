"""Path discovery. Nothing here may hardcode a drive letter or username."""
import os
import sys

from .errors import ForgeError

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _env_dir(name):
    v = os.environ.get(name)
    return v if v and os.path.isdir(v) else None


def local_appdata():
    """%LOCALAPPDATA% on Windows, XDG-ish equivalent elsewhere."""
    d = _env_dir("LOCALAPPDATA")
    if d:
        return d
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support")
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def home():
    """RobloxForge's own writable state directory.

    Override with RBFORGE_HOME. Never inside the repo checkout by default so
    `git pull` and uninstall never destroy a user's docs cache.
    """
    env = os.environ.get("RBFORGE_HOME")
    if env:
        # Unexpanded, '~/x' created a literal '~' folder in the current directory.
        return _ensure(expand(env))
    base = local_appdata()
    if base:
        state = os.path.join(base, "RobloxForge")
        if not os.path.isdir(state):
            # First run: a shell inside a packaged desktop app would create a private copy that no
            # other terminal sees (msix.py). Once the real folder exists this costs one isdir().
            from . import msix
            try:
                msix.make_real_dir(state)
            except OSError:
                pass  # _ensure reports it
        return _ensure(state)
    return _ensure(os.path.join(REPO_ROOT, ".rbforge-home"))


def _ensure(d):
    try:
        os.makedirs(d, exist_ok=True)
    except OSError as exc:
        raise ForgeError("RBF-ARG-002", "cannot create RobloxForge home %r: %s" % (d, exc),
                         hint="set RBFORGE_HOME to a writable directory")
    return d


def docs_cache_dir():
    return os.path.join(home(), "creator-docs")


def docs_state_file():
    return os.path.join(home(), "docs-cache.json")


def receipts_dir():
    return _ensure(os.path.join(home(), "receipts"))


def backups_dir():
    return _ensure(os.path.join(home(), "config-backups"))


def skills_source_dir():
    return os.path.join(REPO_ROOT, "skills")


def templates_dir():
    return os.path.join(REPO_ROOT, "templates")


def expand(p):
    """Expand %VARS%, $VARS and ~ the way a Windows user would expect."""
    if not p:
        return p
    return os.path.expanduser(os.path.expandvars(p))


def _transient(exc):
    """A Windows sharing or access error that clears once another handle closes.

    Defender and the search indexer open a file or folder for a moment right after it is renamed or
    written, and os.replace fails with WinError 5 or 32 until they let go.
    """
    if isinstance(exc, PermissionError):
        return True
    return getattr(exc, "winerror", None) in (5, 32)


def replace(src, dst, attempts=10, pause=0.1):
    """os.replace with a short, bounded retry on a transient Windows lock (about one second at most).

    The one implementation for every rename that must not fail on a passing handle: job state files,
    and the docs cache swap, whose restore step used to fail once and leave the user with no cache.
    Any other error, or a lock that outlasts the retries, is raised unchanged.
    """
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except OSError as exc:
            if attempt == attempts - 1 or not _transient(exc):
                raise
            import time
            time.sleep(pause)


def walk(top):
    """os.walk in name order. The disk's own order differs between systems, and so would every report."""
    for base, dirs, files in os.walk(top):
        dirs.sort()
        files.sort()
        yield base, dirs, files


def which(exe):
    """shutil.which, but also honours PATHEXT quirks and returns None quietly."""
    import shutil
    return shutil.which(exe)

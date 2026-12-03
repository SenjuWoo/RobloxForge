"""Keep the forge's state folder out of a packaged app's private AppData copy.

A process started by a packaged (MSIX) desktop app - an agent's desktop app running a shell - gets a
NEW top-level folder under %LOCALAPPDATA% silently created in
%LOCALAPPDATA%\\Packages\\<package>\\LocalCache\\Local instead. Inside that app the views merge, so
everything looks fine; every other terminal sees only the real folder, so the docs cache, run ledger and
receipts split in two. Measured on Windows 11: a write inside a top-level folder that already exists
in real AppData stays real, and a process started through WMI runs outside the container.

So the state folder is created once, for real, before anything is written into it.
"""
import os
import subprocess
import sys
import time
import uuid

WINDOWS = sys.platform == "win32"


def _caches(local):
    """`LocalCache\\Local` of every package that has one."""
    root = os.path.join(local, "Packages")
    out = []
    try:
        for entry in os.scandir(root):
            cache = os.path.join(entry.path, "LocalCache", "Local")
            if os.path.isdir(cache):
                out.append(cache)
    except OSError:
        pass
    return out


def _top_level(path, local):
    """The name of `path`'s top-level folder under LOCALAPPDATA, or None when it is elsewhere."""
    if not local:
        return None
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(local))
    except ValueError:  # another drive
        return None
    first = rel.split(os.sep)[0]
    return None if first in ("..", ".", "") else first


def shadow_of(path, local=None):
    """The redirected copy that shadows `path`'s top-level folder, or None."""
    local = local or os.environ.get("LOCALAPPDATA", "")
    top = _top_level(path, local) if WINDOWS else None
    if not top:
        return None
    for cache in _caches(local):
        copy = os.path.join(cache, top)
        if os.path.exists(copy):
            return copy
    return None


def is_redirecting(local=None):
    """Probe: does a new top-level folder made by this process land in a package cache?

    The package identity API can say "no package" in a child shell that is still virtualized, so the
    answer comes from a probe folder, removed again at once.
    """
    local = local or os.environ.get("LOCALAPPDATA", "")
    if not WINDOWS or not local or not os.path.isdir(os.path.join(local, "Packages")):
        return False
    name = "rbforge-probe-" + uuid.uuid4().hex
    probe = os.path.join(local, name)
    try:
        os.mkdir(probe)
    except OSError:
        return False
    hit = False
    try:
        for cache in _caches(local):
            copy = os.path.join(cache, name)
            if os.path.isdir(copy):
                hit = True
                try:
                    os.rmdir(copy)
                except OSError:
                    pass
    finally:
        try:
            os.rmdir(probe)
        except OSError:
            pass
    return hit


def _run_outside(command):
    """Start `command` through WMI, which places it outside the package container."""
    script = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments "
              "@{ CommandLine = $env:RBFORGE_WMI_CMD }; exit [int]$r.ReturnValue")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                              env=dict(os.environ, RBFORGE_WMI_CMD=command), capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=60)
        return done.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def make_real_dir(path, run_outside=_run_outside, redirecting=is_redirecting):
    """Create a missing folder so that it is real even when this process is redirected.

    Returns "plain" (nothing special was needed), "real" (created outside the container) or
    "shadowed" (it could only be created inside the package's copy: the caller still gets a working
    folder, and `doctor` names the copy).
    """
    local = os.environ.get("LOCALAPPDATA", "")
    top = _top_level(path, local) if WINDOWS else None
    top_dir = os.path.join(local, top) if top else None
    if not top_dir or os.path.isdir(top_dir) or not redirecting(local):
        os.makedirs(path, exist_ok=True)
        return "plain"
    if run_outside('cmd.exe /c mkdir "%s"' % top_dir):
        for _ in range(50):  # WMI returns when the process is created, not when it has finished
            if os.path.isdir(top_dir):
                break
            time.sleep(0.1)
    os.makedirs(path, exist_ok=True)
    return "shadowed" if shadow_of(path, local) else "real"

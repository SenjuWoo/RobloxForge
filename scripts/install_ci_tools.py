#!/usr/bin/env python3
"""Install pinned Luau tools into .ci-tools/ for CI and local integration tests.

    python scripts/install_ci_tools.py selene stylua lune      # the offline suite's parser, formatter, runner
    python scripts/install_ci_tools.py luau-lsp --force         # re-download even when the pin is cached

The pins and the sha256 of every release asset live in scripts/ci-tools.lock.json. A download whose
bytes do not match its recorded digest is refused before anything is unpacked, and only the tool's
own executable is written out of the archive (never `extractall`). A cached executable is reused only
when it runs and reports the pinned version: a file merely being there proves nothing.

A download that fails in transit (TLS handshake timeout, reset connection, truncated body, HTTP 5xx or
429) is retried a bounded number of times with exponential backoff; a 4xx other than 408/429 is a wrong
pin, not weather, and fails at once. A digest mismatch is never retried.

Fails loudly: a CI job that silently loses its Luau parser is exactly how invalid code ships.
"""
import hashlib
import http.client
import io
import json
import os
import platform
import re
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, ".ci-tools")
LOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ci-tools.lock.json")
_VERSION = re.compile(r"([0-9]+\.[0-9]+[0-9a-zA-Z.\-]*)")
ATTEMPTS = 4          # one try plus three retries
BACKOFF = 5.0         # seconds before the first retry; doubles each time (5, 10, 20)
TIMEOUT = 180         # seconds per attempt (socket connect/read)
_RETRY_HTTP = {408, 429, 500, 502, 503, 504}


def load_lock(path=LOCK):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["tools"]


def platform_key(system=None, machine=None):
    system = (system or platform.system()).lower()
    machine = (machine or platform.machine()).lower()
    name = {"windows": "windows", "linux": "linux", "darwin": "macos"}.get(system)
    if name is None:
        raise SystemExit("unsupported platform: %s" % system)
    return "%s-%s" % (name, "aarch64" if machine in ("aarch64", "arm64") else "x86_64")


def probe_version(binary_path):
    """The version a cached binary reports, or None when it will not run at all."""
    try:
        proc = subprocess.run([binary_path, "--version"], capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    match = _VERSION.search((proc.stdout or "") + (proc.stderr or ""))
    return match.group(1) if match else None


def is_current(target, expected, probe=probe_version):
    """True only when the cached executable exists, runs, and reports the pinned version."""
    return os.path.isfile(target) and probe(target) == expected


def transient(exc):
    """True when a failed download is worth another attempt (network weather, not a wrong URL)."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in _RETRY_HTTP
    return isinstance(exc, (urllib.error.URLError, http.client.HTTPException, OSError))


def download(url, attempts=ATTEMPTS, backoff=BACKOFF, timeout=TIMEOUT, opener=None, sleep=time.sleep):
    """The body at `url`, retried with exponential backoff on transient failures; SystemExit otherwise."""
    opener = opener or urllib.request.urlopen
    for attempt in range(1, attempts + 1):
        try:
            with opener(url, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, http.client.HTTPException, OSError) as exc:
            if not transient(exc):
                raise SystemExit("download failed (not retried): %s: %s" % (url, exc))
            if attempt == attempts:
                raise SystemExit("download failed after %d attempts: %s: %s" % (attempts, url, exc))
            delay = backoff * (2 ** (attempt - 1))
            print("attempt %d/%d failed (%s); retrying in %.0fs" % (attempt, attempts, exc, delay),
                  file=sys.stderr)
            sleep(delay)


def verified(blob, want_sha256, name):
    """The bytes, or SystemExit when they are not the pinned release asset."""
    got = hashlib.sha256(blob).hexdigest()
    if got != want_sha256:
        raise SystemExit("%s: sha256 %s does not match the pinned %s - refusing to unpack it"
                         % (name, got, want_sha256))
    return blob


def unpack(blob, binary, target):
    """Write only the tool's executable out of the archive."""
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        member = next((n for n in archive.namelist() if n.replace("\\", "/").split("/")[-1] == binary), None)
        if member is None:
            raise SystemExit("the archive does not contain %s" % binary)
        with archive.open(member) as src, open(target, "wb") as out:
            out.write(src.read())
    if not binary.endswith(".exe"):
        os.chmod(target, os.stat(target).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def install(name, lock, force=False, fetch=None):
    if name not in lock:
        raise SystemExit("unknown tool %r; the lock file pins: %s" % (name, ", ".join(sorted(lock))))
    tool = lock[name]
    key = platform_key()
    asset = tool["assets"].get(key)
    if asset is None:
        raise SystemExit("%s %s has no pinned asset for %s (pinned: %s)"
                         % (name, tool["version"], key, ", ".join(sorted(tool["assets"]))))
    binary = tool["binary"] + (".exe" if key.startswith("windows") else "")
    os.makedirs(DEST, exist_ok=True)
    target = os.path.join(DEST, binary)
    if not force and is_current(target, tool["version"]):
        print("%s %s already at %s" % (name, tool["version"], target))
        return target
    url = "https://github.com/%s/releases/download/%s/%s" % (tool["repo"], tool["tag"], asset["name"])
    print("downloading", url)
    blob = (fetch or download)(url)
    unpack(verified(blob, asset["sha256"], asset["name"]), binary, target)
    print("installed %s (%s %s, sha256 verified)" % (target, name, tool["version"]))
    return target


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in args
    names = [a for a in args if not a.startswith("--")]
    lock = load_lock()
    if not names:
        print("usage: python scripts/install_ci_tools.py [--force] TOOL [TOOL ...]\npinned: %s"
              % ", ".join("%s %s" % (n, lock[n]["version"]) for n in sorted(lock)), file=sys.stderr)
        return 2
    for name in names:
        install(name, lock, force=force)
    github_path = os.environ.get("GITHUB_PATH")
    if github_path:
        with open(github_path, "a", encoding="utf-8") as fh:
            fh.write(DEST + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

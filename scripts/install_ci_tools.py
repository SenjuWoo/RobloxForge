#!/usr/bin/env python3
"""Install pinned Luau tools into .ci-tools/ for CI and local integration tests.

    python scripts/install_ci_tools.py selene stylua lune      # the offline suite's parser, formatter, runner
    python scripts/install_ci_tools.py luau-lsp --force         # re-download even when the pin is cached

The pins and the sha256 of every release asset live in scripts/ci-tools.lock.json. A download whose
bytes do not match its recorded digest is refused before anything is unpacked, and only the tool's
own executable is written out of the archive (never `extractall`). A cached executable is reused only
when it runs and reports the pinned version: a file merely being there proves nothing.

Fails loudly: a CI job that silently loses its Luau parser is exactly how invalid code ships.
"""
import hashlib
import io
import json
import os
import platform
import re
import stat
import subprocess
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEST = os.path.join(ROOT, ".ci-tools")
LOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ci-tools.lock.json")
_VERSION = re.compile(r"([0-9]+\.[0-9]+[0-9a-zA-Z.\-]*)")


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
    if fetch is None:
        with urllib.request.urlopen(url, timeout=180) as response:
            blob = response.read()
    else:
        blob = fetch(url)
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

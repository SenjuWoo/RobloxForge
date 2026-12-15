#!/usr/bin/env python3
"""Build the release archive from a Git ref: twice, identical bytes, tracked files only.

    python scripts/build_release.py v0.25.0 --out dist      # what release.yml runs
    python scripts/build_release.py HEAD --out dist         # a local dry run of the same build

Writes three files into --out:

    RobloxForge-<ref>.zip             `git archive` of the runtime paths below, nothing from a working tree
    RobloxForge-<ref>.zip.sha256      `sha256sum -c` format
    RobloxForge-<ref>.receipt.json    the commit, the archive digest, every file in it with its own
                                      sha256, and the pinned tool versions the gate ran with

The archive is built twice and the two results must be byte-identical before anything is written; a
build that cannot be repeated cannot be verified by anyone else either. Exit 0, or 1 with the reason.
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Runtime and product files only. Tests, CI config, STATE.md, PLAN.md and QUALITY.md stay in the
# repository; a downloader wants a working tool. docs/presentation holds the README images, so the zip's
# README renders. AGENTS.md is the agent contract, so it ships with the files it names (a test checks
# that every file the docs name is here, or that the doc naming it says it is not in the release zip).
PATHS = [
    "src", "mcp_server", "skills", "scripts", "templates", "knowledge", "assets", "docs/presentation",
    "docs/INTEGRATIONS.md", "tools", "rokit.toml", "uabs-companion.json",
    "Install.ps1", "Update.ps1", "Uninstall.ps1", "START-HERE.bat", "rbforge.cmd", "rbforge",
    "README.md", "AI-INTEGRATION.md", "AGENTS.md", "CLAUDE.md", "DECISIONS.md", "CHANGELOG.md",
    "LICENSE", "SECURITY.md", "THIRD-PARTY-NOTICES.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md",
]


def _git(*args):
    # The same bytes on every machine: no line-ending conversion from the builder's Git config, and
    # UTC, because a zip stores each file's time as local time.
    done = subprocess.run(["git", "-C", ROOT, "-c", "core.autocrlf=false", "-c", "core.eol=lf"] + list(args),
                          capture_output=True, env=dict(os.environ, TZ="UTC"))
    if done.returncode != 0:
        raise SystemExit("git %s failed: %s" % (" ".join(args), done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout


def archive(ref, name):
    """The zip's bytes. `git archive` reads the ref's tree, so an untracked file cannot ship."""
    with tempfile.TemporaryDirectory(prefix="rbf-release-") as tmp:
        out = os.path.join(tmp, "a.zip")
        _git("archive", "--format=zip", "--prefix=%s/" % name, "-o", out, ref, *PATHS)
        with open(out, "rb") as fh:
            return fh.read()


def build(ref, out_dir):
    name = "RobloxForge-%s" % ref.replace("/", "-")
    commit = _git("rev-parse", "%s^{commit}" % ref).decode().strip()
    first, second = archive(ref, name), archive(ref, name)
    if first != second:
        raise SystemExit("the archive is not reproducible: two builds of %s differ" % ref)
    digest = hashlib.sha256(first).hexdigest()
    files = []
    with zipfile.ZipFile(io.BytesIO(first)) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            files.append({"path": info.filename.split("/", 1)[1], "bytes": info.file_size,
                          "sha256": hashlib.sha256(z.read(info)).hexdigest()})
    with open(os.path.join(ROOT, "scripts", "ci-tools.lock.json"), encoding="utf-8") as fh:
        pins = {tool: spec["version"] for tool, spec in json.load(fh)["tools"].items()}
    receipt = {
        "schema": 1,
        "product": "RobloxForge",
        "ref": ref,
        "commit": commit,
        "archive": {"name": name + ".zip", "sha256": digest, "bytes": len(first)},
        "built_with": "git archive --format=zip, built twice, identical bytes",
        "gate": "python tests/run_tests.py (release.yml runs it before this build; a local build does not)",
        "gate_tools": pins,
        "bundled_binaries": [],
        "files": files,
    }
    os.makedirs(out_dir, exist_ok=True)
    zip_path = os.path.join(out_dir, name + ".zip")
    with open(zip_path, "wb") as fh:
        fh.write(first)
    with open(zip_path + ".sha256", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("%s  %s.zip\n" % (digest, name))
    with open(os.path.join(out_dir, name + ".receipt.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(receipt, fh, indent=1)
        fh.write("\n")
    return {"ok": True, "name": name, "commit": commit, "zip": zip_path, "sha256": digest,
            "bytes": len(first), "files": len(files), "reproducible": True}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the RobloxForge release archive from a Git ref.")
    ap.add_argument("ref", help="tag or commit to build, e.g. v0.25.0 or HEAD")
    ap.add_argument("--out", default="dist", help="output folder (default: dist)")
    args = ap.parse_args(argv)
    print(json.dumps(build(args.ref, args.out), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

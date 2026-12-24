"""Copyable kits: `rbforge templates` lists them, `rbforge templates NAME --to DIR` copies one in.

A kit is a folder under `templates/kits/` with a `KIT.md` (first line `# name - purpose`) and the files
it adds to a project, laid out as they go in the project. Copying never overwrites a file unless asked:
an existing file is reported as skipped so a project's own version survives.
"""
import os
import shutil

from .errors import ForgeError
from . import paths

KIT_DOC = "KIT.md"


def kits_dir():
    return os.path.join(paths.templates_dir(), "kits")


def _files(root):
    out = []
    for base, dirs, files in paths.walk(root):
        dirs.sort()
        for f in sorted(files):
            full = os.path.join(base, f)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if rel != KIT_DOC:
                out.append(rel)
    return out


def _purpose(root):
    try:
        with open(os.path.join(root, KIT_DOC), encoding="utf-8") as fh:
            first = fh.readline().strip().lstrip("#").strip()
    except OSError:
        return ""
    return first.split(" - ", 1)[1] if " - " in first else first


def catalog():
    d = kits_dir()
    if not os.path.isdir(d):
        return []
    return [{"name": n, "purpose": _purpose(os.path.join(d, n)), "files": _files(os.path.join(d, n)),
             "doc": os.path.join(d, n, KIT_DOC)}
            for n in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, n))]


def kit_root(name):
    # Only a catalog name: `..` or `.` is a directory too, and copied the whole templates tree in.
    names = [k["name"] for k in catalog()]
    root = os.path.join(kits_dir(), name or "")
    if name not in names:
        raise ForgeError("RBF-ARG-002", "no kit named %r" % (name,),
                         hint="kits: %s" % ", ".join(names))
    return root


TEXT_SUFFIXES = (".luau", ".lua", ".json", ".md", ".toml", ".txt")


def copy(name, dest=".", force=False):
    root = kit_root(name)
    written, skipped = [], []
    for rel in _files(root):
        target = os.path.join(dest, *rel.split("/"))
        if os.path.exists(target) and not force:
            skipped.append(rel)
            continue
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        src = os.path.join(root, *rel.split("/"))
        if rel.endswith(TEXT_SUFFIXES):
            # a Windows checkout with core.autocrlf hands us CRLF; the scaffold's StyLua wants LF
            with open(src, "rb") as fh:
                data = fh.read().replace(b"\r\n", b"\n")
            with open(target, "wb") as fh:
                fh.write(data)
        else:
            shutil.copyfile(src, target)
        written.append(rel)
    return {"kit": name, "to": os.path.abspath(dest), "written": written, "skipped": skipped,
            "doc": os.path.join(root, KIT_DOC),
            "note": "existing files were left alone; --force overwrites them" if skipped else None}

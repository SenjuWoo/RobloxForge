"""Rebuild docs/roblox-briefs/ from skills/: one file per specialist, in the form Studio Assistant takes.

Usage:
    python scripts/build_briefs.py           # write every brief that differs
    python scripts/build_briefs.py --check   # change nothing; exit 1 and name the briefs that differ

A brief is the specialist's SKILL.md with `enabled: true` in its front matter and its references appended,
because Assistant takes a single file. The skills are the source: never edit a brief by hand.
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROUTERS = ("roblox-game-development", "roblox-docs")  # they route or run the CLI: no use inside Assistant


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().replace("\r\n", "\n")


def _anchor(rel):
    return "reference-" + re.sub(r"[^a-z0-9]+", "-", rel.lower())


def names(root=ROOT):
    skills = os.path.join(root, "skills")
    return [n for n in sorted(os.listdir(skills))
            if n not in ROUTERS and os.path.isfile(os.path.join(skills, n, "SKILL.md"))]


def render(name, root=ROOT):
    base = os.path.join(root, "skills", name)
    _, front, body = _read(os.path.join(base, "SKILL.md")).split("---\n", 2)
    folder = os.path.join(base, "references")
    refs = ["references/" + f for f in sorted(os.listdir(folder)) if f.endswith(".md")] if os.path.isdir(folder) else []

    def link(text):
        for rel in refs:
            text = text.replace("](%s)" % rel, "](#%s)" % _anchor(rel))
        return text

    out = ["---\n", front, "enabled: true\n", "---\n", link(body.strip("\n")), "\n"]
    for rel in refs:
        text = _read(os.path.join(base, *rel.split("/"))).strip("\n")
        out += ['\n---\n\n<a id="%s"></a>\n\n## Appendix: %s\n\n' % (_anchor(rel), rel), link(re.sub(r"\A# ", "### ", text)), "\n"]
    return "".join(out)


def stale(root=ROOT):
    """{path: text it should have (None: no such specialist)} for every brief that is not what skills/ gives."""
    folder = os.path.join(root, "docs", "roblox-briefs")
    want = {n + ".md": render(n, root) for n in names(root)}
    have = set(os.listdir(folder)) if os.path.isdir(folder) else set()
    out = {f: text for f, text in want.items() if f not in have or _read(os.path.join(folder, f)) != text}
    out.update({f: None for f in have - set(want)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="report only; exit 1 when a brief differs")
    args = ap.parse_args(argv)
    folder = os.path.join(ROOT, "docs", "roblox-briefs")
    changed = stale()
    for name, text in sorted(changed.items()):
        if text is None:
            print("no specialist behind it (remove by hand): %s" % name)
        elif args.check:
            print("differs: %s" % name)
        else:
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            print("written: %s" % name)
    if not changed:
        print("every brief matches skills/")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())

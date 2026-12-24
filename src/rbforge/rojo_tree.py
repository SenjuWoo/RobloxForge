"""Which Studio instance does each source file become? The tree Rojo builds, for `rbforge push`.

With rojo installed the answer is `rojo sourcemap`, so names, classes, globs, nested project files and sync
rules come out exactly as `rojo serve` syncs them. Without it (or when rojo cannot read the project) a
built-in walk gives the same table for nested project files, `globIgnorePaths`, `emitLegacyScripts`, init
scripts and meta files; `syncRules` need rojo. A test compares the two (Rojo 7.8.1).
"""
import collections
import json
import os
import re
import subprocess

from .errors import ForgeError
from .tooling import _which

# parent: the instance names from the service down, never joined with "." - a Wally folder is named
# `evaera_promise@4.0.0`. run_context: the RunContext name to set, or None when the project leaves it alone.
Target = collections.namedtuple("Target", "parent name klass run_context")

# targets: {normcase path: [Target, ...]} (one file can be mapped twice). classes: {names from the service
# down: class} for what a container must be. spelled: normcase path -> the path as written on disk.
# missing: `$path` values that point at nothing. source: what built the table, for the report.
Tree = collections.namedtuple("Tree", "targets classes spelled missing source")

SCRIPT_CLASSES = ("Script", "LocalScript", "ModuleScript")
LUAU = (".luau", ".lua")
SCRIPT_SUFFIXES = tuple(side + ext for side in (".server", ".client", ".plugin", "") for ext in LUAU)
# In Rojo's order: the first one present turns its folder into that script.
INIT_NAMES = tuple("init" + side + ext for side in ("", ".server", ".client", ".plugin") for ext in LUAU)
NESTED = ("default.project.json", "default.project.jsonc")
PROJECT = (".project.json", ".project.jsonc")
# Either a JSON string, kept, or a comment; then the same for a comma before a closing bracket.
_COMMENT = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', re.S)
_TRAILING_COMMA = re.compile(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])')
# A child of the DataModel that has no $className is that service; these two are Rojo's other known names.
_KNOWN_CLASS = {("StarterPlayer", "StarterPlayerScripts"), ("StarterPlayer", "StarterCharacterScripts")}


def script_name(filename):
    """The instance name Rojo gives a script file: the name minus its script suffix only.

    `Foo.spec.luau` is the ModuleScript `Foo.spec`, not `Foo` - cutting at the first dot pushed a spec
    file into its own module and made the two overwrite each other.
    """
    for suffix in SCRIPT_SUFFIXES:
        if filename.endswith(suffix):
            return filename[:-len(suffix)]
    return filename


def load_json(path):
    """A project or meta file as Rojo reads it: JSON that may hold comments and trailing commas."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    for extra in (_COMMENT, _TRAILING_COMMA):
        text = extra.sub(lambda m: m.group(0) if m.group(0)[0] == '"' else " ", text)
    return json.loads(text)


def _side(filename):
    """The script suffix of a file name without its dot (server, client or plugin), or an empty string."""
    stem = next((filename[:-len(e)] for e in LUAU if filename.endswith(e)), "")
    return next((s for s in ("server", "client", "plugin") if stem.endswith("." + s)), "")


def _script_class(filename, legacy):
    side = _side(filename)
    if side == "client":
        return "LocalScript" if legacy else "Script"
    return "Script" if side else "ModuleScript"


def _run_context(script_path, klass, legacy, declared=None):
    """The RunContext Rojo would set, or None when nothing in the project asks for one.

    `declared` is the project node's own `$properties.RunContext`; a meta file beside the script wins over
    the file name. With legacy scripts and no such property push leaves the Studio value alone.
    """
    if klass != "Script":
        return None
    folder, base = os.path.split(script_path)
    meta = _meta(folder, "init" if base in INIT_NAMES else script_name(base))
    asked = declared if declared is not None else (meta.get("properties") or {}).get("RunContext")
    if asked is not None:
        return asked if isinstance(asked, str) else None
    side = _side(base)
    if side == "plugin":
        return "Plugin"
    return None if legacy or not side else side.capitalize()


def _meta(folder, name):
    """The meta file of `name` in `folder`, or {} without one that can be read."""
    for ext in (".meta.json", ".meta.jsonc"):
        try:
            data = load_json(os.path.join(folder, name + ext))
        except (OSError, ValueError):
            continue
        return data if isinstance(data, dict) and isinstance(data.get("properties") or {}, dict) else {}
    return {}


def _project(path):
    """A project file as a dict with a usable `tree`, or a structured error."""
    try:
        data = load_json(path)
        tree = data.get("tree")
    except (OSError, ValueError, AttributeError) as exc:
        raise ForgeError("RBF-ARG-002", "cannot read Rojo project %s: %s" % (path, exc),
                         hint="run `rbforge check` on the project; it names the malformed field")
    if not isinstance(tree, dict) or not tree:
        raise ForgeError("RBF-ARG-002", "Rojo project %s has no 'tree' object" % path,
                         hint="Rojo needs a non-empty tree; `rbforge check` validates the project")
    return data


def _is_legacy(data):
    return data.get("emitLegacyScripts") is not False


def read(project_file, use_rojo=True):
    """The Tree of a place project. `use_rojo=False` takes the built-in walk."""
    project_file = os.path.abspath(project_file)
    data = _project(project_file)
    declared, contexts = _declared(data["tree"])
    why = "rojo not asked"
    if use_rojo:
        root, why = _sourcemap(project_file)
        if root is not None:
            _require_place(root.get("className"), project_file)
            tree = _from_sourcemap(root, project_file, declared, contexts, _is_legacy(data))
            if tree.targets:
                return _tidy(tree)
            why = "rojo sourcemap lists no script"  # the walk below can say which $path is wrong
    root_class = data["tree"].get("$className") or ("Folder" if "$path" in data["tree"] else "DataModel")
    _require_place(root_class, project_file)
    if "syncRules" in data:
        why += "; syncRules are not applied"
    return _tidy(_walk(project_file, data, declared, contexts, "built-in walk (%s)" % why))


def _tidy(tree):
    """Targets shallowest first, and only the classes of containers a target sits in."""
    for found in tree.targets.values():
        found.sort(key=lambda to: (len(to.parent), to.parent, to.name))
    used = {to.parent[:i] for found in tree.targets.values() for to in found for i in range(1, len(to.parent) + 1)}
    return tree._replace(classes={path: klass for path, klass in tree.classes.items() if path in used})


def _require_place(root_class, project_file):
    if root_class != "DataModel":
        raise ForgeError("RBF-ARG-002", "%s is a model project (its root is a %s, not a DataModel)"
                         % (project_file, root_class),
                         hint="push needs the place project: pass it with --project")


def _declared(tree):
    """({names: $className}, {names: $properties.RunContext}) of the nodes the project file itself spells out."""
    classes, contexts = {}, {}

    def visit(node, path):
        if not isinstance(node, dict):
            return
        if path and isinstance(node.get("$className"), str):
            classes[path] = node["$className"]
        props = node.get("$properties")
        if isinstance(props, dict) and props.get("RunContext") is not None:
            contexts[path] = props["RunContext"]
        for key, value in node.items():
            if not key.startswith("$"):
                visit(value, path + (key,))

    visit(tree, ())
    return classes, contexts


# ------------------------------------------------------------------ rojo sourcemap

def _sourcemap(project_file):
    """(root node, None) from `rojo sourcemap`, or (None, why there is none)."""
    exe = _which("rojo")
    if not exe:
        return None, "rojo is not installed"
    try:
        # cwd: a rokit shim picks the version the project pins.
        done = subprocess.run([exe, "sourcemap", project_file, "--include-non-scripts"], capture_output=True,
                              cwd=os.path.dirname(project_file), stdin=subprocess.DEVNULL, timeout=90)
        root = json.loads(done.stdout.decode("utf-8", "replace")) if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return None, "rojo sourcemap failed: %s" % exc
    if not isinstance(root, dict):
        said = " ".join(done.stderr.decode("utf-8", "replace").split())
        return None, "rojo sourcemap failed: %s" % (said[:300] or "exit %s, no tree" % done.returncode)
    return root, None


def _from_sourcemap(root, project_file, declared, contexts, legacy):
    base = os.path.dirname(project_file)
    out = Tree({}, dict(declared), {}, [], "rojo sourcemap")

    def visit(node, path, legacy):
        files = [os.path.normpath(os.path.join(base, f)) for f in node.get("filePaths") or []]
        klass = node.get("className")
        nested = next((f for f in files if f.endswith(PROJECT)), None) if path else None
        if nested:  # its own setting, never the outer one's; of several the innermost comes first
            legacy = _is_legacy(_project(nested))
        # The first script is the one Rojo used: a folder with init.luau and init.server.luau lists both.
        script = next((f for f in files if f.endswith(LUAU)), None)
        _contain(out, path, klass)
        if script and klass in SCRIPT_CLASSES:
            _put(out, script, Target(path[:-1], path[-1], klass,
                                     _run_context(script, klass, legacy, contexts.get(path))))
        for child in node.get("children") or []:
            visit(child, path + (child.get("name", ""),), legacy)

    visit(root, (), legacy)
    return out


def _contain(tree, path, klass):
    """Remember what a container must be. A plain Folder is recorded only where the project declares one: a
    folder on disk may stand in the place as a Model someone made."""
    if len(path) > 1 and klass and klass != "Folder":
        tree.classes.setdefault(path, klass)


def _put(tree, path, target):
    key = os.path.normcase(path)
    tree.spelled.setdefault(key, path)
    if target not in tree.targets.setdefault(key, []):
        tree.targets[key].append(target)


# ------------------------------------------------------------------ the built-in walk

def _walk(project_file, data, declared, contexts, source):
    out = Tree({}, dict(declared), {}, [], source)

    def project(file, data, path, ignores, open_dirs):
        base = os.path.dirname(file)
        globs = [g for g in data.get("globIgnorePaths") or [] if isinstance(g, str)]
        scope = (_is_legacy(data), ignores + [(base, glob_regex(g)) for g in globs])
        node(data["tree"], path, base, scope, open_dirs)

    def node(spec, path, base, scope, open_dirs):
        p = spec.get("$path")
        optional = isinstance(p, dict)
        if optional:
            p = p.get("optional")
        if isinstance(p, str) and p:
            full = os.path.normpath(os.path.join(base, p))
            if os.path.exists(full):
                entry(full, path, scope, open_dirs)
            elif not optional:
                # A typo'd path used to map nothing, and `push ALL` then reported 0 pushed, exit 0.
                out.missing.append(p)
        klass = spec.get("$className")
        _contain(out, path, klass if isinstance(klass, str) else path[-1] if path in _KNOWN_CLASS else None)
        for key, value in spec.items():
            if not key.startswith("$") and isinstance(value, dict):
                node(value, path + (key,), base, scope, open_dirs)

    def entry(full, path, scope, open_dirs):
        if os.path.isdir(full):
            real = os.path.realpath(full)
            if real not in open_dirs:  # a link back to a folder being read would never end
                directory(full, path, scope, open_dirs | {real})
        elif full.endswith(PROJECT):
            project(full, _project(full), path, scope[1], open_dirs)
        elif full.endswith(LUAU):
            script(full, path, scope[0])

    def directory(full, path, scope, open_dirs):
        names = sorted(os.listdir(full))
        nested = _nested(full)
        if nested:
            project(nested, _project(nested), path, scope[1], open_dirs)
            return
        init = next((n for n in INIT_NAMES if n in names), None)
        if init:
            script(os.path.join(full, init), path, scope[0])
        else:
            _contain(out, path, _meta(full, "init").get("className"))
        for n in names:
            child = os.path.join(full, n)
            # Like Rojo, globs drop what a folder scan finds, not init files or an explicit $path.
            if n not in INIT_NAMES and not any(_ignored(child, base, rx) for base, rx in scope[1]):
                name = _child_name(child)
                if name is not None:
                    entry(child, path + (name,), scope, open_dirs)

    def script(full, path, legacy):
        if path:
            klass = _script_class(os.path.basename(full), legacy)
            _contain(out, path, klass)
            _put(out, full, Target(path[:-1], path[-1], klass,
                                   _run_context(full, klass, legacy, contexts.get(path))))

    project(project_file, data, (), [], frozenset())
    return out


def _nested(folder):
    """The project file that stands for a whole folder, or None."""
    return next((p for p in (os.path.join(folder, n) for n in NESTED) if os.path.isfile(p)), None)


def _child_name(full):
    """The instance name of a folder entry, or None when it is not something push can write."""
    base = os.path.basename(full)
    if os.path.isdir(full):
        nested, fallback = _nested(full), base
        if not nested:
            return base
    elif base.endswith(PROJECT):
        nested, fallback = full, base[:base.rindex(".project.")]
    else:
        return script_name(base) if base.endswith(LUAU) else None
    name = _project(nested).get("name")
    return name if isinstance(name, str) else fallback


def _ignored(path, base, regex):
    try:
        rel = os.path.relpath(path, base).replace("\\", "/")
    except ValueError:  # another Windows drive
        return False
    return not rel.startswith("../") and regex.match(rel) is not None


def glob_regex(glob):
    """A `globIgnorePaths` pattern as a regex, by the rules of the globset crate Rojo uses: `*` and `?` match a
    slash too, `**/` is any number of folders, and `[ab]`, `[!a]` and `{a,b}` work."""
    out, i, depth = "", 0, 0
    while i < len(glob):
        c = glob[i]
        if glob.startswith("**/", i) and (i == 0 or glob[i - 1] == "/"):
            out += "(?:.*/)?"
            i += 3
            continue
        if c in "*?":
            out += ".*" if c == "*" else "."
        elif c == "[" and "]" in glob[i + 2:]:
            end = glob.index("]", i + 2)
            body = glob[i + 1:end].replace("\\", "\\\\")
            out += "[" + ("^" + body[1:] if body[0] in "!^" else body) + "]"
            i = end
        elif c == "{" and "}" in glob[i:]:
            out, depth = out + "(?:", depth + 1
        elif c == "}" and depth:
            out, depth = out + ")", depth - 1
        elif c == "," and depth:
            out += "|"
        else:
            out += re.escape(c)
        i += 1
    try:
        return re.compile(out + r"\Z", re.S)
    except re.error:
        return re.compile(r"(?!)")  # a pattern globset would refuse matches nothing

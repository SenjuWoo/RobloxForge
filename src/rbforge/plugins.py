"""Detect installed Studio plugins, and say what each one changes.

Why this exists: some Roblox workflow tools are paid or freemium (ForgeGUI,
Moon Animator, Archimedes, Atmos). RobloxForge must never REQUIRE one, but when
a user already owns one the agent should use it instead of building a
worse version by hand. That is only possible if the agent can find out what is
actually installed, so this module answers that from disk instead of guessing.

Detection is filename-based and therefore approximate: Studio installs
marketplace plugins into %LOCALAPPDATA%/Roblox/Plugins, local plugins are saved
there by hand. A rename breaks the match, so an unmatched plugin is reported as
"unknown" rather than silently ignored - and the free path is always valid when
nothing matches.
"""
import os
import re

from . import paths

# Known tools. `price` is deliberately conservative: "free", "paid", or
# "freemium". Anything we are not sure of says "check listing" instead of a
# guess, because a wrong price claim is worse than no claim.
KNOWN = {
    "forgegui": {
        "label": "ForgeGUI",
        "price": "freemium",
        "match": ("forgegui", "forge gui"),
        "gives": "AI-generated UI designs, 3D models, thumbnails and script drafts",
        "bridge": "Its output is a DESIGN REFERENCE, not importable Instances. Save "
                  "the image, pass it to store_image, then implement the layout as "
                  "Instances/Fusion yourself. Never claim a ForgeGUI design is "
                  "'in the game' until the instances exist and render.",
        "free_alternative": "Fusion 0.3 layout from ui-mobile.md, or GuiForge (free)",
    },
    "guiforge": {
        "label": "GuiForge",
        "price": "free",
        "match": ("guiforge",),
        "gives": "free Roblox UI editor with Figma export",
        "bridge": "Exports can be imported as instances; still verify anchoring, "
                  "scaling and safe-area handling before shipping.",
        "free_alternative": "itself - this is the free path",
    },
    "uilabs": {
        "label": "UI Labs",
        "price": "free",
        "match": ("uilabs", "ui labs", "ui-labs"),
        "gives": "Storybook-style instant UI preview with hot reload",
        "bridge": "Great for iterating on a component without a playtest; it does "
                  "not verify gameplay, so the playtest rule still applies.",
        "free_alternative": "itself - this is the free path",
    },
    "sketch": {
        "label": "Sketch (Figma-like UI editor)",
        "price": "check listing",
        "match": ("sketch",),
        "gives": "visual UI editor inside Studio",
        "bridge": "Use it to arrange layout; the agent should still own the code "
                  "side and confirm the final ScreenGui hierarchy.",
        "free_alternative": "Fusion 0.3 + ui-mobile.md layout rules",
    },
    "moonanimator": {
        "label": "Moon Animator",
        "price": "paid",
        "match": ("moonanimator", "moon animator"),
        "gives": "advanced animation editing",
        "bridge": "If present, the user may hand you animations; you still drive "
                  "them with Animator/AnimationTrack API and verify playback.",
        "free_alternative": "Roblox's built-in Animation Editor (free, built in)",
    },
    "archimedes": {
        "label": "Archimedes",
        "price": "paid",
        "match": ("archimedes",),
        "gives": "CSG mesh/infill tools",
        "bridge": "Use only if the user already owns it; the free path is "
                  "generate_mesh + primitive unions.",
        "free_alternative": "generate_mesh (MCP) and Part unions",
    },
    "atmos": {
        "label": "Atmos",
        "price": "paid",
        "match": ("atmos",),
        "gives": "procedural weather and sky systems",
        "bridge": "If installed, prefer it over hand-rolled effects, but confirm "
                  "the generated instances are anchored and cheap.",
        "free_alternative": "Atmosphere/Clouds/lighting presets in "
                            "worldbuilding-lighting.md",
    },
    "robloxstudio_mcp": {
        "label": "robloxstudio-mcp bridge (Roqer / community Studio MCP)",
        "price": "free",
        # Installed as MCPPlugin / MCPInspectorPlugin by robloxstudio-mcp and by the Roqer desktop agent.
        "match": ("mcpplugin", "mcpinspectorplugin", "roqer", "robloxstudio mcp"),
        "gives": "a second, third-party MCP into Studio with its own tool names (instances, scripts, "
                 "multi-client playtests, profiling)",
        "bridge": "Two MCPs can reach the same place. RobloxForge's live commands (push, probe --run, "
                  "servertest, evidence) speak only to the official Studio MCP: do not mix the "
                  "two tool sets in one plan, and treat an edit made through the bridge as unverified until "
                  "RobloxForge has read it back or a receipt covers it.",
        "free_alternative": "the official Studio MCP built into Roblox Studio (its Quick connect list wires agents)",
    },
    "f3x": {
        "label": "F3X (building tools)",
        "price": "free",
        "match": ("f3x", "building tools by f3x", "f3x building tools"),
        "gives": "fast manual building/duplication",
        "bridge": "Mostly a human tool; the agent's equivalent is procedural part "
                  "building via execute_luau.",
        "free_alternative": "itself",
    },
}


def plugin_dirs():
    """Every directory Studio loads user plugins from, if it exists."""
    base = os.path.join(paths.local_appdata(), "Roblox", "Plugins")
    out = []
    if os.path.isdir(base):
        out.append(base)
    env = os.environ.get("RBFORGE_PLUGIN_DIR")
    if env and os.path.isdir(paths.expand(env)) and paths.expand(env) not in out:
        out.append(paths.expand(env))
    return out


def _listdir(path):
    """A folder we may not read (permissions, a sync client mid-update) is skipped, not fatal."""
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []


def _installed_names(dirs):
    names = []
    for base in dirs:
        for entry in _listdir(base):
            low = entry.lower()
            if low.endswith(".rbxm") or low.endswith(".rbxmx"):
                names.append(entry.rsplit(".", 1)[0])
            elif os.path.isdir(os.path.join(base, entry)):
                names.append(entry)
                # local plugins are often saved as Folder/Plugin.rbxm
                for inner in _listdir(os.path.join(base, entry)):
                    if inner.lower().endswith((".rbxm", ".rbxmx")):
                        names.append(inner.rsplit(".", 1)[0])
    return names


# Words a user or the marketplace tacks on to a plugin's own name: `Atmos v2`, `Moon Animator 2`,
# `Atmos - Copy`. Anything else after the name makes it a different plugin (`RoqerFan`).
_TRAILING_NOISE = re.compile(r"^(?:v?\d+(?:\.\d+)*|plugin|plugins|beta|latest|copy|local|backup|old|new)$")


def _name_tokens(name):
    """`F3XClone-notreally` -> ['f3x', 'clone', 'notreally']; `MCPPlugin` -> ['mcp', 'plugin']."""
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", name)
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
    # `Animator2` -> `Animator 2`, but a `v2` version tag stays one token.
    spaced = re.sub(r"([A-Za-z]{2,})(\d+)(?=$|[^A-Za-z0-9])", r"\1 \2", spaced)
    return [t.lower() for t in re.split(r"[^A-Za-z0-9]+", spaced) if t]


def _matches(name, phrases):
    """True when the plugin is named exactly one of `phrases` (spacing, case and punctuation aside),
    optionally followed by version or copy noise. Substrings never count: `AtmosphereEditor` is not
    Atmos and `MyMcpPluginHelper` is not the MCP bridge."""
    tokens = _name_tokens(name)
    while tokens and _TRAILING_NOISE.match(tokens[-1]) and len(tokens) > 1:
        candidate = "".join(tokens)
        if candidate in phrases:
            return True
        tokens = tokens[:-1]
    return "".join(tokens) in phrases


def _phrases(meta):
    return {re.sub(r"[^a-z0-9]", "", m.lower()) for m in meta["match"]}


def status():
    """What is installed, what it changes, and the free path either way."""
    dirs = plugin_dirs()
    if not dirs:
        return {
            "plugin_dirs": [],
            "installed": [],
            "known": [],
            "unknown_count": 0,
            "note": "No user plugin folder found - Studio has no third-party "
                    "plugins installed. Every RobloxForge workflow has a free "
                    "path that needs none.",
            "free_path_is_default": True,
        }

    names = _installed_names(dirs)
    phrases = {key: _phrases(meta) for key, meta in KNOWN.items()}
    known = []
    for key, meta in KNOWN.items():
        hits = [n for n in names if _matches(n, phrases[key])]
        if not hits:
            continue
        known.append({
            "id": key,
            "label": meta["label"],
            "price": meta["price"],
            "detected_as": sorted(set(hits)),
            "gives": meta["gives"],
            "bridge": meta["bridge"],
            "free_alternative": meta["free_alternative"],
        })

    unknown = [n for n in names if not any(_matches(n, p) for p in phrases.values())]
    paid_present = [k["label"] for k in known if k["price"] in ("paid", "freemium")]

    if not names:
        note = ("Plugin folder exists but is empty. Nothing optional is required; "
                "the free path in references/free-stack.md covers every workflow.")
    elif paid_present:
        note = ("Paid/freemium tools detected (%s). Use them because the user "
                "already has them, never make them a requirement, and keep the "
                "free alternative in mind." % ", ".join(paid_present))
    else:
        note = "Only free plugins detected. No purchase is needed for any workflow."

    return {
        "plugin_dirs": dirs,
        "installed": sorted(set(names)),
        "known": known,
        "unknown_count": len(set(unknown)),
        "note": note,
        "free_path_is_default": not known,
    }

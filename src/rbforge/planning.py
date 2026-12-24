"""`rbforge plan`: what to build first and what proves it.

A request for a game gets a first slice: a loop to prove, who owns what, a build order, a proof list. A
request for one part of a game that exists gets the guides for that part and the questions that decide
it, not a whole-game design. Words that fit both get the guides and the command for each reading.
Deterministic templates, not a creative act: the request stays the scope.

The genre slices live in templates/genre/<genre>.md, the one place they are written.
"""
import os
import re

from .errors import ForgeError
from . import paths

GENRES = ["generic", "horror", "obby", "round", "rpg", "shooter", "simulator", "survival", "towerdefense", "tycoon"]

# What people call these genres. An unknown word is an error, not a silent "generic".
_ALIASES = {
    "fps": "shooter", "tps": "shooter", "combat": "shooter", "pvp": "shooter",
    "rounds": "round", "minigame": "round", "minigames": "round",
    "td": "towerdefense", "tower-defense": "towerdefense", "tower_defense": "towerdefense",
    "wave": "towerdefense", "waves": "towerdefense",
    "adventure": "rpg", "story": "horror",
    "extraction": "survival", "crafting": "survival", "base": "survival",
    "clicker": "simulator", "incremental": "simulator",
    "parkour": "obby",
}

# Aliases that work as a genre argument but name a feature, a mode or a setting inside a sentence:
# "a story driven rpg" planned a horror game and "a zombie wave survival game" a tower defense.
_ARGUMENT_ONLY = {"combat", "pvp", "rounds", "wave", "waves", "adventure", "story", "crafting", "base"}

GENRE_CHOICES = GENRES + sorted(_ALIASES)

# Names of a genre that take more than one word, so they cannot be a genre argument.
_PHRASES = {"tower defense": "towerdefense", "tower defence": "towerdefense",
            "round based": "round", "battle royale": "round", "murder mystery": "round",
            "hide and seek": "round", "last man standing": "round",
            "role playing game": "rpg", "obstacle course": "obby"}

# Which specialist guide covers which words: a guide (its SKILL.md) or one of its references, then words and
# phrases, plural included. One word may name two guides.
_GUIDES = (
    ("roblox-game-systems/references/combat.md",
     "combat, weapon, sword, gun, melee, damage, hitbox, headshot, pvp, health bar"),
    ("roblox-game-systems/references/inventory-shop.md",
     "inventory, inventories, shop, item, equip, backpack, pet"),
    ("roblox-game-systems/references/progression.md",
     "leaderstats, leaderboard, xp, level up, leveling, daily reward, streak, checkpoint"),
    ("roblox-game-systems/references/round-system.md", "round, intermission, lobby, lobbies, map vote, map voting"),
    ("roblox-game-systems",
     "currency, currencies, coin, economy, quest, upgrade, rebirth, prestige, crafting, codes"),
    ("roblox-data-stores",
     "save, saving, saved, autosave, data store, datastore, data loss, lost data, persistence, persistent, "
     "leaderboard, trade, trading"),
    ("roblox-data-stores/references/memory-and-messaging.md",
     "queue, server list, server browser, cross server, announcement"),
    ("roblox-monetization",
     "monetize, monetise, monetization, robux, game pass, gamepass, battle pass, season pass, developer product, "
     "dev product, subscription, purchase, loot box, gacha, lootbox, donation"),
    ("roblox-monetization/references/ads-and-extras.md", "rewarded ad, video ad, private server"),
    ("roblox-ui",
     "ui, gui, hud, menu, screen, button, minimap, health bar, tooltip, popup"),
    ("roblox-input",
     "input, control, keybind, camera, gamepad, controller, touchscreen, sprint, sprinting, mouse lock, first person, "
     "third person, crosshair"),
    ("roblox-characters-animation",
     "animation, animate, emote, avatar, outfit, respawn, jump, dash, sprint, sprinting, walk speed, walkspeed, "
     "ragdoll, tool, tween, viewmodel"),
    ("roblox-npc-ai",
     "npc, enemy, enemies, boss, mob, monster, zombie, pathfinding, chase, follower, pet, shopkeeper, spawner"),
    ("roblox-physics",
     "physics, vehicle, car, boat, plane, driving, drivable, projectile, raycast, elevator, conveyor, collision, "
     "explosion"),
    ("roblox-physics/references/server-authority.md",
     "server authority, netcode, competitive, ranked, rollback"),
    ("roblox-world-building",
     "map, terrain, lighting, day night, weather, skybox, particle, vfx, destructible, destruction, procedural"),
    ("roblox-architecture/references/streaming.md", "streaming, open world, huge map, large map"),
    ("roblox-audio", "music, sound, audio, sfx, footstep, ambience, voice chat"),
    ("roblox-text-chat", "chat, chat command, text filter, name tag, nametag, custom name"),
    ("roblox-teleport-matchmaking",
     "teleport, matchmaking, parties, party system, lobby, lobbies, dungeon, sub place, reserved server"),
    ("roblox-security",
     "exploit, exploiter, cheat, cheater, cheating, hacker, hacking, ban, trade, trading, rate limit"),
    ("roblox-networking", "remote, remoteevent, replication, replicate, bandwidth, ping"),
    ("roblox-performance",
     "lag, laggy, lagging, low fps, fps drop, frame rate, stutter, memory leak, performance, optimize, optimise"),
    ("roblox-analytics-liveops",
     "analytics, funnel, onboarding, tutorial, ab test, badge, notification, live event, limited time, "
     "daily reward, season pass, feature flag, retention"),
    ("roblox-testing", "unit test, test suite, automated test"),
    ("roblox-tooling", "rojo, wally, github action, linter"),
    ("roblox-open-cloud", "open cloud, webhook, api key, http request, discord"),
)


def _word(phrases):
    """One pattern for any of these phrases as whole words, plural or not, longest first."""
    return re.compile(r"\b(?:%s)(?:e?s)?\b" % "|".join(sorted(phrases, key=len, reverse=True)))


_GUIDE_PATTERNS = [(guide, _word(words.split(", "))) for guide, words in _GUIDES]

# A request is read as one change, or as a whole game, only on words that say so. Many games have a command for a
# title ("raise a dragon", "speed up your car") and many changes name no verb ("the doors stay open"), so no word
# list decides every request, and a longer one only moves the mistakes. The rest is "unclear": the caller knows.
_LEAD_IN = re.compile(r"^(?:(?:please|can|could|would|you|i|we|want|need|like|to|help|me|us|let|lets|now|just|also) )+")
_CHANGE = re.compile(r"^(?:add|fix|debug|improve|optimi[sz]e|change|update|replace|remove|rework|refactor|polish|"
                     r"rebalance|nerf|buff|migrate|integrate|why|implement|investigate|diagnose|tweak|adjust|redesign|"
                     r"rewrite|audit|review|translate|locali[sz]e|moneti[sz]e)(?! your)\b")
_COMPLAINT = re.compile(r"^(?:my|our)\b.*\b(?:not|isn t|aren t|doesn t|don t|won t|can t|broken|stopped|fails?|"
                        r"crash(?:es)?|lags?|resets?|disappears?)\b")
_FAULT = re.compile(r"\b(?:fix (?:it|this|that)|(?:is|are|s) broken|buggy|memory leaks?|fps drops?|"
                    r"(?:bugs?|glitch(?:es)?|errors?|exploits?) (?:in|with|when|where)|"
                    r"(?:not|isn t|aren t|doesn t|don t|stopped|stops) (?:working|saving|loading|showing|spawning|work|"
                    r"save|load|show|spawn|respond))\b")
_KIND = (r"(?:game|experience|simulator|sim|tycoon|obby|rpg|shooter|fps|tower defen[cs]e|battle royale|horror|survival|"
         r"parkour|mmo(?:rpg)?|clone)")
_OWN_GAME = re.compile(r"\b(?:my|our) (?!own\b|first\b|next\b|new\b|dream\b)(?:\w+ )?(?:%s|place|project|map|lobby)\b|"
                       r"\b(?:this|existing|current) (?:%s|place|project)\b|\b(?:in|to|for|from) the game\b"
                       % (_KIND, _KIND))
_PART = re.compile(r"\b(?:system|feature|mechanic|leaderboard|leaderstats|inventory|menu|hud|gui|ui|screen|button|"
                   r"minimap|checkpoints?|keybinds?|game ?pass(?:es)?|badges?|daily rewards?|matchmaking|commands?|"
                   r"double jump|health bar|animations?)$")
_CONNECTOR = re.compile(r"\b(?:with|where|that|which|for|in|on|to|so|when|about|and|of|from|like|using|inside)\b")
# A whole game: "make a horror game ...", "anime tower defense ...", "a tycoon where you ...", "debug the matrix, a
# puzzle game".
_WHOLE = re.compile(r"^(?!(?:the|there|when|after|players?)\b)(?:\w+ )*?(?<!mini )%s$" % _KIND)
_WHERE_YOU = re.compile(r"^(?:(?:make|build|create|design|develop) )?(?:a|an) (?:\w+ )+?where (?:you|players?|everyone)\b")
_TITLED = re.compile(r"[:,\u2013\u2014-]\s*an? (?:[\w'-]+ ){0,4}%s\b" % _KIND)


def _plain(request):
    return " ".join(re.findall(r"[a-z0-9]+", (request or "").lower()))


def resolve(genre):
    """Canonical genre name for a genre or one of its aliases; raises RBF-ARG-001 otherwise."""
    g = (genre or "generic").strip().lower()
    g = _ALIASES.get(g, g)
    if g not in GENRES:
        raise ForgeError("RBF-ARG-001", "unknown genre %r" % genre,
                         hint="one of: %s" % ", ".join(GENRES))
    return g


def genre_of(request):
    """The genre a plain sentence names, else "generic". A genre name wins over an alias wherever it
    stands, and a word that is only a feature of the game picks nothing."""
    text = " ".join(re.findall(r"[a-z]+", (request or "").lower()))
    names = {g: g for g in GENRES if g not in ("generic", "round")}  # "around a round table" names no genre
    names.update(_PHRASES)
    aliases = {a.replace("-", " ").replace("_", " "): g for a, g in _ALIASES.items() if a not in _ARGUMENT_ONLY}
    for table in (names, aliases):
        found = [(m.start(), g) for word, g in table.items()
                 for m in [re.search(r"\b%s\b" % re.escape(word), text)] if m]
        if found:
            return min(found)[1]
    return "generic"


def read_genre(request):
    """(genre, how it was found) for a plain request."""
    genre = genre_of(request)
    return genre, "none matched" if genre == "generic" else "read from the request"


def reading(request):
    """"game", "feature" (one change to a game that exists) or "unclear", from the words of a request."""
    text = _LEAD_IN.sub("", _plain(request))
    asked_for = _CONNECTOR.split(text, maxsplit=1)[0].strip()
    if _TITLED.search((request or "").lower()):
        return "game"
    if _CHANGE.match(text) or _COMPLAINT.match(text) or _FAULT.search(text) or _OWN_GAME.search(text):
        return "feature"
    named = any(re.search(r"\b%s\b" % phrase, asked_for) for phrase in _PHRASES)
    genre_alone = text in GENRES or (text in _ALIASES and text not in _ARGUMENT_ONLY)
    if _WHOLE.match(asked_for) or _WHERE_YOU.match(text) or named or genre_alone:
        # "balance the game", "make the obstacle course harder": "the" may point at a game that exists.
        return "unclear" if re.search(r"\bthe\b", asked_for) else "game"
    return "feature" if _PART.search(asked_for) else "unclear"


def guides_for(request):
    """The specialist guides that cover what the request names, most matches first, with the words that
    picked each one, so a wrong match is visible."""
    text = _plain(request)
    found = []
    for guide, pattern in _GUIDE_PATTERNS:
        words = list(dict.fromkeys(pattern.findall(text)))
        if words:
            parts = guide.split("/") if "/" in guide else [guide, "SKILL.md"]
            found.append({"guide": guide, "for": words, "path": os.path.join(paths.skills_source_dir(), *parts)})
    return sorted(found, key=lambda g: -len(g["for"]))


def recipe_path(genre):
    return os.path.join(paths.templates_dir(), "genre", genre + ".md")


def recipe(genre):
    """The slice in templates/genre/<genre>.md, by section."""
    path = recipe_path(genre)
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise ForgeError("RBF-ARG-002", "cannot read the genre recipe %s: %s" % (path, exc),
                         hint="reinstall RobloxForge; templates/genre ships with it")
    sections = {title: body.strip() for title, body in re.findall(r"(?ms)^## ([^\n]+)\n(.*?)(?=^## |\Z)", text)}

    def items(title):
        return re.findall(r"(?m)^(?:-|\d+\.) (.+)$", sections[title])
    return {"core_loop": sections["Core loop"],
            "authority": dict(line.rsplit(": ", 1) for line in items("Who owns the truth")),
            "build_order": items("Build order"),
            "verification": items("Prove it"),
            "after_the_loop": sections["After the loop"]}


def vertical_slice(genre, premise, genre_source="named"):
    """The first slice of a whole game: the genre's recipe around this premise."""
    name = resolve(genre)
    slice_ = recipe(name)
    out = {"kind": "game", "genre": name, "genre_source": genre_source}
    if genre_source == "none matched":
        out["note"] = ("No genre recipe matched this request, so the loop and the build order are the generic shape: "
                       "write this game's own loop from the request. The recipes are starting points, not a list of "
                       "what can be built: %s." % ", ".join(g for g in GENRES if g != "generic"))
    out.update({
        "recipe": recipe_path(name),
        "premise": premise,
        "scope": premise,
        "rule": "The scope is the whole request. The loop and the build order are a first slice, not a fixed order: "
                "change them where the request asks for something else, prove the verification list in Studio, then "
                "keep going, system by system, until everything the scope names is in the game and played.",
        "design_gate": {
            "CORE_ACTION": premise,
            "FEEDBACK": "what does the player see/hear within 0.1s of acting?",
            "REWARD": "what grows?",
            "PROGRESSION": "what unlocks next?",
            "FAILURE_FRICTION": "what stops mindless repetition?",
            "REASON_TO_REPEAT": "why act again?",
            "note": "the first loop may leave the last three open; the finished game answers all of them",
        },
    })
    out.update(slice_)
    out["guides"] = guides_for(premise)
    out["anti_pattern"] = ("Two ways to fail: stacking systems on a loop nobody has played, and stopping at the "
                           "first loop when the request asked for more.")
    return out


def feature_plan(request):
    """One part of a game that exists: where to read, what to decide, what to prove. No loop, no genre."""
    guides = guides_for(request)
    note = "One change to a game that exists, so there is no game design here."
    if not guides:
        note += (" No specialist guide is listed for these words; the table under \"Where the knowledge is\" in %s "
                 "names all of them." % os.path.join(paths.skills_source_dir(), "roblox-game-development", "SKILL.md"))
    return {
        "kind": "feature",
        "scope": request,
        "note": note,
        "guides": guides,
        "find_first": "How the game does it today: rbforge audit <dir> lists every remote handler with its guards, the "
                      "saves and the tests. For a fault, reproduce it before changing code.",
        "decide": [
            "Which state changes, and which server module owns it?",
            "What does the client send? An intent the server checks, never a result or a price.",
            "Is it saved? Then what does a save from before this change load as?",
            "What does the player see on success and on a refusal, with a mouse, a finger and a gamepad?",
            "What ends or resets it: respawn, leaving, the end of a round, a server shutdown?",
        ],
        "verification": [
            "it works in a Play session through the player's own input",
            "a refused request changes nothing and says why",
            "one player's use does not change another player's state, unless it is meant to",
            "a rejoin shows the same state, if it is saved",
            "the checks and tests that passed before still pass",
            "console clean",
        ],
    }


def plan(request, genre=None, change=False):
    """The plan for a request: `genre` or `change` when the caller said which it is, else read from the words."""
    if not (request or "").strip():
        raise ForgeError("RBF-ARG-001", "plan needs a request: what the game is, or what to change in it",
                         hint='rbforge plan "a tower defense with gacha units"')
    if genre and change:
        raise ForgeError("RBF-ARG-001", "a genre plans a whole game and change plans one part of it",
                         hint='rbforge plan --change "add a leaderboard"')
    if genre:
        return vertical_slice(genre, request)
    if change:
        return feature_plan(request)
    kind = reading(request)
    genre, source = read_genre(request)
    as_game, as_change = 'rbforge plan %s "<request>"' % genre, 'rbforge plan --change "<request>"'
    if kind == "unclear":
        return {"kind": kind, "scope": request,
                "note": "These words do not say whether this is a whole game or one change to a game that exists. You "
                        "know which: ask again with that command (genres: %s)." % ", ".join(GENRES),
                "whole_game": as_game, "one_change": as_change, "guides": guides_for(request)}
    if kind == "feature":
        return dict(feature_plan(request), if_wrong="read as one change; for a whole game: " + as_game)
    return dict(vertical_slice(genre, request, source),
                if_wrong="read as a whole game; for one change to a game that exists: " + as_change)

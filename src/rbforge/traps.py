"""Engine-trap lint: Luau patterns that compile fine and still break a Roblox game.

Findings carry the file, line, why it bites, the fix, the reference that explains it, and the
evidence class behind the rule:

- `docs`  - the official engine reference says so (deprecations, non-scriptable properties, limits);
- `live`  - observed in a Studio session by this project's maintainers;
- `field` - reported once from a real project and not reproduced elsewhere. A lead, never a rule.

Heuristic: every finding is something to read, not a verdict.
"""
import os
import re

from . import luau_scope
from . import luau_text
from . import project as project_mod
from . import review as review_mod

REF = "skills/roblox-game-development/references/"

# id, pattern, scope (any|server|client|notclient), severity, evidence, why, fix, reference
_LINE_RULES = [
    ("T001", r"(?<![\w.:])wait\s*\(", "any", "low", "docs",
     "wait() is the legacy throttled scheduler", "use task.wait()", REF + "sharp-edges.md"),
    ("T002", r"(?<![\w.:])(spawn|delay)\s*\(", "any", "low", "docs",
     "spawn/delay are legacy and can be deferred unpredictably", "use task.spawn / task.delay",
     REF + "sharp-edges.md"),
    ("T005", r"\bLocalPlayer\b", "server", "high", "docs",
     "Players.LocalPlayer is nil on the server", "pass the player from the remote/PlayerAdded instead",
     REF + "architecture.md"),
    ("T006", r"RenderStepped|BindToRenderStep|\bPreRender\b", "server", "high", "docs",
     "RenderStepped/PreRender/BindToRenderStep run on the client only", "use RunService.Heartbeat on the server",
     REF + "architecture.md"),
    ("T007", r"Instance\.new\(\s*[\"'](Unreliable)?Remote(Event|Function)[\"']", "client", "high", "docs",
     "a remote created on the client never replicates to the server",
     "create remotes on the server (or in the place file)", REF + "security-networking.md"),
    ("T008", r"Instance\.new\(\s*[\"']Body(Velocity|Gyro|Position|AngularVelocity|Force|Thrust)[\"']",
     "any", "low", "docs", "legacy body movers are deprecated",
     "LinearVelocity / AlignPosition / AlignOrientation / VectorForce", REF + "sharp-edges.md"),
    ("T009", r"SetPrimaryPartCFrame", "any", "low", "docs",
     "SetPrimaryPartCFrame is deprecated and drifts", "model:PivotTo(cf)", REF + "sharp-edges.md"),
    ("T010", r"Instance\.new\(\s*[\"'][\w]+[\"']\s*,", "any", "low", "docs",
     "the parent argument parents before properties are set (extra replication and change events)",
     "set properties first, assign .Parent last", REF + "performance.md"),
    ("T012", r"GetPartBoundsIn(Box|Radius)|GetPartsInPart", "any", "info", "live",
     "spatial queries skip CanQuery = false parts (generated decor, screens)",
     "never use them alone to prove an area is clear; see the box-scan probe",
     REF + "sightlines-and-openings.md"),
    ("T017", r"Humanoid\w*:LoadAnimation|hum\w*:LoadAnimation", "any", "low", "docs",
     "Humanoid:LoadAnimation is deprecated",
     "load through the Animator (humanoid:FindFirstChildOfClass('Animator'))", REF + "animation.md"),
    ("T020", r"while\s+wait\s*\(", "any", "low", "docs",
     "while wait() do hides the loop condition and uses the legacy scheduler",
     "while cond do ... task.wait() end", REF + "sharp-edges.md"),
    ("T021", r"(?<![\w.:])tick\s*\(\s*\)", "any", "low", "docs",
     "tick() is deprecated and timezone-dependent",
     "os.clock() for durations, workspace:GetServerTimeNow() for shared time", REF + "sharp-edges.md"),
    ("T026", r":(connect|disconnect)\s*\(", "any", "low", "docs",
     "lower-case :connect/:disconnect are deprecated aliases", "use :Connect / :Disconnect",
     REF + "sharp-edges.md"),
    ("T027", r":InvokeClient\s*\(", "notclient", "high", "docs",
     "InvokeClient yields on a machine you do not control: a client that never answers hangs the thread, "
     "one that errors throws on the server", "send a RemoteEvent and let the client answer with another",
     REF + "security-networking.md"),
    ("T028", r"FindPartOnRay(WithIgnoreList|WithWhitelist)?\s*\(", "any", "low", "docs",
     "FindPartOnRay* are deprecated", "workspace:Raycast(origin, direction, RaycastParams)",
     REF + "sharp-edges.md"),
    ("T029", r":Remove\(\s*\)", "any", "low", "docs",
     "Instance:Remove() is deprecated and leaves connections alive", "use :Destroy()",
     REF + "sharp-edges.md"),
    ("T030", r"Lighting\.Technology\s*=(?!=)", "any", "medium", "docs",
     "Lighting.Technology is not scriptable; the assignment throws",
     "set it in Studio's Properties (or the Rojo project file); script LightingStyle instead",
     REF + "worldbuilding-lighting.md"),
    ("T031", r"(?<![\w.])(_G|shared)\.\w+\s*=(?!=)", "any", "low", "docs",
     "state in _G/shared depends on script start order and is invisible to the type checker",
     "export it from a ModuleScript and require it", REF + "architecture.md"),
    ("T034", r"\.Key(Down|Up)\s*:\s*Connect", "client", "low", "docs",
     "Mouse.KeyDown/KeyUp are deprecated and ignore chat focus",
     "UserInputService.InputBegan with the gameProcessed check, or the Input Action System",
     REF + "current-engine.md"),
    ("T035", r":LoadCharacter\s*\(", "notclient", "low", "docs",
     "Player:LoadCharacter is superseded", "player:LoadCharacterAsync()", REF + "current-engine.md"),
    ("T036", r"HttpService\s*:\s*(GetAsync|PostAsync|RequestAsync)|:(GetAsync|PostAsync|RequestAsync)\s*\(\s*[\"']https?:",
     "client", "high", "docs", "HttpService requests only work on the server",
     "ask the server through a remote; never ship a URL or key to the client", REF + "architecture.md"),
    ("T046", r"\b\w*[Aa]nalytics\w*\s*:\s*Fire(Event|CustomEvent|InGameEconomyEvent|PlayerProgressionEvent|LogEvent)\s*\(",
     "any", "low", "docs", "AnalyticsService Fire* methods are deprecated",
     "LogCustomEvent / LogEconomyEvent / LogProgressionEvent / LogFunnelStepEvent", REF + "current-engine.md"),
]
_LINE_RULES = [(i, re.compile(p), s, sev, ev, w, f, r) for i, p, s, sev, ev, w, f, r in _LINE_RULES]

# Methods of a data store, and of the other services behind the network. Each call can throw when its
# service is throttled or down. Where a method was renamed, the old and the current name are both here.
_DATA_METHODS = frozenset("""
    GetAsync SetAsync UpdateAsync IncrementAsync RemoveAsync BatchGetAsync GetSortedAsync ListKeysAsync
    ListVersionsAsync GetVersionAsync GetVersionAtTimeAsync RemoveVersionAsync ListDataStoresAsync
""".split())
_WEB_METHODS = frozenset("""
    UserOwnsGamePassAsync GetProductInfo GetProductInfoAsync PlayerOwnsAsset PlayerOwnsAssetAsync PlayerOwnsBundle
    PlayerOwnsBundleAsync GetDeveloperProductsAsync GetSubscriptionProductInfoAsync GetUserSubscriptionStatusAsync
    GetUserSubscriptionDetailsAsync GetUserSubscriptionPaymentHistoryAsync
    IsInGroup IsInGroupAsync GetRankInGroup GetRankInGroupAsync GetRoleInGroup GetRoleInGroupAsync
    GetRolesInGroupAsync GetGroupInfoAsync GetGroupsAsync
    IsFriendsWith IsFriendsWithAsync GetFriendsOnline GetFriendsOnlineAsync GetFriendsAsync
    AwardBadge AwardBadgeAsync UserHasBadge UserHasBadgeAsync CheckUserBadgesAsync GetBadgeInfoAsync
    GetUserThumbnailAsync GetNameFromUserIdAsync GetUserIdFromNameAsync GetUserInfosByUserIdsAsync
    GetHumanoidDescriptionFromUserId GetHumanoidDescriptionFromUserIdAsync GetHumanoidDescriptionFromOutfitId
    GetHumanoidDescriptionFromOutfitIdAsync CreateHumanoidModelFromUserId CreateHumanoidModelFromUserIdAsync
    GetCharacterAppearanceInfoAsync BanAsync UnbanAsync GetBanHistoryAsync
    TeleportAsync TeleportPartyAsync TeleportToPrivateServer ReserveServer ReserveServerAsync
    GetPlayerPlaceInstanceAsync
    FilterStringAsync FilterAndTranslateStringAsync GetNonChatStringForBroadcastAsync GetNonChatStringForUserAsync
    GetPolicyInfoForPlayerAsync GetCountryRegionForPlayerAsync CanSendGameInviteAsync
    PublishAsync SubscribeAsync RequestAsync PostAsync LoadAssetAsync AdvanceToNextPageAsync
    AddAsync ReadAsync GetRangeAsync GetSizeAsync ListItemsAsync
""".split())
_METHOD_CALL = re.compile(r":\s*(\w+)\s*\(")
# A variable that holds HttpService or a MemoryStore structure: they share GetAsync/SetAsync/... with data
# stores, but an entry there was never the player's saved data.
_NOT_A_STORE = re.compile(r"(?<![\w.])(\w+)\s*(?::[^=\n]*)?=(?!=)[^\n]*?"
                          r"(?:HttpService|:Get(?:Queue|SortedMap|HashMap)\s*\()")
_KEYED_METHODS = frozenset({"GetAsync", "SetAsync", "UpdateAsync", "IncrementAsync", "RemoveAsync"})
_NAME_READ = re.compile(r"(\w+)\s*\.\s*(?:Name|DisplayName)\b")
_PLAYER_WORDS = frozenset({"player", "plr", "ply", "p", "user", "client", "owner", "sender", "char", "character"})
_PLAYER_VAR = re.compile(r"\b(\w+)\s*:\s*Player\b|\bfor\s+\w+\s*,\s*(\w+)\s+in\b[^\n]*\bGetPlayers\s*\(")
_LOOP_EVENT = re.compile(r"(?:Heartbeat|Stepped|RenderStepped|PreRender|PreAnimation|PreSimulation|PostSimulation)"
                         r"\s*:\s*Connect(?:Parallel)?\s*\(|(BindToRenderStep)\s*\(")
_FIRE = re.compile(r":\s*(?:FireAllClients|FireClient|FireServer)\s*\(")
# Words of the variables that pace a per-frame function: a clock or an accumulator, the value sent last,
# a flag or a limiter.
_CLOCK_WORDS = frozenset({"elapsed", "accum", "accumulator", "accumulated", "acc", "timer", "clock", "next", "last",
                          "interval", "since", "cooldown"})
_LAST_WORDS = frozenset({"last", "prev", "previous", "old", "sent", "cached"})
_PACER_WORDS = frozenset({"throttle", "throttled", "limiter", "cooldown", "debounce", "due", "dirty", "changed"})
_CLOCK_CALL = re.compile(r"\bos\.(?:clock|time)\s*\(|(?<![\w.:])(?:time|tick)\s*\(|GetServerTimeNow\s*\(")
# UserInputService only: a GuiObject's InputBegan has no second argument, and InputEnded must run
# regardless (it releases a held action).
_INPUT_BEGAN = re.compile(r"\b(?:UserInputService|UIS|InputService|uis)\s*\.\s*InputBegan\s*:\s*Connect\s*\(")
_PRODUCT_PROMPT = re.compile(r"\bPromptProductPurchaseFinished\b(?:\s*:\s*(?:Connect|Once)\s*\()?")
# The event is found first and the remote is read backwards from it, in a bounded window: a lazy
# receiver token scanned from every position was quadratic, and one long string took minutes.
_SERVER_HANDLER = re.compile(r"\.\s*(?:OnServerEvent\s*:\s*(?:Connect|Once|ConnectParallel)\s*\(|"
                             r"(OnServerInvoke)\s*=(?!=)(?!\s*nil\b))")
_REMOTE = re.compile(r"([\w.:\[\]\"'()]{1,120})\s*(?:::\s*[\w.]+\s*\))?\s*$")
_REMOTE_WINDOW = 200
# A parameter that names a value (`price`, `totalDamage`), unless it ends as an identifier (`rewardId`).
_VALUE_WORDS = frozenset({"amount", "damage", "dmg", "reward", "coin", "cash", "money", "gem", "gold", "price", "cost",
                          "xp", "exp", "score", "point", "health", "hp"})
_IDENTIFIER_WORDS = frozenset({"id", "ids", "name", "type", "kind", "index", "key", "slot"})
_DEBUG_WORDS = frozenset({"test", "tests", "debug", "admin", "admins", "cheat", "cheats", "dev"})
_DEBUG_GUARD = re.compile(r"IsStudio\s*\(|CreatorId|GetRankInGroup|GetRoleInGroup|GetRolesInGroup|IsInGroup|"
                          r"\bis_?admin\w*\s*\(|table\.find\s*\(\s*[\w.]*(?:admin|allow|whitelist)|"
                          r"admin\w*\s*\[|allow\w*\s*\[|whitelist\w*\s*\[", re.I)
# A failed load has to end somewhere other than "use the defaults": a kick, a retry, an error, a flag.
_LOAD_FAILURE_HANDLED = re.compile(
    r":Kick\s*\(|\bnot\s+(ok|success|succeeded|loaded|okay)\b|\b(ok|success)\s*==\s*false|"
    r"\berror\s*\(|(?i:\bretr(y|ies)\b|load_?failed)|StartSessionAsync|\bProfileStore\b|\bProfileService\b")
_CHARACTER_READ = re.compile(r"\.Character\b(?!Added|Removing|AutoLoads|Appearance)")
# An attachment made without a parent argument; T045 then checks the order of its first writes.
# `:Fire(` on something named like an input action. A call that returns one (`Input.action(name)`) always
# counts; a bare variable (`jumpAction`) only in a file that uses the Input Action System, since
# BindableEvents are fired the same way.
_ACTION_FIRE = re.compile(r"\b\w*[Aa]ction\w*(\([^()]*\))?\s*:\s*Fire\s*\(")
# A lens moved by script: a direct write, or a tween whose goal holds CFrame.
_CAMERA_MOVE = re.compile(r"\b\w*[Cc]am(?:era)?\w*\s*\.\s*CFrame\s*=(?!=)|"
                          r":\s*Create\s*\(\s*[\w.]*[Cc]am(?:era)?\w*\s*,[^{}]*\{[^{}]*\bCFrame\s*=")
_ATTACH_NEW = re.compile(r"(?<![.\w])(\w+)\s*(?::\s*\w+\s*)?=\s*Instance\.new\(\s*[\"']Attachment[\"']\s*\)")


def _scope(rel):
    return project_mod.side(rel)


# Rules of that table that read a string literal (a class name, a URL). Every other rule is about a call or a
# name, so it runs on code with strings removed: `local s = "wait(1)"` is not a call.
_NEEDS_STRINGS = frozenset({"T007", "T008", "T010", "T036"})


def _is_definition(text, at):
    """True when the name at `at` is being declared (`function wait(`), not called."""
    return re.search(r"\bfunction\s+$", text[max(0, at - 20):at]) is not None


def _applies(rule_scope, scope):
    if rule_scope == "any":
        return True
    if rule_scope == "notclient":
        return scope != "client"
    return rule_scope == scope


def _service_calls(code, bare):
    """(method, is_data_store, offset, offset of its `(`) of each call that reaches a data store or a web
    service. `code` holds the strings that `bare` blanks, at the same offsets."""
    not_stores = set(_NOT_A_STORE.findall(code))
    memory_only = "MemoryStoreService" in code and "DataStore" not in code
    calls = []
    for m in _METHOD_CALL.finditer(bare):
        method = m.group(1)
        if method not in _DATA_METHODS and method not in _WEB_METHODS:
            continue
        owner = re.search(r"([\w.]*)$", bare[max(0, m.start() - 80):m.start()]).group(1)
        if re.search(r"\bfunction\s+$", bare[max(0, m.start() - len(owner) - 12):m.start() - len(owner)]):
            continue  # `function Cache:GetAsync(` declares a method
        table = r"\w+" if owner == "self" else re.escape(owner)
        if owner and re.search(r"\bfunction\s+%s[.:]%s\s*\(" % (table, method), bare):
            continue  # a call of that method: the engine call is inside it
        store = method in _DATA_METHODS and not memory_only and owner.split(".")[-1] not in not_stores \
            and not re.search(r"http", code[max(0, m.start() - 40):m.start()].rpartition("\n")[2], re.I)
        calls.append((method, store, m.start(), m.end() - 1))
    return calls


def _key_source(bare, funcs, expr, at):
    """The text a data store key is made of: the expression, the last value of a variable it names and
    what a key function of this file returns."""
    out = [expr]
    for m in re.finditer(r"([\w.:]+)\s*(\()?", expr):
        name = m.group(1)
        if m.group(2):
            i = funcs.find(name)
            if i is not None:
                out += re.findall(r"\breturn\b([^\n]*)", funcs.body(i))
        elif name.isidentifier():
            values = [v for v in re.finditer(r"(?<![\w.:])%s\s*(?::[^=\n]*)?=(?!=)([^\n]*)" % name, bare[:at])
                      if funcs.innermost(v.start()) is None or funcs.span(funcs.innermost(v.start()))[1] > at]
            out += [v.group(1) for v in values[-1:]]
    return "\n".join(out)


def _paced(funcs, i, fire):
    """True when the per-frame function `i` does not reach the Fire at `fire` on every frame: a comparison
    against a clock, an accumulator or the value sent last, or a queue that is empty most frames."""
    body, at = funcs.body(i), fire - funcs.span(i)[0]
    for kind, a, b in luau_text.blocks(body):
        if a >= at:
            continue
        if kind == "if" and (at < b or re.search(r"\breturn\b", body[a:b])):  # around the Fire, or a way out
            if at < b and re.search(r":\s*Disconnect\s*\(", body[a:b]):
                return True  # fires once, then the connection is gone
            tests = re.findall(r"(?:^|\belse)if\b(.*?)\bthen\b", body[a:min(b, at)], re.S)
        elif kind == "loop" and at < b:
            tests = re.findall(r"\bwhile\b((?:(?!\bdo\b).)*)$", body[:a], re.S)
        else:
            continue
        if any(_paces(test, body[:a], body) for test in tests):
            return True
    return False


def _paces(test, before, body):
    names = set(re.findall(r"[A-Za-z_]\w*", test))
    seen = {w for name in names for w in luau_scope.words(name)}
    if re.search(r"[<>]", test) and (
            seen & _CLOCK_WORDS or _CLOCK_CALL.search(test)
            or any(re.search(r"\b%s\s*(?:\+=|=\s*%s\s*\+)" % (n, n), before) for n in names)):
        return True
    if re.search(r"==|~=|FuzzyEq", test) and (seen & _LAST_WORDS or "%" in test):
        return True
    for queue in re.findall(r"(?:#\s*|\bnext\s*\(\s*)([\w.]+)\b(?!\s*[:(])", test):
        name = re.escape(queue)
        if re.search(r"(?<![\w.])%s\s*(?:\[[^\]\n]*\]\s*)?=(?!=)|table\.clear\s*\(\s*%s\b" % (name, name), body):
            return True
    return bool(seen & _PACER_WORDS)


def remote_handlers(code, bare, funcs):
    """(offset, remote, is_function, handler) of each server handler of a remote. `handler` is a function
    of `funcs`, or None when the code that runs is not in this file."""
    out = []
    for m in _SERVER_HANDLER.finditer(bare):
        remote = _REMOTE.search(code, max(0, m.start() - _REMOTE_WINDOW), m.start())
        if remote:
            out.append((remote.start(1), re.sub(r"\s+", "", remote.group(1)).lstrip("("), m.group(1) is not None,
                        funcs.handed(m.end())))
    return out


def _is_value(param):
    words = luau_scope.words(param)
    return bool(words) and words[-1] not in _IDENTIFIER_WORDS and any(
        w in _VALUE_WORDS or w.rstrip("s") in _VALUE_WORDS for w in words)


def _is_debug(remote):
    words = luau_scope.words(remote)
    return any(w in _DEBUG_WORDS and not (w == "dev" and words[n + 1:n + 2] in (["product"], ["products"]))
               for n, w in enumerate(words))


def scan_text(rel, text):
    findings = []
    scope = _scope(rel)
    # Comments blanked, strings kept, every offset that of the file: a rule about `Instance.new("SurfaceGui")`
    # needs the string, and a comment that names wait() is not a call.
    code = luau_text.masked(text, keep_strings=True)
    code_lines = code.split("\n")
    # The same text with strings blanked as well: rules about calls and names read this.
    bare = luau_text.masked(text)
    funcs = luau_scope.Scope(bare)

    def add(rule_id, sev, line_no, why, fix, ref, evidence="docs"):
        findings.append({"id": rule_id, "severity": sev, "file": rel, "line": line_no,
                         "why": why, "fix": fix, "ref": ref, "evidence": evidence})

    def line_of(pos):
        return code.count("\n", 0, pos) + 1

    for rid, rx, rscope, sev, ev, why, fix, ref in _LINE_RULES:
        if _applies(rscope, scope):
            where = code if rid in _NEEDS_STRINGS else bare
            for n in sorted({line_of(m.start()) for m in rx.finditer(where) if not _is_definition(where, m.start())}):
                add(rid, sev, n, why, fix, ref, ev)

    calls = _service_calls(code, bare)
    unguarded = {}  # line -> True when one of its calls is a data store's
    for _method, store, at, _opened in calls:
        if not funcs.guarded(at):
            unguarded[line_of(at)] = unguarded.get(line_of(at), False) or store
    for n, store in unguarded.items():
        if store:
            add("T011", "high", n, "DataStore calls throw on throttling and outages",
                "call it inside the function you hand to pcall (with retry/backoff), and handle failure "
                "without wiping data", REF + "persistence.md")
        else:
            add("T037", "medium", n, "this call reaches a Roblox web service and throws when it is slow or down",
                "wrap in pcall and decide what the player gets when it fails", REF + "persistence.md")
    players = {name for pair in _PLAYER_VAR.findall(bare) for name in pair if name}
    for method, store, at, opened in calls:
        if store and method in _KEYED_METHODS:
            args = luau_text.arguments(bare, opened)
            key = _key_source(bare, funcs, bare[args[0][0]:args[0][1]], at) if args else ""
            if any(name in players or _PLAYER_WORDS.intersection(luau_scope.words(name))
                   for name in _NAME_READ.findall(key)):
                add("T032", "high", line_of(at),
                    "a data store key built from a name: players rename, and the data is orphaned",
                    "key by player.UserId", REF + "persistence.md")

    # ---- file-level rules -------------------------------------------------------------------
    if re.search(r"Instance\.new\(\s*[\"']SurfaceGui[\"']", code) and "ClipsDescendants" not in code:
        n = next(i for i, l in enumerate(code_lines, 1) if "SurfaceGui" in l)
        add("T003", "medium", n,
            "SurfaceGui.ClipsDescendants defaults to false: oversized children paint in mid-air, one-sided",
            "set gui.ClipsDescendants = true", REF + "sightlines-and-openings.md", "live")
    if "SurfaceGui" in code:
        for n, cl in enumerate(code_lines, 1):
            if re.search(r"AlwaysOnTop\s*=\s*true", cl):
                add("T004", "info", n,
                    "an AlwaysOnTop SurfaceGui failed to render in one project's Studio captures",
                    "if yours does not show, try a depth-tested pane close to the camera; otherwise ignore",
                    REF + "sharp-edges.md", "field")
    for m in _LOOP_EVENT.finditer(bare):
        at = m.end()
        if m.group(1):  # BindToRenderStep(name, priority, function)
            args = luau_text.arguments(bare, m.end() - 1)
            at = args[2][0] if len(args) > 2 else None
        step = funcs.handed(at) if at is not None else None
        if step is not None and any(not _paced(funcs, step, fire.start())
                                    for fire in _FIRE.finditer(bare, *funcs.span(step))):
            add("T013", "medium", line_of(m.start()), "firing remotes every frame floods the network",
                "send on change, or on a fixed interval: 20-30 Hz over UnreliableRemoteEvent for aim and pose, "
                "slower for state", REF + "security-networking.md")
    # Viewmodel: a clone that still carries its character joints drags the player when it is anchored.
    if ":Clone()" in code and re.search(r"viewmodel", code, re.I) and "CurrentCamera" in code \
            and "JointInstance" not in code:
        n = next((i for i, l in enumerate(code_lines, 1) if ":Clone()" in l), 1)
        add("T022", "medium", n,
            "a cloned weapon keeps the welds that bind it to the hand; welded to an anchored viewmodel "
            "it flings the player",
            "destroy JointInstance/Constraint in the clone before welding it to the camera",
            REF + "animation.md", "live")
    m = re.search(r'GetAttribute\(\s*[\"\']Debug', code)
    if m and "IsStudio()" not in code:
        add("T024", "medium", line_of(m.start()),
            "a Debug* attribute read without an IsStudio guard is a switch any client can flip in a shipped build",
            "gate it: RunService:IsStudio() and player:GetAttribute(...)", REF + "live-iteration.md", "live")
    m = re.search(r"LocalTransparencyModifier\s*=\s*(saved|prev|original|value)\b", code)
    if m:
        add("T023", "medium", line_of(m.start()),
            "the engine also owns the local head's LocalTransparencyModifier; restoring a saved value "
            "leaves the head invisible",
            "restore hidden parts to 0 explicitly and never touch HumanoidRootPart", REF + "animation.md", "live")
    m = re.search(r"ImageTransparency\s*=\s*1\b", code)
    if m and "IsLoaded" in code:
        add("T014", "low", line_of(m.start()), "an ImageLabel at ImageTransparency = 1 never reports IsLoaded",
            "start the fade at 0.99 or check ContentProvider:GetAssetFetchStatus",
            REF + "live-iteration.md", "live")

    # Data safety. A load that fails and a player who is new must not look the same: the default
    # profile then gets saved over the real one on the way out. This is how games wipe inventories.
    # Only a caught failure can pass for a new player; an uncaught one throws, and T011 reports it.
    read = next((at for method, store, at, _o in calls if store and method == "GetAsync" and funcs.guarded(at)), None)
    writes = any(store and method in ("SetAsync", "UpdateAsync") for method, store, _at, _o in calls)
    if read is not None and scope != "client" and writes and not _LOAD_FAILURE_HANDLED.search(code):
        add("T038", "high", line_of(read),
            "a failed data store read is indistinguishable from a new player here: the default profile "
            "is used, then saved over the real data",
            "keep a per-player 'loaded' flag: on a failed read retry, then kick, and never save a "
            "profile that did not load", REF + "persistence.md")
    m = re.search(r"PlayerRemoving", code)
    if m and scope != "client" and writes and "BindToClose" not in code:
        add("T039", "medium", line_of(m.start()),
            "saves on PlayerRemoving only: on shutdown the server exits before those saves finish",
            "game:BindToClose(function() save every remaining player, then return end)",
            REF + "persistence.md")

    # Lifecycle: the handler has to cover what already exists when the script starts.
    m = re.search(r"PlayerAdded\s*:\s*Connect", code)
    if m and scope != "client" and "GetPlayers()" not in code:
        add("T040", "medium", line_of(m.start()),
            "PlayerAdded alone misses players who joined before this script ran (always the case in a "
            "Studio play test with a slow start)",
            "after connecting, loop Players:GetPlayers() and call the same handler", REF + "architecture.md")
    m = re.search(r"CharacterAdded\s*:\s*Connect", code)
    if m and not _CHARACTER_READ.search(code):
        add("T041", "low", line_of(m.start()),
            "CharacterAdded alone misses a character that already exists",
            "if player.Character then onCharacter(player.Character) end, next to the Connect",
            REF + "architecture.md")

    # Input: the second argument says the UI or chat already consumed the event.
    if scope != "server":
        for m in _INPUT_BEGAN.finditer(bare):
            handler = funcs.handed(m.end())
            if handler is None or len(funcs.params(handler)) != 1 or funcs.params(handler) == ["..."]:
                continue
            add("T042", "medium", line_of(m.start()),
                "the handler ignores gameProcessedEvent, so typing in chat or clicking a button fires "
                "the game action too",
                "function(input, gameProcessed) if gameProcessed then return end ...",
                REF + "ui-mobile.md")

    # Remotes. A client may show or hide its own purchase dialog; sending the outcome on is the trap.
    for m in _PRODUCT_PROMPT.finditer(bare):
        if scope == "client":
            handler = funcs.handed(m.end()) if m.group().endswith("(") else None
            if handler is None or not re.search(r":\s*(?:FireServer|InvokeServer)\s*\(", funcs.body(handler)):
                continue
        add("T033", "high", line_of(m.start()),
            "PromptProductPurchaseFinished says that a prompt closed, not that a purchase went through: it "
            "also fires when the player cancels or the purchase fails, so granting from it gives items away",
            "grant only inside MarketplaceService.ProcessReceipt, idempotently, and return PurchaseGranted",
            "skills/roblox-monetization/SKILL.md")
    debug_guarded = _DEBUG_GUARD.search(code) is not None
    for at, remote, _is_function, handler in remote_handlers(code, bare, funcs):
        named = [p for p in funcs.params(handler)[1:] if _is_value(p)] if handler is not None else []
        if named:
            add("T043", "medium", line_of(at),
                "the client supplies %s: an exploiter sends any number" % ", ".join(named),
                "send the intent (which item, which target); look the value up or compute it on the server",
                REF + "security-networking.md")
        if _is_debug(remote) and not debug_guarded:
            add("T044", "high", line_of(at),
                "%s is a test/debug remote any client can fire in a published game" % remote[-60:],
                "guard the handler (RunService:IsStudio() or a creator/group check) or delete the remote",
                REF + "security-networking.md")

    uses_input_actions = re.search(r"\bInput(Action|Context|Binding)\b", code) is not None
    for m in _ACTION_FIRE.finditer(code):
        if m.group(1) or uses_input_actions:
            add("T046", "low", line_of(m.start()),
                "InputAction:Fire is deprecated",
                "add an InputBinding with Type = Enum.InputBindingType.Scriptable and call binding:Fire(state)",
                REF + "current-engine.md")

    # Camera: the engine stops updating Focus once the type is Scriptable, and lights far from it go out.
    if scope != "server" and re.search(r"CameraType\s*\.\s*Scriptable", code) \
            and not re.search(r"\.\s*Focus\s*=(?!=)|[{,]\s*Focus\s*=(?!\s*(?:true|false)\b)", bare):
        m = _CAMERA_MOVE.search(code)
        if m:
            add("T047", "low", line_of(m.start()),
                "a Scriptable camera is moved but Camera.Focus is not: the engine leaves Focus where it was, "
                "and point lights far from it may not render",
                "set camera.Focus = CFrame.new(<what the shot looks at>) wherever camera.CFrame is set",
                REF + "sharp-edges.md")

    # Placement: world coordinates written to an unparented attachment are stored as its local offset.
    for m in _ATTACH_NEW.finditer(code):
        name = re.escape(m.group(1))
        rest = code[m.end():m.end() + 3000]
        again = re.search(r"(?<![.\w])%s\s*=\s*(?!=)" % name, rest)
        if again:
            rest = rest[:again.start()]  # the name is reassigned: later writes are another attachment
        world = re.search(r"(?<![.\w])%s\.World(CFrame|Position|Axis|SecondaryAxis)\s*=(?!=)" % name, rest)
        parent = re.search(r"(?<![.\w])%s\.Parent\s*=(?!=)" % name, rest)
        if world and (not parent or world.start() < parent.start()):
            add("T045", "medium", line_of(m.end() + world.start()),
                "%s.World%s is set before the attachment has a parent: the value is kept as a local "
                "offset, so once parented it lands that far from its part" % (m.group(1), world.group(1)),
                "set .Parent first, then World*, or set .CFrame in the part's own space",
                REF + "sharp-edges.md", "live")
    return findings


# Every rule id with its evidence class: the docs and the tests read this, so a rule cannot be added
# without saying what stands behind it.
def catalog():
    out = {rid: ev for rid, _rx, _s, _sev, ev, _w, _f, _r in _LINE_RULES}
    out.update({"T003": "live", "T004": "field", "T011": "docs", "T013": "docs", "T014": "live",
                "T022": "live", "T023": "live", "T024": "live", "T032": "docs", "T033": "docs",
                "T037": "docs", "T038": "docs",
                "T039": "docs", "T040": "docs", "T041": "docs", "T042": "docs", "T043": "docs",
                "T044": "docs", "T045": "live", "T046": "docs", "T047": "docs"})
    return dict(sorted(out.items()))


def review(path="."):
    sources, root = review_mod._collect_sources(path, include_snapshots=True)
    kept, skipped = project_mod.shipped_sources(root, [full for _rel, full in sources])
    keep = set(kept)
    findings = []
    for rel, full in sources:
        if full in keep:
            findings.extend(scan_text(rel, review_mod._read((rel, full))[1]))
    rank = {"high": 0, "medium": 1, "low": 2, "info": 3}
    findings.sort(key=lambda f: (rank[f["severity"]], f["file"], f["line"]))
    by_id = {}
    for f in findings:
        by_id[f["id"]] = by_id.get(f["id"], 0) + 1
    return {
        "scope": os.path.abspath(path),
        "files_scanned": len(kept),
        "files_skipped": len(skipped),
        "counts": by_id,
        "findings": findings[:80],
        "limits": ["regex heuristics - read each hit; scope (server/client) comes from file names and folders",
                   "evidence: docs = official reference, live = observed in Studio, field = one project report"],
    }

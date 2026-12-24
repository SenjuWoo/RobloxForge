# Checks for how the offline gate judges code: the trap lint, the reviews, the audit's ranking and what
# `check` calls a defect. Each rule has a matrix of correct and defective snippets, because a lint that cries
# wolf is ignored as surely as one that misses. Runs inside tests/run_tests.py's namespace.


def _lint_write(root, files):
    for rel, text in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def _lint_matrix(rule, bad, good, rel="src/server/Sample.luau"):
    """`rule` (or one of a tuple) fires on every snippet of `bad` and on none of `good`."""
    rules = (rule,) if isinstance(rule, str) else rule
    missed = [name for name, text in bad.items() if not _trap_ids(rel, text).intersection(rules)]
    false = [name for name, text in good.items() if _trap_ids(rel, text).intersection(rules)]
    assert not missed and not false, "%s missed %r and fired on correct %r" % (rules, missed, false)


def _lint_checks(root, rung="structure", **kwargs):
    from rbforge import check as check_mod
    return {c["id"]: c for c in getattr(check_mod, "rung_" + rung)(root, **kwargs)["checks"]}


_STORE = 'local store = game:GetService("DataStoreService"):GetDataStore("Data")\n'


@check("luau_text: a block ends at its own end - strings, if-expressions and generic types before an `if`")
def _():
    from rbforge import luau_scope, luau_text
    cases = {
        "a string before the if": 'f(function()\n\tlocal key = "a"\n\tif x then\n\t\ty()\n\tend\n\tlast()\nend)\n',
        "a string compared in the if": 'f(function()\n\tif t ~= "s" then\n\t\ty()\n\tend\n\tlast()\nend)\n',
        "nested if-expressions": "f(function()\n\tlocal a = if x then if y then 1 else 2 else 3\n\tlast()\nend)\n",
        "a generic type before the if": "f(function()\n\tlocal m: Map<K, V>\n\tif x then\n\tend\n\tlast()\nend)\n",
        "a function in a while header": "f(function()\n\twhile (function() return x end)() do\n\tend\n\tlast()\nend)\n",
        "repeat": "f(function()\n\trepeat\n\t\ty()\n\tuntil x\n\tlast()\nend)\n",
    }
    for name, text in cases.items():
        bare = luau_text.masked(text)
        body = text[2:luau_text.block_end(bare, 2)]
        assert body.endswith("last()\nend"), (name, body)
    bare = luau_text.masked('local s = "wait(1)" -- [[ no\nlocal t = [[\nx\n]]\n')
    assert "wait" not in bare and bare.count("\n") == 4 and "no" not in bare, bare
    kept = luau_text.masked('f("a") -- b\n', keep_strings=True)
    assert kept == 'f("a")     \n', repr(kept)
    scope = luau_scope.Scope("function M.go<T>(a: Map<string, number>, b: (x: T, y: T) -> (), ...) end")
    assert scope.params(0) == ["a", "b", "..."], scope.params(0)


@check("traps: T011/T037 judge what runs inside the guard - retry helpers and promises count, an argument does not")
def _():
    good = {
        "a pcall": "local ok, v = pcall(function()\n\treturn store:GetAsync(key)\nend)\n",
        "an xpcall": "local ok, v = xpcall(function()\n\treturn store:GetAsync(key)\nend, warn)\n",
        "a required retry module": "local ok, v = Retry.run(4, function()\n\treturn store:GetAsync(key)\nend)\n",
        "withRetries": 'withRetries("load", function()\n\tstore:UpdateAsync(key, f)\nend)\n',
        "Promise.try": "Promise.try(function()\n\treturn store:GetAsync(key)\nend)\n",
        "Promise.new": "Promise.new(function(resolve)\n\tresolve(store:GetAsync(key))\nend)\n",
        "a promise step": "load():andThen(function(key)\n\treturn store:GetAsync(key)\nend)\n",
        "a loop inside the pcall": "pcall(function()\n\tfor _, k in keys do\n\t\tif k then\n\t\t\tstore:GetAsync(k)\n"
                                   "\t\tend\n\tend\nend)\n",
        "a function passed by name": "local function read()\n\treturn store:GetAsync(key)\nend\n"
                                     "local ok, v = pcall(read)\n",
        "a method passed by name": "function M.read(key)\n\treturn store:GetAsync(key)\nend\npcall(M.read, 1)\n",
        "a function called inside the pcall": "local function read(k)\n\treturn store:GetAsync(k)\nend\n"
                                              "local ok, v = pcall(function()\n\treturn read(key)\nend)\n",
        "a helper of this file that pcalls": "local function run(fn)\n\tfor _ = 1, 3 do\n\t\tif pcall(fn) then\n"
                                             "\t\t\treturn\n\t\tend\n\tend\nend\n"
                                             "run(function()\n\tstore:SetAsync(key, 1)\nend)\n",
        "a declared test double": "function store:GetAsync(key)\n\treturn data[key]\nend\n",
        "pcall with the method itself": "local ok, v = pcall(store.GetAsync, store, key)\n",
    }
    bad = {
        "no guard": "local v = store:GetAsync(key)\n",
        "read before pcall is entered": "local ok, v = pcall(store:GetAsync(key))\n",
        "an argument of a try-named call": "tryGrant(player, store:GetAsync(id))\n",
        "an argument of a safe-named call": "safeSet(profile, store:GetAsync(key))\n",
        "after the pcall closed": "pcall(function()\n\tprint(1)\nend)\nstore:SetAsync(key, 1)\n",
        "a new thread inside the pcall": "pcall(function()\n\ttask.spawn(function()\n\t\tstore:SetAsync(key, 1)\n"
                                         "\tend)\nend)\n",
        "a handler": "Players.PlayerAdded:Connect(function(p)\n\tdata[p] = store:GetAsync(p.UserId)\nend)\n",
        "a named function also called bare": "local function read()\n\treturn store:GetAsync(key)\nend\n"
                                             "pcall(read)\nread()\n",
        "a named function handed to a handler": "local function read(p)\n\treturn store:GetAsync(p.UserId)\nend\n"
                                               "Players.PlayerAdded:Connect(read)\n",
        "a retry helper that catches nothing": "local function retry(fn)\n\tfor _ = 1, 3 do\n\t\tfn()\n\tend\nend\n"
                                               "retry(function()\n\tstore:SetAsync(key, 1)\nend)\n",
        "pages of an ordered store": "local pages = ordered:GetSortedAsync(false, 10)\n",
        "versions": "local pages = store:ListVersionsAsync(key)\n",
    }
    _lint_matrix("T011", {k: _STORE + v for k, v in bad.items()}, {k: _STORE + v for k, v in good.items()})

    calls = ["MarketplaceService:GetProductInfoAsync(id)", "MarketplaceService:GetProductInfo(id)",
             "player:IsInGroupAsync(1)", "player:GetRankInGroupAsync(1)", "BadgeService:AwardBadgeAsync(1, 2)",
             "BadgeService:UserHasBadgeAsync(1, 2)", "PolicyService:GetPolicyInfoForPlayerAsync(player)",
             "GroupService:GetRolesInGroupAsync(1, 2)", "TeleportService:ReserveServerAsync(1)",
             "MarketplaceService:GetUserSubscriptionStatusAsync(player, s)", "MessagingService:SubscribeAsync(t, f)",
             "HttpService:RequestAsync({})", "HttpService:GetAsync(url)", "Players:BanAsync({})",
             'MemoryStoreService:GetQueue("q"):ReadAsync(10)', "result:GetNonChatStringForBroadcastAsync()"]
    _lint_matrix("T037", {c: "local v = %s\n" % c for c in calls},
                 {c: "local ok, v = pcall(function()\n\treturn %s\nend)\n" % c for c in calls})
    # HttpService and MemoryStore share method names with data stores; losing an entry there loses no save.
    other = {
        "http": 'local web = game:GetService("HttpService")\nlocal v = web:GetAsync(url)\n',
        "a hash map": 'local map = MemoryStoreService:GetHashMap("m")\nmap:SetAsync(key, 1, 60)\n' + _STORE,
        "a file with memory stores only": 'local M = game:GetService("MemoryStoreService")\n'
                                          "bucket(id):UpdateAsync(k, f, 60)\n",
    }
    _lint_matrix("T037", other, {})
    _lint_matrix(("T011", "T032", "T038"), {}, other)


@check("traps: T032 looks at the key only, and follows it into a variable or a key function")
def _():
    _lint_matrix("T032", {
        "the name itself": "store:GetAsync(player.Name)\n",
        "a prefix": 'store:SetAsync("Player_" .. player.Name, data)\n',
        "an interpolated key": "store:SetAsync(`Player_{plr.Name}`, data)\n",
        "the display name": "store:SetAsync(player.DisplayName, data)\n",
        "a variable": 'local key = "P_" .. player.Name\nlocal v = store:GetAsync(key)\n',
        "a key function": 'local function keyFor(p)\n\treturn "P_" .. p.Name\nend\n'
                          "store:UpdateAsync(keyFor(player), f)\n",
        "a loop over the players": "for _, v in Players:GetPlayers() do\n\tstore:SetAsync(v.Name, data[v])\nend\n",
        "a multi-line call": "store:SetAsync(\n\tplayer.Name,\n\tdata\n)\n",
    }, {
        "the user id": "store:SetAsync(tostring(player.UserId), data)\n",
        "a name inside the saved value": "store:SetAsync(key, { seen = player.Name })\n",
        "a name in the change function": "store:UpdateAsync(key, function(old)\n\told.name = player.Name\n"
                                         "\treturn old\nend)\n",
        "a catalogue entry": "store:GetAsync(product.Name)\n",
        "a variable set to the id later": "local key = player.Name\nprint(key)\nkey = tostring(player.UserId)\n"
                                          "store:GetAsync(key)\n",
    })


@check("traps: T038 needs a caught failure - an uncaught read throws and saves nothing")
def _():
    save = "pcall(function()\n\tstore:SetAsync(key, profile)\nend)\n"
    _lint_matrix("T038", {
        "a caught failure falls through": "local ok, profile = pcall(function()\n\treturn store:GetAsync(key)\nend)\n"
                                          "profile = profile or {}\n" + save,
    }, {
        "an adapter that lets the error out": "function M.get(key)\n\treturn store:GetAsync(key)\nend\n" + save,
        "a kick": "local ok, profile = pcall(function()\n\treturn store:GetAsync(key)\nend)\n"
                  "if not ok then\n\tplayer:Kick()\nend\n" + save,
    })


@check("traps: T013 reads the connected function only, and an interval, a change or a queue is not every frame")
def _():
    def beat(body, event="RunService.Heartbeat:Connect("):
        return "%sfunction(dt)\n%send)\n" % (event, body)
    send = "\tAim:FireServer(aim)\n"
    good = {
        "an accumulator": "local t = 0\n" + beat("\tt += dt\n\tif t < 0.05 then\n\t\treturn\n\tend\n\tt = 0\n" + send),
        "an accumulator that wraps the call": "local acc = 0\n" + beat("\tacc += dt\n\tif acc >= 1 / RATE then\n"
                                                                      "\t\tacc = 0\n" + send + "\tend\n"),
        "a while over an accumulator": beat("\tpending += dt\n\twhile pending >= STEP do\n\t\tpending -= STEP\n"
                                            + send + "\tend\n"),
        "a clock": beat("\tif os.clock() - sentAt < 0.05 then\n\t\treturn\n\tend\n\tsentAt = os.clock()\n" + send),
        "a frame count": beat("\tframe += 1\n\tif frame % 3 == 0 then\n" + send + "\tend\n"),
        "a change": beat("\tif state ~= lastState then\n\t\tlastState = state\n" + send + "\tend\n"),
        "a dirty flag": beat("\tif not dirty then\n\t\treturn\n\tend\n\tdirty = false\n" + send),
        "an emptied queue": beat("\tif #queue == 0 then\n\t\treturn\n\tend\n\tlocal batch = queue\n\tqueue = {}\n"
                                 "\tHits:FireAllClients(batch)\n"),
        "a one-shot": beat("\tif ready() then\n\t\tconn:Disconnect()\n" + send + "\tend\n"),
        "an unrelated handler below": beat("\ttotal += dt\n")
                                      + "Ask.OnServerEvent:Connect(function(player)\n"
                                        "\tAsk:FireClient(player, total)\nend)\n",
        "a named step with an interval": "local function step(dt)\n\telapsed += dt\n\tif elapsed < 0.1 then\n"
                                         "\t\treturn\n\tend\n" + send + "end\nRunService.Heartbeat:Connect(step)\n",
    }
    bad = {
        "every frame": beat(send),
        "an accumulator nobody compares": beat("\tangle += dt * 2\n\tAim:FireServer(angle)\n"),
        "a comparison that does not gate the call": beat("\tt += dt\n\tif t > 1 then\n\t\tt = 0\n\tend\n" + send),
        "a condition that stays true": beat("\tif aiming then\n" + send + "\tend\n"),
        "a list that is never emptied": beat("\tif #targets == 0 then\n\t\treturn\n\tend\n" + send),
        "a named step": "local function step()\n" + send + "end\nRunService.PreRender:Connect(step)\n",
        "BindToRenderStep": 'RunService:BindToRenderStep("aim", 200, function(dt)\n' + send + "end)\n",
        "the call far down the function": beat("\tlocal x = 1\n" * 60 + send),
    }
    _lint_matrix("T013", bad, good, rel="src/client/Aim.client.luau")
    # The guides' own sending samples follow the rule they are linted for.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "skills", "roblox-networking", "references", "patterns.md"), encoding="utf-8") as fh:
        for line, code in _luau_blocks(fh.read()):
            assert "T013" not in _trap_ids("src/client/Sample.luau", code), "patterns.md:%d" % line


@check("traps: PreRender on the server is T006 like the event it replaces")
def _():
    assert "T006" in _trap_ids("a.server.luau", "RunService.PreRender:Connect(step)\n")
    assert "T006" not in _trap_ids("a.client.luau", "RunService.PreRender:Connect(step)\n")


@check("traps: T043 sees named handlers, Once and OnServerInvoke, and reads parameter words, not prefixes")
def _():
    onbuy = "local function onBuy(player: Player, itemId: string, price: number)\n\tdata.Coins -= price\nend\n"
    _lint_matrix("T043", {
        "an inline handler": "Buy.OnServerEvent:Connect(function(player, itemId, price)\nend)\n",
        "a named handler": onbuy + "Buy.OnServerEvent:Connect(onBuy)\n",
        "a named handler, once": onbuy + "Buy.OnServerEvent:Once(onBuy)\n",
        "a method": "function Shop.onBuy(player, price)\nend\nBuy.OnServerEvent:Connect(Shop.onBuy)\n",
        "OnServerInvoke": "BuyNow.OnServerInvoke = function(player, itemId, price)\nend\n",
        "OnServerInvoke by name": onbuy + "BuyNow.OnServerInvoke = onBuy\n",
        "behind a wrapper": "Buy.OnServerEvent:Connect(limited(function(player, damage)\nend))\n",
        "a value word at the end": "Hit.OnServerEvent:Connect(function(player, target, totalDamage)\nend)\n",
    }, {
        "an intent": "Buy.OnServerEvent:Connect(function(player, itemId)\nend)\n",
        "an identifier of a reward": "Claim.OnServerEvent:Connect(function(player, rewardId, damageType)\nend)\n",
        "words that only start alike": "Set.OnServerEvent:Connect(function(player, expected, costume, explosion)\n"
                                       "end)\n",
        "the client side": "Buy.OnClientEvent:Connect(function(price)\nend)\n",
        "a cleared callback": "BuyNow.OnServerInvoke = nil\n",
    })


@check("traps: T044 matches whole words of the remote's path, and an admin check is a guard")
def _():
    on = ".OnServerEvent:Connect(function(player, cmd)\n\trun(player, cmd)\nend)\n"
    _lint_matrix("T044", {
        "Debug": "Remotes.DebugGive" + on, "dev": "Remotes.devSkip" + on, "Test": "TestRemote" + on,
        "a folder": "Remotes.Admin.Kick" + on, "by string": 'Net.event("DebugGive")' + on,
        "an invoke": "Remotes.CheatMenu.OnServerInvoke = function(player)\nend\n",
    }, {
        "Device": "Remotes.DeviceInfo" + on, "DevProduct": "Remotes.DevProductPrompt" + on,
        "Latest": "Remotes.LatestScore" + on, "Contest": "Remotes.ContestEntry" + on,
        "isAdmin": "if not isAdmin(player) then return end\nRemotes.AdminKick" + on,
        "an id list": "if not table.find(ADMIN_IDS, player.UserId) then return end\nRemotes.AdminKick" + on,
    })


@check("traps: T033 on a client needs the outcome to reach the server; T042 finds a named handler")
def _():
    prompt = "MarketplaceService.PromptProductPurchaseFinished:Connect(function(userId, productId, bought)\n%s\nend)\n"
    _lint_matrix("T033", {"a client that reports the purchase": prompt % "\tGrant:FireServer(productId)"},
                 {"a client that closes its spinner": prompt % "\tspinner.Visible = false"}, rel="src/client/Shop.luau")
    _lint_matrix("T033", {"a server that grants": prompt % "\tgive(userId, productId)"}, {})
    _lint_matrix("T042", {
        "a named handler": "local function onInput(input: InputObject)\n\tjump()\nend\n"
                           "UserInputService.InputBegan:Connect(onInput)\n",
    }, {
        "a named handler that asks": "local function onInput(input, processed)\n\tif processed then return end\nend\n"
                                     "UserInputService.InputBegan:Connect(onInput)\n",
        "a handler from another module": "UserInputService.InputBegan:Connect(Input.onBegan)\n",
    }, rel="src/client/Input.luau")


@check("traps: no Luau sample in the guides, probes, kits or starter raises a high-severity trap")
def _():
    from rbforge import traps
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    found = []
    for top in ("skills", "templates"):
        for base, _dirs, files in os.walk(os.path.join(root, top)):
            for name in files:
                full = os.path.join(base, name)
                rel = os.path.relpath(full, os.path.join(root, top)).replace("\\", "/")
                if name.endswith(".md"):
                    with open(full, encoding="utf-8") as fh:
                        blocks = list(_luau_blocks(fh.read()))
                elif name.endswith(".luau"):
                    with open(full, encoding="utf-8") as fh:
                        blocks = [(0, fh.read())]
                else:
                    continue
                for line, code in blocks:
                    client = any(w in code for w in ("LocalPlayer", "UserInputService", "CurrentCamera"))
                    as_file = rel if name.endswith(".luau") else "Sample.%s.luau" % ("client" if client else "server")
                    found += [(rel, f["id"], line + f["line"]) for f in traps.scan_text(as_file, code)
                              if f["severity"] == "high"]
    assert not found, found


@check("review: a HUD that draws a balance writes nothing; a client that sets it does")
def _():
    from rbforge import luau_text, project, review

    def writes(text):
        return [what for what, _line in review.client_writes(luau_text.masked(text, keep_strings=True))]
    good = {
        "a comment": "-- leaderstats are written by the server only; coins.Value = 5\n",
        "a theme": 'local Theme = { CoinIcon = "rbxassetid://1", CashColor = green }\n',
        "React props": "return e(Counter, { cash = props.cash, coins = 5 })\n",
        "the HUD's own field": "self.moneyCounter = state.coins\nself.Health = state.health\ncoins += 5\n",
        "a read": 'local stats = player:WaitForChild("leaderstats")\nlabel.Text = stats.Coins.Value\n',
        "a comparison": "if stats.Coins.Value == 5 and humanoid.Health == 0 then end\n",
        "a viewmodel": "viewmodel:PivotTo(CFrame.new(0, 0, -1))\n",
        "a counter tween": 'local coinsShown = Instance.new("NumberValue")\ncoinsShown.Value = old\n',
        "a method of that name": "function Boss:TakeDamage(amount)\nend\n",
    }
    for name, text in good.items():
        assert writes(text) == [], (name, writes(text))
    bad = {
        "health": "humanoid.Health = 0\n",
        "health by a found humanoid": 'char:FindFirstChildOfClass("Humanoid").Health -= 10\n',
        "health by a short name": 'local h = char:WaitForChild("Humanoid")\nh.Health = 0\n',
        "damage": "target:TakeDamage(50)\n",
        "a leaderstat by path": "player.leaderstats.Wins.Value += 1\n",
        "a leaderstat by variable": 'local stats = player:WaitForChild("leaderstats")\nlocal w = stats.Wins\n'
                                    "w.Value = 9\n",
        "currency": "coins.Value += 100\n",
        "an attribute": 'player:SetAttribute("Coins", 999)\n',
        "leaderstats made on the client": 'folder.Name = "leaderstats"\n',
    }
    for name, text in bad.items():
        assert len(writes(text)) == 1, (name, writes(text))
    with tempdir() as root:
        _lint_write(root, {"src/client/Hud.luau": "\n".join(good.values()), "src/client/Cheat.luau": bad["health"]})
        high = {(f["file"], f["line"]) for f in review.security(root)["findings"] if f["severity"] == "high"}
        assert high == {("src/client/Cheat.luau", 1)}, high
        assert {h["file"] for h in project.analyze(root)["hazards"]} == {"src/client/Cheat.luau"}


@check("review: a loop that ends or yields is no hang, and one that only looks like it is")
def _():
    from rbforge import review

    def verdict(body, more=""):
        with tempdir() as root:
            _lint_write(root, {"src/A.server.luau": more + "while true do\n%s\nend\n" % body})
            return [f["severity"] for f in review.architecture(root)["findings"] if "hang risk" in f["why"]]
    for name, args in {
        "a return": ("\tif roll < w then\n\t\treturn item\n\tend\n\troll -= w",),
        "a break": ("\tlocal at = s:find(sep, i)\n\tif not at then\n\t\tbreak\n\tend\n\ti = at + 1",),
        "an async poll": ("\tlocal items = queue:ReadAsync(50, false, 30)",),
        "an awaited promise": ("\tfetch():await()",),
        "a function of this file that waits": ("\tpause()", "local function pause()\n\ttask.wait(1)\nend\n"),
    }.items():
        assert verdict(*args) == [], name
    for name, args in {
        "nothing": ("\tcount += 1",),
        "a return in a function it makes": ("\tlist[#list + 1] = function()\n\t\treturn 1\n\tend",),
        "a break of an inner loop": ("\tfor _, x in list do\n\t\tif x then\n\t\t\tbreak\n\t\tend\n\tend",),
        "a wait on another thread": ("\ttask.spawn(function()\n\t\ttask.wait(1)\n\tend)",),
    }.items():
        assert verdict(*args) == ["high"], (name, verdict(*args))
    assert verdict("\tRounds.play()") == ["medium"], "another module may yield: that is a question, not a hang"
    with tempdir() as root:  # the server reads its own DataModel: nothing replicates to it
        _lint_write(root, {"src/Main.server.luau": "local RS = game:GetService('ReplicatedStorage')\n"
                                                   "local x = RS.Thing\n"})
        assert review.architecture(root)["findings"] == []


@check("audit: the report is the same whatever order the disk lists files in")
def _():
    from rbforge import audit
    real = os.walk

    def backwards(top, *args, **kwargs):
        for base, dirs, files in real(top, *args, **kwargs):
            dirs.sort(reverse=True)
            files.sort(reverse=True)
            yield base, dirs, files
    with tempdir() as root:
        for folder in ("a", "b"):
            for name in ("One", "Two"):
                path = os.path.join(root, "src", "server", folder, name + ".server.luau")
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write("--!strict\nR.OnServerEvent:Connect(function(player, damage)\n\thit(damage)\nend)\n")
        want = json.dumps(audit.audit(root))
        os.walk = backwards
        try:
            assert json.dumps(audit.audit(root)) == want
        finally:
            os.walk = real


@check("audit: a named or invoked handler shows its arguments, and a guard in the function it calls counts")
def _():
    from rbforge import audit
    onbuy = ("local function onBuy(player: Player, itemId: string, price: number)\n"
             "\tif type(itemId) ~= 'string' or type(price) ~= 'number' then\n\t\treturn\n\tend\n"
             "\tprofile(player).Coins -= price\nend\n")
    with tempdir() as root:
        _lint_write(root, {
            "src/server/A.server.luau": onbuy + "Remotes.Buy.OnServerEvent:Connect(onBuy)\n"
                                                "Remotes.BuyNow.OnServerInvoke = onBuy\n",
            "src/server/B.server.luau": onbuy + "Remotes.Pay.OnServerEvent:Connect(function(player, itemId, price)\n"
                                                "\tonBuy(player, itemId, price)\nend)\n",
            "src/server/C.server.luau": "Remotes.Far.OnServerEvent:Connect(Shop.onFar)\n"})
        rep = audit.audit(root)
    rows = {h["remote"]: h for h in rep["remote_handlers"]}
    assert set(rows) == {"Remotes.Buy", "Remotes.BuyNow", "Remotes.Pay", "Remotes.Far"}, rows
    for name in ("Remotes.Buy", "Remotes.BuyNow", "Remotes.Pay"):
        assert rows[name]["args"] == ["itemId", "price"] and "type" in rows[name]["guards_seen"], rows[name]
    assert rows["Remotes.BuyNow"]["kind"] == "function" and rows["Remotes.Buy"]["kind"] == "event", rows
    assert rows["Remotes.Far"]["args"] is None, "a handler in another module stays unknown"
    leads = {it["title"]: it for it in rep["fix_order"] if it["tier"].startswith("2")}
    assert [w.split(" ")[0] for w in leads["Remotes and switches a client can abuse"]["where"]] == [
        "src/server/A.server.luau:7", "src/server/A.server.luau:8", "src/server/B.server.luau:7"], leads
    assert leads["Remote handlers that take arguments and show no type check"]["count"] == 1, leads


@check("audit: every trap that is counted is ranked, whatever its id")
def _():
    from rbforge import audit, traps
    real = traps.scan_text
    with tempdir() as root:
        _lint_write(root, {"src/server/A.luau": "--!strict\nreturn 1\n", "tests/A.spec.luau": "return nil\n"})
        for rid in list(traps.catalog()) + ["T999"]:
            for severity in ("medium", "info"):
                traps.scan_text = lambda rel, text: [{"id": rid, "severity": severity, "file": rel, "line": 1,
                                                      "why": "w", "fix": "f", "ref": "r", "evidence": "docs"}]
                try:
                    rep = audit.audit(root)
                finally:
                    traps.scan_text = real
                shown = [w for it in rep["fix_order"] for w in it["where"] if "[%s]" % rid in w]
                if severity == "medium":
                    assert len(shown) == 1, (rid, rep["fix_order"])
                    tiers = [it["tier"] for it in rep["fix_order"]]
                    assert tiers == sorted(tiers), tiers


@check("check: an alias require in shipped code is a warning; @self, @game, Lune scripts and darklua are not")
def _():
    project = ('{"name": "p", "tree": {"$className": "DataModel", "ReplicatedStorage": {"Shared": {"$path": '
               '"src/shared"}}, "ServerScriptService": {"$path": {"optional": "./src/server"}}}}')
    alias = '--!strict\nlocal Rules = require("@Shared/Rules")\nreturn Rules\n'
    with tempdir() as root:
        _lint_write(root, {
            "default.project.json": project,
            "src/shared/Ok.luau": '--!strict\nlocal a = require("./Rules")\nlocal b = require("@self/X")\n'
                                  'local c = require("@game/ReplicatedStorage/Shared/Y")\n'
                                  '-- require("@Shared/Z")\nreturn {}\n',
            "scripts/build.luau": '--!strict\nlocal fs = require("@lune/fs")\nlocal x = require("@tools/x")\n'
                                  "return fs\n",
            "tests/A.spec.luau": alias})
        assert "require-alias" not in _lint_checks(root), _lint_checks(root)
        _lint_write(root, {"src/server/Service.luau": alias,
                           "src/shared/Lib.luau": alias.replace("@Shared", "@Packages")})
        got = _lint_checks(root)["require-alias"]
        assert got["status"] == "warn" and "src/server/Service.luau:2 (@Shared/Rules)" in got["detail"], got
        assert "src/shared/Lib.luau:2" in got["detail"] and got["detail"].startswith("2 "), got
        _lint_write(root, {".darklua.json": "{}"})
        assert "require-alias" not in _lint_checks(root), "darklua rewrites aliases when it builds"


@check("check: high-severity trap leads are one warning that the verdict points to; test code raises none")
def _():
    from rbforge import check as check_mod
    bad = "--!strict\nlocal function load(player)\n\treturn store:GetAsync(player.Name)\nend\nreturn load\n"
    with tempdir() as root:
        _lint_write(root, {"tests/Fake.luau": bad, "src/server/A.luau": "--!strict\nreturn 1\n"})
        clean = check_mod.run(root, scope=["structure"])
        assert clean["status"] == "pass" and "Studio work may start" in clean["gate"], clean["gate"]
        _lint_write(root, {"src/server/Data.luau": bad, "src/server/Data2.luau": bad})
        report = check_mod.run(root, scope=["structure"])
    warns = [c for c in report["rungs"][0]["checks"] if c["status"] == "warn"]
    assert [c["id"] for c in warns] == ["traps"], warns
    assert "T011 x2, T032 x2" in warns[0]["detail"] and "src/server/Data.luau:3" in warns[0]["detail"], warns
    assert report["status"] == "pass" and "Studio work may start" not in report["gate"], report["gate"]


@check("check: a spec that needs the engine is reported, not run and called a defect")
def _():
    specs = {
        "Jest.spec.luau": "local J = require(game:GetService('ReplicatedStorage').DevPackages.JestGlobals)\n",
        "TestEZ.spec.luau": "return function()\n\tlocal T = require(script.Parent.TestEZ)\nend\n",
        "Engine.spec.luau": "local part = Instance.new('Part')\nassert(part)\n",
        "Plain.spec.luau": "assert(1 + 1 == 2) -- game:GetService is not used\n",
        "Place.spec.luau": 'local roblox = require("@lune/roblox")\nlocal game = roblox.Instance.new("DataModel")\n'
                           'assert(game:GetService("Workspace"))\n',
        "Double.spec.luau": "local game, workspace = {}, {}\ngame.x = 1\nworkspace.y = 2\n",
        "Param.spec.luau": "local function f(game)\n\treturn game.x\nend\nassert(f({ x = 1 }) == 1)\n",
    }
    from rbforge import check as check_mod
    with tempdir() as root:
        _lint_write(root, {"tests/" + n: t for n, t in specs.items()})
        ran, real, which = [], check_mod._run, check_mod.shutil.which
        check_mod._run = lambda argv, cwd, timeout=180: (ran.append(argv[-1]), (0, ""))[1]
        check_mod.shutil.which = lambda name: "lune"
        try:
            got = _lint_checks(root, "unit")
            check_mod.shutil.which = lambda name: None
            missing = _lint_checks(root, "unit")
        finally:
            check_mod._run, check_mod.shutil.which = real, which
        assert sorted(ran) == ["tests/%s.spec.luau" % n for n in ("Double", "Param", "Place", "Plain")], ran
        engine = got["engine-specs"]
        assert engine["status"] == "warn" and engine["detail"].startswith("3 spec(s)"), engine
        assert "tests/Jest.spec.luau" in engine["detail"], engine
        assert missing["lune"]["status"] == "skip" and "4 spec(s) unrun" in missing["lune"]["detail"], missing
        if shutil.which("lune"):  # the four really are what Lune can run
            real_run = _lint_checks(root, "unit")
            assert {c["status"] for i, c in real_run.items() if i.startswith("lune:")} == {"pass"}, real_run


@check("check: 200 files with the same warning are one line; --full lists them all")
def _():
    part = ("local function make(fixed: boolean, loose: boolean)\n%send\nreturn make\n" % "".join(
        '\tlocal p%d = Instance.new("Part")\n\tp%d.Anchored = %s\n' % (n, n, value)
        for n, value in enumerate(("fixed", "not loose", "false"))))
    with tempdir() as root:
        _lint_write(root, {"src/M%03d.luau" % i: part for i in range(200)})
        code, out, _err = _cli(["check", root, "--scope", "structure", "--json"])
        warns = [c for c in json.loads(out)["rungs"][0]["checks"] if c["status"] == "warn"]
        assert code == 0 and [c["id"] for c in warns] == ["strict"], warns
        assert len(out) < 3000, len(out)
        assert warns[0]["detail"].startswith("200 file(s)") and "195 more" in warns[0]["detail"], warns
        _code, out, _err = _cli(["check", root, "--scope", "structure", "--json", "--full"])
        full = [c for c in json.loads(out)["rungs"][0]["checks"] if c["id"] == "strict"][0]
        assert "src/M199.luau" in full["detail"] and "more" not in full["detail"], full["detail"][-200:]


@check("check: the anchor warning is about a part whose Anchored is never set, to either value")
def _():
    from rbforge import check as check_mod, luau_text

    def lines(text):
        return check_mod._anchor_leads(luau_text.masked(text, keep_strings=True), luau_text.masked(text))
    new = 'local p = Instance.new("Part")\n'
    for name, text in {
        "set to a variable": new + "p.Anchored = fixed\n", "set to false": new + "p.Anchored = false\n",
        "set far below": new + "p.Size = s\n" * 80 + "p.Anchored = true\n",
        "set in a list": new + "p.CanCollide, p.Anchored, p.CanTouch = false, true, false\n",
        "a property table": new + "apply(p, { Anchored = true })\n",
        "a loop over parts": new + 'local q = Instance.new("Part")\nfor _, x in { p, q } do\n'
                                   "\tx.Anchored = true\nend\n",
        "a comment": '-- Instance.new("Part") is never used here\n', "a string": "local s = [[Instance.new('Part')]]\n",
        "a Lune place": 'local p = roblox.Instance.new("Part")\n',
    }.items():
        assert lines(text) == [], (name, lines(text))
    for name, text in {
        "never": new + "p.Parent = workspace\n", "only compared": new + "if p.Anchored == true then\nend\n",
        "another part's": new + 'local q = Instance.new("Part")\nq.Anchored = true\n',
        "the next part of that name": new + "p.Parent = a\n" + new + "p.Anchored = true\n",
    }.items():
        assert lines(text) == [1], (name, lines(text))


@check("check: style without a config and require by id are warnings; a parse error and loadstring stay defects")
def _():
    diff = "Diff in ./a.luau:\n1 |-  x\nDiff in ./b.luau:\n1 |-  y\n"
    with tempdir() as root:
        _lint_write(root, {"src/a.luau": "--!strict\nlocal Admin = require(1234)\nreturn Admin\n"})
        with _gate_fakes(root, {"stylua"}, {"stylua": (1, diff)}) as f:
            style = _gate_check(f.mod.rung_static(root), "stylua")
            assert style["status"] == "warn" and style["detail"].startswith("2 file(s)"), style
            f.answers["stylua"] = (2, "error parsing")
            assert _gate_check(f.mod.rung_static(root), "stylua")["status"] == "fail"
            f.answers["stylua"] = (1, diff)
            for config in ("stylua.toml", ".stylua.toml", ".editorconfig"):
                _lint_write(root, {config: ""})
                assert _gate_check(f.mod.rung_static(root), "stylua")["status"] == "fail", config
                os.remove(os.path.join(root, config))
        got = _lint_checks(root)
        assert got["require-by-id"]["status"] == "warn" and "src/a.luau:2" in got["require-by-id"]["detail"], got
        assert not [c for c in got.values() if c["status"] == "fail"], got
        _lint_write(root, {"src/b.luau": "--!strict\nreturn loadstring('x')\n"})
        assert _lint_checks(root)["danger"]["status"] == "fail"


@check("check: the real typechecker does not fail a require by asset id, and still fails a missing module")
def _():
    from rbforge import types
    if not (shutil.which("luau-lsp") and types.readiness(".", shutil.which("luau-lsp"))["ready"]):
        return "skip: luau-lsp or its definitions are missing"
    from rbforge import check as mod
    with tempdir() as root:
        _lint_write(root, {"src/a.server.luau": "--!strict\nlocal Admin = require(1234567)\nAdmin.start()\n",
                           "sourcemap.json": '{"name":"g","className":"DataModel","filePaths":[],"children":[]}'})
        got = mod._luau_lsp_check(root)
        assert got["status"] == "pass" and "1 require(s) of an asset id" in got["detail"], got
        _lint_write(root, {"src/a.server.luau": "--!strict\nlocal ADMIN_ID = 1234567 -- the admin module\n"
                                                "local Admin = require(ADMIN_ID)\nAdmin.start()\n"})
        assert mod._luau_lsp_check(root)["status"] == "pass", "the id in a constant is the same require"
        _lint_write(root, {"src/b.luau": "--!strict\nreturn require(script.Parent.Missing)\n"})
        got = mod._luau_lsp_check(root)
        assert got["status"] == "fail" and "src/b.luau" in got["detail"], got
        assert "a.server.luau" not in got["detail"], got


@check("check: a folder luau-lsp cannot read is not typechecked, never a proven defect")
def _():
    if os.name != "nt":
        return "skip: only Windows builds of luau-lsp have this"
    unknown = "src/a.luau(1,9): TypeError: Unknown require: c:\\p\\src\\B.lua"
    unknown += "\nsrc/a.luau(3,1): TypeError: Type 'string' could not be converted into 'number'"
    for name, status in (("caf\u00e9", "skip"), ("plain name", "fail")):
        with tempdir() as base:
            root = os.path.join(base, name)
            _lint_write(root, {"src/a.luau": "--!strict\nreturn 1\n"})
            with _gate_fakes(root, {"luau-lsp"}, {"luau-lsp": (1, unknown)}) as f:
                got = _gate_check(f.mod.rung_static(root), "luau-lsp")
        assert got["status"] == status, (name, got)
        assert (status == "skip") == ("outside ASCII" in got["detail"]), got
        assert "src/a.luau(3,1)" in got["detail"], "what else it reported is not swallowed: %r" % got


@check("check: an @lune/ require is no type error; an unknown module still is")
def _():
    lune = "scripts/build.luau(2,12): TypeError: Unknown require: c:\\p\\scripts\\@lune\\fs.lua"
    other = "src/a.luau(1,9): TypeError: Unknown require: c:\\p\\src\\Missing.lua"
    with tempdir() as root:
        _lint_write(root, {"src/a.luau": "--!strict\nreturn 1\n",
                           "scripts/build.luau": '--!strict\nlocal fs = require("@lune/fs")\nreturn fs\n'})
        for out, want in (((1, lune), "pass"), ((1, lune + "\n" + other), "fail")):
            with _gate_fakes(root, {"luau-lsp"}, {"luau-lsp": out}) as f:
                got = _gate_check(f.mod.rung_static(root), "luau-lsp")
            assert got["status"] == want, got
            assert "1 @lune/ require(s)" in got["detail"], got
        assert "1 type error(s)" in got["detail"], got

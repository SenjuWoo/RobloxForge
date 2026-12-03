-- probe: assembly-check
-- datamodel: any
-- params: root=workspace heavy=0.25 max=10
-- purpose: Assembly roots and ownership. The root part is what physics replicates and what network ownership
--   follows; an anchored part always wins it, then Massless=false parts, then higher RootPriority, then size
--   (creator docs, physics/assemblies). Reports, worst first: CHARACTER ROOT - a character whose assembly root is
--   not its HumanoidRootPart (welded gear won the root: the character jitters, flings or teleports with the
--   gear); HEAVY GEAR - non-Massless parts welded to a character with more than heavy of the character's mass;
--   ROOT PRIORITY - unanchored assemblies whose root has a RootPriority set, and what it beat. In the Server
--   datamodel it adds who owns each unanchored assembly (GetNetworkOwner). Run in Play for player characters.
--   An Accessory's Handle inside a Humanoid model weighs 0 and did not win the root (measured 2026-12-02), so gear
--   shows up here when it is welded as a plain part or model.
local RunService = game:GetService("RunService")
local root = {{root}}
local HEAVY, MAX = {{heavy}}, {{max}}
local server = RunService:IsServer() and RunService:IsRunning()

local last = os.clock()
local function breathe()
	if os.clock() - last > 0.05 then
		task.wait()
		last = os.clock()
	end
end

local charRoot, heavyGear, priority = {}, {}, {}
local characters = {}
for _, d in root:GetDescendants() do
	if d:IsA("Humanoid") and d.Parent and d.Parent:IsA("Model") then
		table.insert(characters, d.Parent)
	end
end
local inCharacter = {}
for _, model in characters do
	breathe()
	local hrp = model:FindFirstChild("HumanoidRootPart")
	if hrp and hrp:IsA("BasePart") then
		local actual = hrp.AssemblyRootPart
		if actual and actual ~= hrp then
			table.insert(charRoot, {
				model = model,
				root = actual,
				detail = string.format(
					"root is %s (Massless %s, RootPriority %d) - HumanoidRootPart has RootPriority %d%s",
					actual:GetFullName(),
					tostring(actual.Massless),
					actual.RootPriority,
					hrp.RootPriority,
					if actual.Anchored then ", and the winner is ANCHORED" else ""
				),
			})
		end
		local total = hrp.AssemblyMass
		for _, p in hrp:GetConnectedParts(true) do
			inCharacter[p] = true
			-- body parts are direct children of the character; anything else in its assembly is gear
			if p.Parent ~= model and not p.Massless and total > 0 and p.Mass / total > HEAVY then
				table.insert(heavyGear, { model = model, part = p, share = p.Mass / total })
			end
		end
	end
end

local owners = {}
local seen = {}
local function countOwner(part: BasePart, label: string)
	local ok, owner = pcall(function()
		return part:GetNetworkOwner()
	end)
	local who = (if not ok then "unknown" elseif owner then owner.Name else "server") .. label
	owners[who] = (owners[who] or 0) + 1
end
if server then
	for _, model in characters do
		local hrp = model:FindFirstChild("HumanoidRootPart")
		if hrp and hrp:IsA("BasePart") and not hrp.Anchored then
			countOwner(hrp, " (character)")
		end
	end
end
for _, p in root:GetDescendants() do
	if p:IsA("BasePart") and not p.Anchored and not inCharacter[p] then
		local r = p.AssemblyRootPart
		if r and not seen[r] then
			seen[r] = true
			breathe()
			local connected = r:GetConnectedParts(true)
			if r.RootPriority ~= 0 and #connected > 1 then
				local beaten = {}
				for _, q in connected do
					if q ~= r and not q.Massless then
						table.insert(beaten, string.format("%s(%d)", q.Name, q.RootPriority))
					end
				end
				table.insert(priority, { root = r, beaten = beaten })
			end
			if server then
				countOwner(r, "")
			end
		end
	end
end

local out = {
	string.format(
		"ASSEMBLY-CHECK under %s: %d characters, %d other unanchored assemblies; %d character root, %d heavy gear, %d root priority",
		root:GetFullName(),
		#characters,
		(function()
			local n = 0
			for _ in seen do
				n += 1
			end
			return n
		end)(),
		#charRoot,
		#heavyGear,
		#priority
	),
}
local function section(title, list, line)
	if #list == 0 then
		return
	end
	local shown = if MAX > 0 then math.min(#list, MAX) else #list
	table.insert(out, string.format("%s (%d%s):", title, #list, if shown < #list then string.format(", %d shown, max=0 shows all", shown) else ""))
	for i = 1, shown do
		table.insert(out, "  " .. line(list[i]))
	end
end
section("CHARACTER ROOT", charRoot, function(e)
	return e.model:GetFullName() .. ": " .. e.detail .. " - set the gear Massless or give HumanoidRootPart a higher RootPriority"
end)
table.sort(heavyGear, function(a, b)
	return a.share > b.share
end)
section("HEAVY GEAR", heavyGear, function(e)
	return string.format("%s on %s: %.0f%% of the assembly mass, Massless=false", e.part:GetFullName(), e.model.Name, e.share * 100)
end)
section("ROOT PRIORITY", priority, function(e)
	return string.format("%s RootPriority %d beat %s", e.root:GetFullName(), e.root.RootPriority, table.concat(e.beaten, ", ", 1, math.min(#e.beaten, 5)))
end)
if server then
	local parts = {}
	for who, n in owners do
		table.insert(parts, who .. " " .. n)
	end
	table.sort(parts)
	table.insert(out, "network owners of unanchored assemblies: " .. (if #parts > 0 then table.concat(parts, ", ") else "none"))
else
	table.insert(out, "network owners: run in the Server datamodel during Play to list them")
end
return table.concat(out, "\n")

# Rewarded video ads, commerce products, Premium and Roblox Plus, 18+ rate

## Rewarded video ads (AdService)

Requirements: creator 13+ and ID-verified, public game with ≥ 2k monthly unique visitors, serving
enabled in **Creator Hub → Monetization → Ads → Settings**, and a developer product as the reward.

Client — show the button only when an ad is available (check right before showing):

```luau
--!strict
local AdService = game:GetService("AdService")

local function isAdAvailable(): boolean
	local ok, result = pcall(function()
		return AdService:GetAdAvailabilityNowAsync(Enum.AdFormat.RewardedVideo)
	end)
	return ok and result.AdAvailabilityResult == Enum.AdAvailabilityResult.IsAvailable
end

print(isAdAvailable())
```

Server — play the ad; the reward arrives through `ProcessReceipt` like any developer product:

```luau
--!strict
local AdService = game:GetService("AdService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local REWARD_PRODUCT_ID = 1919753834 -- developer product in this universe
local requestAd = Instance.new("RemoteEvent")
requestAd.Name = "RequestRewardedAd"
requestAd.Parent = ReplicatedStorage

local watching: { [Player]: boolean } = {}

requestAd.OnServerEvent:Connect(function(player)
	if watching[player] then
		return
	end
	watching[player] = true
	local ok, result = pcall(function()
		local reward = AdService:CreateAdRewardFromDevProductId(REWARD_PRODUCT_ID)
		return AdService:ShowRewardedVideoAdAsync(player, reward)
	end)
	watching[player] = nil
	requestAd:FireClient(player, ok, result) -- Enum.ShowAdResult.ShowCompleted on success
end)
```

- Protect the character during the ad (lobby/safe zone or pause damage).
- Clearly label "Watch an ad to get X"; rewards can't be random.

## Commerce products (real-world goods)

Eligible creators can sell physical products (e.g. imported from Shopify), some with a bundled digital
benefit. Prompt with `CommerceService:PromptCommerceProductPurchase(player, commerceProductId)` (a string,
the numeric ID or its `COM-` form; from a client only the local player). Show the offer only when
`PolicyService:GetPolicyInfoForPlayerAsync(player).IsEligibleToPurchaseCommerceProduct` is true: buyers must
be in the US and 13+ (18+ in Texas).

- `CommerceService.PromptCommerceProductPurchaseFinished` means the web view closed, not that anything was
  bought. Bundled developer products arrive through `ProcessReceipt`; Roblox grants avatar items itself.
- `CommerceService:GetCommerceProductInfoAsync` needs a signed-in user: call it from the client.
- Bundling a digital benefit has its own, much higher bar (audience and earnings, or an ad-spend agreement).
  Read the eligibility section of the Commerce products docs before designing around it.

## Premium and Roblox Plus

- `player.HasRobloxSubscription` is `true` for players with an active Roblox subscription (use it for
  subscriber perks; `Player.MembershipType` is deprecated).
- **Creator Rewards** replaced engagement-based payouts in July 2025 and needs no code: 5 Robux a day for each
  Active Spender (at least $9.99 spent on Roblox in 60 days) who plays your game for 10+ minutes as one of the
  first three games of that day, plus a share for new and returning users you bring in.
- **Roblox Plus** subscribers get 10–20% off eligible purchases (Roblox covers the discount; your
  earnings don't drop), free paid private servers (you're still compensated), and free Robux transfers.
- **Robux transfers**: `MarketplaceService:PromptRobuxTransferAsync(sender, receiverUserId, amount)` (server,
  `pcall`) lets a Plus subscriber send 10-500 Robux to another user; the game earns 10% of it. Give a perk for it
  only from the receipt: `BindReceiptHandler` with `Enum.ReceiptType.RobuxTransferSender` / `RobuxTransferReceiver`.
- `MarketplaceService:PromptRobloxSubscriptionPurchase(player)` prompts a Roblox Plus sign-up and
  earns a referral payout. `PromptPremiumPurchase` is deprecated.

## US 18+ DevEx rate and age checks

Spend from age-checked 18+ US players in eligible games cashes out at $0.54 per 100 earned Robux instead
of $0.38. It covers passes, developer products, subscriptions and private servers. The condition is the
player character:

- No player may spawn as, or switch to, an R6 rig at any point. With the Roblox avatar system, set Avatar
  Settings to **R15 Only**; one R6 option anywhere makes the whole game ineligible. Animation packs on
  player characters must be R15 too.
- Custom human characters qualify with about one head, two arms and two legs, 12 limb parts or joints spread
  evenly over the limbs, and a torso of at least 2 parts or joints. Nonhuman characters and games without a
  visible player character qualify. NPCs are not judged.
- Roblox re-checks games in the background. Docs: `production/monetization/18-plus-devex-rate.md`; moving a
  game over: `characters/r6-only-to-r15-only.md`.

The age check itself:

- `player.AgeChecked` (`Enum.AgeCheckStatus.Checked` / `Unchecked`, read-only, replicated) shows whether
  the player completed an age check.
- `player:PromptAgeCheck()` opens the age-check flow (non-yielding). Max one prompt per player per 15
  minutes per session; extra calls are dropped silently, so prompt on a deliberate player action, not on spawn.
- Console and VR can't complete it, and some players can't (parental consent, cooldown). Treat `Unchecked`
  as normal: those players can never reach what you gate behind it.

```luau
--!strict
local function offerAgeCheck(player: Player)
	if player.AgeChecked == Enum.AgeCheckStatus.Unchecked then
		player:PromptAgeCheck()
	end
end

return offerAgeCheck
```

## Private servers

Enable and price in Creator Dashboard. Detect with `game.PrivateServerId ~= ""` and
`game.PrivateServerOwnerId` (`VIPServerId`/`VIPServerOwnerId` are deprecated). Reserved servers
(`TeleportOptions.ReservedServerId`) also have a non-empty `PrivateServerId` but owner id `0`.
VIP servers now work in every place of the experience: keep the group together by teleporting with
`TeleportOptions.VipServerId = game.PrivateServerId` (see `roblox-teleport-matchmaking`).

## Analytics for monetization

Log currency sources/sinks with `AnalyticsService:LogEconomyEvent` and purchase funnels with
`LogFunnelStepEvent` (see `roblox-analytics-liveops`) so you can see which offers convert.

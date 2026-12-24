---
name: roblox-code-review
description: Review Roblox/Luau code for exploits, data loss, memory leaks, performance problems, lifecycle bugs, policy issues, and deprecated or superseded APIs, using a severity-ranked checklist and a deprecation map checked against the engine reference. Use when reviewing a PR or script, auditing a game before launch, modernizing legacy code, or asked what is wrong with some Roblox code.
enabled: true
---
# Roblox code review

A finding is useful when it says **file:line, severity, what breaks, and the fix**. Check it against the code
(and the engine reference when unsure): the same pattern can be a bug in one place and harmless in another. The
checklist below is where Roblox games usually break, not the edge of the review.

## Severity guide

Typical levels; judge by what the defect does in this game.

| Severity | Examples |
| --- | --- |
| **Critical** | Client-authoritative rewards/damage/currency; unvalidated remote args (NaN, instance spoofing); purchases granted outside `ProcessReceipt` or non-idempotent; data saved with `SetAsync` from multiple servers without session locking; secrets/API keys in replicated code; unfiltered player text shown to others. |
| **High** | Data loss paths (no `BindToClose`, saving default data after a failed load, no retry); memory leaks (connections, player-keyed tables); `InvokeClient`; per-frame remotes; infinite yields (`WaitForChild` without timeout on optional instances, `RemoteFunction` handlers that can yield forever); streaming-unsafe client indexing. |
| **Medium** | Deprecated/superseded APIs; `wait`/`spawn`/`delay`; polling loops; server-side tweens; missing `pcall` on network/yielding APIs; missing late-joiner handling; race conditions on `CharacterAdded`. |
| **Low** | Style, naming, missing types, magic numbers, dead code, minor inefficiencies. |

## Checklist

**Security** (`roblox-security`)
- Every `OnServerEvent`/`OnServerInvoke`: types checked with `typeof`, numbers `math.isfinite`, strings
  length/UTF-8 checked, instances `IsA` + `IsDescendantOf(trusted)`, rate limited, context checked.
- No server-only logic, admin lists, or secrets in `ReplicatedStorage`/`StarterPlayer`/`Workspace`.
- `ProximityPrompt`/`ClickDetector`/`Touched` handlers re-validate distance/state on the server.
- Gameplay-critical unanchored parts are server-owned.

**Data** (`roblox-data-stores`)
- Session locking (ProfileStore or equivalent); `UpdateAsync` for read-modify-write; retries with backoff.
- `BindToClose` flushes saves in parallel; no saves of `Instance`/`Vector3`/mixed tables.
- Failed loads never overwritten with defaults; player-keyed tables cleared on leave.
- Keys stable (`User_{UserId}`), Studio uses a separate store/universe.

**Monetization** (`roblox-monetization`)
- Single `ProcessReceipt`; idempotent by `PurchaseId`; returns `PurchaseGranted` only after persisting.
- Pass perks checked on join **and** after in-session purchase; prices not hardcoded; paid random items
  disclose odds and respect `PolicyService`.

**Correctness & lifecycle** (`roblox-architecture`)
- Handles players already in game (`for _, p in Players:GetPlayers()`) and characters already spawned.
- Per-character state rebuilt on respawn; per-player state cleaned on `PlayerRemoving`.
- No yields at module top level; no circular requires; one owner per piece of state.
- Deferred-event safe (doesn't rely on handlers running synchronously).
- Client code streaming-safe (`WaitForChild`/nil checks for `Workspace` content).

**Performance** (`roblox-performance`)
- No `FindFirstChild`/`GetDescendants`/`Instance.new` in hot per-frame code; params objects reused there.
- Event-driven instead of polling; think loops throttled and staggered.
- Tweens and cosmetic effects on clients; remotes batched/throttled; payloads minimal.
- Connections disconnected / instances destroyed; no unbounded caches.

**Text & safety** (`roblox-text-chat`)
- All player-authored text shown to others filtered server-side (`FilterStringAsync`), fail closed.
- Chat uses `TextChatService`; public editable text rate-limited (≥ 1 minute).

**Modern API usage**
- `task.*`, `*Async` variants, `Raycast`, mover constraints, `PivotTo`, `Animator:LoadAnimation`,
  `TextChatService`, `UIDragDetector`, `workspace` collision-group APIs, `CreatePath`+`ComputeAsync`.
- Map of deprecated and superseded members: [references/deprecated-apis.md](#reference-references-deprecated-apis-md).

**Code quality** (`roblox-luau`)
- `--!strict` with typed public APIs; services via `GetService`; no `_G`/`shared`.
- Clear module boundaries; config separated from logic; tests for pure logic (`roblox-testing`).

## Report shape

An example; follow the format you were asked for when there is one.

```text
## Summary
<2–3 sentences: overall risk, the most important fixes>

## Findings
1. [Critical] src/server/Shop.server.luau:42 — Price read from client argument.
   Impact: exploiters buy anything for 0 coins. Fix: look up ITEMS[itemId].price on the server.
2. [High] ...

## Modernization (optional)
- Replace `wait()` → `task.wait()` (12 occurrences) ...
```

Offer to apply fixes; when fixing, keep behavior identical except for the bug, and re-run the relevant
checks (type check, tests, Studio playtest via `roblox-studio-mcp`).

---

<a id="reference-references-deprecated-apis-md"></a>

## Appendix: references/deprecated-apis.md

### Deprecated and superseded Roblox APIs

Compared by script with the engine reference in creator-docs `83b1fed` (2026-12-24), for the classes game and
plugin code uses. Members nobody meets any more (gear, sets, points, old terrain cells) are left out, so a name
that is missing here can still be deprecated: `rbforge docs search <name>` shows its page.

"Superseded" members still work and carry no deprecation tag, but their page names a replacement for new work.
Camel-case aliases (`:findFirstChild`, `:remove`, `.className`, `Vector3.magnitude`, `CFrame:inverse`,
`Color3:lerp`, ...) are all deprecated in favor of their PascalCase versions; `CFrame.p` is `Position`.

## Globals and libraries

| Deprecated | Use |
| --- | --- |
| `wait()` / `spawn()` / `delay()` | `task.wait()` / `task.spawn()` / `task.delay()` |
| `ypcall`, `elapsedTime`, `version`, `printidentity`, `stats()` | `pcall`, `os.clock`/`time()`, — , — , `game:GetService("Stats")` |
| `getfenv` / `setfenv` | nothing (disables optimizations) |
| `collectgarbage("count")` | `gcinfo()` |
| `tick()` (not deprecated, but off by up to a second and time-zone dependent) | `os.clock()`, `workspace:GetServerTimeNow()`, `os.time()` |
| `RunService.RenderStepped` / `RunService.Stepped` (superseded) | `RunService.PreRender` / `RunService.PreSimulation` |
| `table.getn`, `table.foreach`, `table.foreachi` | `#t`, `for k, v in t do` |
| `Ray.new` + `FindPartOnRay*` | `workspace:Raycast(origin, direction, RaycastParams)` |
| `Region3` + `FindPartsInRegion3*`, `IsRegion3Empty*` | `workspace:GetPartBoundsInBox(cframe, size, OverlapParams)` |
| `RaycastParams` / `OverlapParams`: `FilterType`, `FilterDescendantsInstances`, `AddToFilter` (superseded) | `ExcludeInstances` / `IncludeInstances` (can be combined, exclude wins) |

## Players and characters

| Deprecated | Use |
| --- | --- |
| `Player:LoadCharacter()` | `Player:LoadCharacterAsync()` |
| `Player:LoadCharacterWithHumanoidDescription()` | `LoadCharacterWithHumanoidDescriptionAsync()` |
| `Player:LoadCharacterAppearance()`, `Player.CharacterAppearance`, `Players:GetCharacterAppearanceAsync()` | `HumanoidDescription` APIs |
| `Player:GetRankInGroup(Async)`, `Player:GetRoleInGroup(Async)` | `GroupService:GetRolesInGroupAsync()` |
| `Player:IsInGroup()` | `Player:IsInGroupAsync()` |
| `Player:IsFriendsWith()`, `IsBestFriendsWith()` | `Player:IsFriendsWithAsync()` |
| `Player:GetFriendsOnline()` | `Player:GetFriendsOnlineAsync()` |
| `Player.MembershipType` | `Player.HasRobloxSubscription` |
| `Player:Save*/Load*`, `DataReady`, `WaitForDataReady`, `DataComplexity` | `DataStoreService` |
| `Players.NumPlayers` | `#Players:GetPlayers()` |
| `Players:GetHumanoidDescriptionFromUserId/OutfitId()` | `...Async()` variants |
| `Players:CreateHumanoidModelFromDescription/UserId()` | `...Async()` variants |
| `Humanoid` and `AnimationController`: `LoadAnimation()`, `GetPlayingAnimationTracks()`, `AnimationPlayed` | the same members on `Animator` |
| `Motor6D` in avatar rigs (superseded) | `AnimationConstraint`, which upgraded R15 avatars spawn with; `Motor6D` stays right for doors, turrets and vehicles |
| `Humanoid:ApplyDescription()` / `ApplyDescriptionReset()` / `PlayEmote()` | `...Async()` variants |
| `Humanoid:*Status*` (RbxStatus), `Humanoid.Torso/LeftLeg/RightLeg` (R6-only) | attributes/tags; R15 body parts |
| `AnimationTrack.KeyframeReached` | `AnimationTrack:GetMarkerReachedSignal(name)` |
| `KeyframeSequenceProvider:GetKeyframeSequence*`, `AnimationClipProvider:GetAnimationClip*` | `AnimationClipProvider:GetAnimationClipAsync()` |
| `PoseBase.Weight`, `Pose.MaskWeight` | `AnimationTrack:AdjustWeight()` |

## Physics and parts

| Deprecated | Use |
| --- | --- |
| `BodyVelocity`, `BodyPosition`, `BodyGyro`, `BodyForce`, `BodyThrust`, `BodyAngularVelocity`, `RocketPropulsion` | `LinearVelocity`, `AlignPosition`, `AlignOrientation`, `VectorForce`, `AngularVelocity`, `LineForce` |
| `BasePart.Velocity` / `RotVelocity` | `AssemblyLinearVelocity` / `AssemblyAngularVelocity` (or `ApplyImpulse`) |
| `BasePart.Friction/Elasticity/SpecificGravity` | `CustomPhysicalProperties` |
| `BasePart:MakeJoints/BreakJoints`, `Model:MakeJoints`, surface joints (`Glue`, `Snap`, `Rotate*`, `ManualWeld`), `JointsService` | `WeldConstraint`, `HingeConstraint`, `GetJoints()` + `Destroy()` |
| `BasePart:GetRenderCFrame()` | `BasePart.CFrame` |
| `BasePart:GetRootPart()` | `BasePart.AssemblyRootPart` |
| `BasePart.StoppedTouching`, `LocalSimulationTouched` | `TouchEnded`, `Touched` |
| `PhysicsService:CreateCollisionGroup/RemoveCollisionGroup/GetCollisionGroups` | `workspace:RegisterCollisionGroup/UnregisterCollisionGroup/GetRegisteredCollisionGroups` |
| `PhysicsService:RegisterCollisionGroup`, `CollisionGroupSetCollidable`, `CollisionGroupsAreCollidable`, `IsCollisionGroupRegistered`, `RenameCollisionGroup`, `UnregisterCollisionGroup`, `GetMaxCollisionGroups` (superseded) | same methods on `workspace` (WorldRoot) |
| `PhysicsService:SetPartCollisionGroup`, `GetCollisionGroupId/Name`, `CollisionGroupContainsPart`, `BasePart.CollisionGroupId` | `BasePart.CollisionGroup` (string) |
| `Model:SetPrimaryPartCFrame()` / `GetPrimaryPartCFrame()` | `Model:PivotTo()` / `Model:GetPivot()` |
| `Model:GetModelCFrame()` / `GetModelSize()` | `GetPivot()`/`GetBoundingBox()` / `GetExtentsSize()` |
| `AlignOrientation.PrimaryAxisOnly`; `Enum.AlignType.Parallel` / `Perpendicular` | `AlignOrientation.AlignType`; `PrimaryAxisParallel` / `PrimaryAxisPerpendicular` |
| `Model:SetIdentityOrientation()` / `ResetOrientationToIdentity()` (do nothing) | `Model.WorldPivot` / `Model:PivotTo()` |
| `Attachment.Rotation/WorldRotation`, `Get/SetAxis`, `Get/SetSecondaryAxis` | `Orientation`/`WorldOrientation`, `Axis`/`SecondaryAxis` properties / `CFrame` |
| `TorsionSpringConstraint.LimitEnabled` | `LimitsEnabled` |
| `VehicleSeat.Steer` / `Throttle` | `SteerFloat` / `ThrottleFloat` |
| `SkateboardPlatform`, `Flag`, `FlagStand` | custom systems |
| `FormFactorPart.FormFactor` | `Size` directly |

## Workspace, world, rendering

| Deprecated | Use |
| --- | --- |
| `Workspace.FilteringEnabled` | nothing (always on) |
| `game.Workspace`, `game.lighting` | `workspace`, `game:GetService("Lighting")` |
| `Lighting.Technology` (superseded) | `Lighting.LightingStyle` + `PrioritizeLightingQuality` |
| `Lighting.Outlines`, `ShadowColor`, `GetMoonPhase` | nothing |
| `Decal.Texture`, `Decal.TextureContent` (superseded) | `Decal.ColorMapContent` |
| `Decal.Shiny/Specular` | `SurfaceAppearance` / materials |
| `Terrain:SetCell/GetCell/SetCells/AutowedgeCell(s)/GetWaterCell/SetWaterCell`, `ConvertToSmooth`, `IsSmooth` | `FillBlock/FillBall/ReadVoxels/WriteVoxels` |
| `Sparkles.Color`, `ParticleEmitter.VelocitySpread`, `SelectionBox/Sphere.SurfaceColor`, `GuiBase3d.Color` | `SparkleColor`, `SpreadAngle`, `SurfaceColor3`, `Color3` |
| `Camera.CoordinateFrame`, `Camera:Interpolate`, `InterpolationFinished`, `SetRoll/GetRoll`, `PanUnits/TiltUnits`, `SetCameraPanMode` | `Camera.CFrame`, `TweenService`, CFrame math |
| `Hint`, `Message` | `TextLabel` in a `ScreenGui` |
| `Hat` | `Accessory` |
| `Skin` | `BodyColors` |
| `HopperBin`, `Hopper` | `Tool`, `StarterPack` |
| `FloorWire`, `SelectionPartLasso`, `SelectionPointLasso` | `Beam` |
| `CustomEvent`, `CustomEventReceiver` | `BindableEvent` (or a Luau signal module) |
| `IntConstrainedValue`, `DoubleConstrainedValue` | `IntValue`/`NumberValue` + `math.clamp`, or attributes |
| `Debris.MaxItems` | nothing |
| `Instance:Remove()` | `Instance:Destroy()` / `Parent = nil` |
| `Instance.RobloxLocked` | nothing |
| `DataModel.OnClose` | `game:BindToClose()` |
| `DataModel.VIPServerId/VIPServerOwnerId` | `PrivateServerId` / `PrivateServerOwnerId` |
| `Workspace.AvatarUnificationMode` (no longer in the engine reference) | remove dependencies on it |
| `DataModel:GetRemoteBuildMode()` | `RunService:IsServer()` |
| `DataModel.ItemChanged` | `Instance.Changed` / `GetPropertyChangedSignal` |
| `BaseScript.LinkedSource`, `ModuleScript.LinkedSource` | Packages |
| `CollectionService.ItemAdded/ItemRemoved`, `GetCollection` | `GetInstanceAddedSignal/GetInstanceRemovedSignal`, `GetTagged` |

## UI and input

| Deprecated | Use |
| --- | --- |
| `GuiObject:TweenPosition/TweenSize/TweenSizeAndPosition` | `TweenService:Create()` |
| `GuiObject.Draggable`, `DragBegin`, `DragStopped` | `UIDragDetector` |
| `GuiObject.BackgroundColor/BorderColor/Transparency` | `BackgroundColor3`/`BorderColor3`/`BackgroundTransparency` |
| `TextLabel/TextButton/TextBox.FontSize`, `TextColor`, `TextWrap` | `TextSize`, `TextColor3`, `TextWrapped` |
| `StarterGui.ResetPlayerGuiOnSpawn` | `ScreenGui.ResetOnSpawn` |
| `GuiService:IsTenFootInterface()` (superseded) | `GuiService.ViewportDisplaySize` |
| `GuiService.IsModalDialog`, `IsWindows`, `AddSelectionParent/Tuple`, `RemoveSelectionGroup` | `SelectionGroup`, `UserInputService.PreferredInput` |
| `UIGridStyleLayout:SetCustomSortFunction` | `SortOrder = LayoutOrder`/`Name` |
| `Mouse.KeyDown/KeyUp`; `Mouse` and `PlayerMouse` as a whole (superseded) | `UserInputService` / Input Action System |
| `HapticService` (superseded) | `HapticEffect` |
| `StarterPlayer.EnableMouseLockOption` (shift-lock APIs are on their way out) | `UserInputService.MouseBehavior` |
| `Enum.DevTouchMovementMode.Thumbstick` / `DPad` / `Thumbpad` | `DynamicThumbstick` |
| `UserInputService.ModalEnabled` | `GuiService.TouchControlsEnabled` |
| `UserInputService.VREnabled`, `UserHeadCFrame`, `GetUserCFrame`, `UserCFrameChanged` | `VRService` equivalents |
| `ContextActionService:BindActionToInputTypes` | `BindAction` (or Input Action System) |
| `InputAction:Fire()` | `InputBinding:Fire()` on a binding with `Type = Enum.InputBindingType.Scriptable`; it throws on an `Automatic` one |
| `UserGameSettings.ControlMode` | `UserInputService.MouseBehavior` for shift-lock style control |

## Services

| Deprecated | Use |
| --- | --- |
| `MarketplaceService:GetProductInfo()` | `GetProductInfoAsync()` |
| `MarketplaceService:PlayerOwnsAsset()` / `PlayerOwnsBundle()` | `...Async()` variants |
| `MarketplaceService:PromptPremiumPurchase()` | `PromptRobloxSubscriptionPurchase()` |
| `GamePassService:PlayerHasPass()` | `MarketplaceService:UserOwnsGamePassAsync()` |
| `BadgeService:AwardBadge()` / `UserHasBadge()` / `IsDisabled()` / `IsLegal()` | `AwardBadgeAsync()` / `UserHasBadgeAsync()` / `GetBadgeInfoAsync().IsEnabled` / — |
| `BadgeService:CheckUserBadgesAsync()` | `GetUserBadgesAsync()` (also returns when each badge was awarded) |
| `CommerceService:PromptRealWorldCommerceBrowser()` / `UserEligibleForRealWorldCommerceAsync()` (superseded) | `PromptCommerceProductPurchase()` / `PolicyService:GetPolicyInfoForPlayerAsync()` |
| `AvatarEditorService`: `GetInventory`, `GetOutfits`, `GetItemDetails`, `SearchCatalog`, `GetRecommendedAssets`, ... | `...Async()` variants |
| `CaptureService.CaptureSaved` | `UserCaptureSaved` |
| `TeleportService:Teleport`, `TeleportToPlaceInstance`, `TeleportToPrivateServer`, `TeleportPartyAsync`, `TeleportToSpawnByName` | `TeleportService:TeleportAsync()` + `TeleportOptions` |
| `TeleportService:ReserveServer()` / `ReserveServerAsync()`, `TeleportOptions.ShouldReserveServer` / `ReservedServerAccessCode` | `TeleportOptions.ReservedServerId = HttpService:GenerateGUID(false)` |
| `AssetService:PromptCreateAssetAsync()` (removed) | `PromptCreatePlatformContentAsync()` |
| `TeleportService.CustomizedTeleportUI` | `SetTeleportGui` |
| `GlobalDataStore:OnUpdate()` | `MessagingService` |
| `DataStore:RemoveVersionAsync()` | versions expire automatically; `RemoveAsync` for keys |
| `PathfindingService:FindPathAsync()` (superseded), `ComputeRawPathAsync`, `ComputeSmoothPathAsync`, `Path:GetPointCoordinates`, `Path:CheckOcclusionAsync` | `CreatePath()` + `Path:ComputeAsync()`, `GetWaypoints()`, `Path.Blocked` |
| `AnalyticsService:FireEvent/FireCustomEvent/FireInGameEconomyEvent/FirePlayerProgressionEvent/FireLogEvent` | `LogCustomEvent`, `LogEconomyEvent`, `LogProgressionEvent` (+ Start/Complete/Fail), `LogFunnelStepEvent` |
| `Chat` service, `Chat:FilterStringForPlayerAsync`, legacy ChatService modules, `TextChatService.ChatVersion` | `TextChatService`; `TextService:FilterStringAsync` |
| `TextFilterResult:GetChatForUserAsync()` (returns empty string) | `TextChannel`s for chat; `GetNonChatStringForUserAsync/ForBroadcastAsync` for other text |
| `TextService:FilterAndTranslateStringAsync()` | `FilterStringAsync` |
| `LocalizationService:GetTranslatorForPlayer()` | `GetTranslatorForPlayerAsync()` |
| `LocalizationTable:GetString/GetContents/SetContents/SetEntry/RemoveKey`, `DevelopmentLanguage` | `GetTranslator`, `GetEntries/SetEntries`, `RemoveEntry`, `SourceLocaleId` |
| `InsertService:Insert/GetFreeModels/GetFreeDecals`, sets APIs | `LoadAsset`, `GetFreeModelsAsync`, `GetFreeDecalsAsync` |
| `AssetService:SearchAudio/GetAssetIdsForPackage` | `SearchAudioAsync`/`GetAssetIdsForPackageAsync` |
| `AudioPlayer.AssetId` | `AudioPlayer.Asset` |
| `Sound.Pitch`, `Sound.MinDistance/MaxDistance/EmitterSize` | `PlaybackSpeed`, `RollOffMinDistance/RollOffMaxDistance` |
| `SocialService:PromptLinkSharing()` | `PromptLinkSharingAsync()` |
| `OpenCloudService`, `OpenCloudApiV1` | `HttpService:RequestAsync` with an API key secret |
| `ContentProvider:Preload()` | `PreloadAsync()` |
| `Stats.HeartbeatTimeMs/PhysicsStepTimeMs` | `HeartbeatTime`/`PhysicsStepTime` |
| `TestService:Run()`, `FunctionalTest` | `TestService:RegisterTest()` + `RunTestsAsync()` / a test framework (Jest Lua) |
| `Teams:RebalanceTeams()`, `Team.Score`, `Team.AutoColorCharacters` | custom logic |
| `PointsService` | badges / your own progression |
| `AdService:ShowVideoAd`, `AdGui.OnAdEvent` | Rewarded video via `AdService:ShowRewardedVideoAdAsync` |
| `GenerationService:GenerateMeshAsync` (scheduled for deprecation) | `GenerateModelAsync` |

## Plugins

| Deprecated | Use |
| --- | --- |
| `Plugin:OpenScript()` | `ScriptEditorService:OpenScriptDocumentAsync()` |
| `Plugin:CreateDockWidgetPluginGui()` / `PromptSaveSelection()` / `ImportFbxRig()` | `...Async()` variants |
| `PluginManager():CreatePlugin()` | the `plugin` global |
| `ChangeHistoryService:SetWaypoint()` (to be deprecated) | `TryBeginRecording()` / `FinishRecording()` |

# Deprecated and superseded Roblox APIs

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

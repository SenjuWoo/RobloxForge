# Roblox UI, mobile, controller, and device verification

A Roblox UI is not complete because it looks good at one desktop resolution. Most players are on
phones. Component and layout API detail is in the `roblox-ui` skill, input mapping in `roblox-input`;
`ui-craft.md` is about choosing a look and keeping it readable.

## Build it the plain way first

Instances plus a small controller is the default: it needs no package, the type checker understands
it, and a capture shows exactly what was built. Either author the ScreenGui under `StarterGui` (by
hand, or by a script run once in Edit) and have a LocalScript drive it, or build it in code as small
components - one module per panel, each returning its root instance and an `update` function.

```lua
--!strict
local gui = Instance.new("ScreenGui")
gui.Name = "Hud"
gui.ResetOnSpawn = false -- or the HUD is destroyed and rebuilt on every death
gui.Parent = player:WaitForChild("PlayerGui")

-- state -> screen: one render function, called when a replicated value changes
local function render()
	coinsLabel.Text = `Coins: {player:GetAttribute("Coins") or 0}`
end
player:GetAttributeChangedSignal("Coins"):Connect(render)
render()
```

A reactive UI library (Fusion, React-Lua) earns its place when the interface has many screens with
shared state. It is a dependency with its own failure modes, which a single HUD rarely pays back.

## Layout rules that survive phones

- `ScreenGui.ResetOnSpawn = false` for anything persistent.
- **Safe areas:** `ScreenGui.ScreenInsets` decides how the gui sits against the notch and Roblox's
  top bar. The default (`CoreUISafeInsets`) keeps content clear of both; use `DeviceSafeInsets` for
  full-bleed backgrounds that must still avoid the notch, and `None` only for a true full-screen
  layer. Check with `rbforge docs search "ScreenInsets"` before overriding.
- Anchor to the edge the element belongs to (`AnchorPoint` + scale position + pixel offset), not to
  absolute pixel positions.
- Size with scale **and** a `UISizeConstraint` / `UIAspectRatioConstraint`, so a panel neither
  covers a phone nor shrinks to nothing on a 4K monitor.
- `AutomaticSize` on the axis that should grow, with zero scale on that axis.
- Touch targets at least ~44 px; keep the bottom-left (thumbstick) and bottom-right (jump) clear on
  touch devices.
- Text: a fixed `TextSize` that reads on a phone, inside a frame that can grow. If you use
  `TextScaled`, bound it with a `UITextSizeConstraint`.
- Nothing may depend on hover.
- `UIListLayout` / `UIGridLayout` / `UIPadding` instead of hand-computed positions.

## Input

- Buttons: `GuiButton.Activated` fires for mouse, touch and gamepad. `MouseButton1Click` does not.
- Keys: `UserInputService.InputBegan(input, gameProcessed)` - return when `gameProcessed` is true,
  or typing in chat fires the ability.
- Actions that need rebinding, touch buttons and gamepad from one definition: the **Input Action
  System** (`InputAction`, `InputBinding`, `InputContext` instances) is the current engine route;
  read the `rbx-input-action-system` skill (`get_roblox_skill`) or `rbforge docs read input/input-action-system.md` before
  writing it. `ContextActionService:BindAction` still runs and is what most existing code uses, but
  the official reference marks it as planned for deprecation in favour of the Input Action System.
- Show the right glyph: check `UserInputService.PreferredInput` (or `GetLastInputType`) rather than
  assuming a keyboard.
- **Re-label when the device changes.** A player picks up a gamepad mid-session: listen to
  `LastInputTypeChanged` (or the `PreferredInput` change) and rebuild every visible prompt from the
  binding table, so "E climb" becomes the gamepad glyph without a respawn. Keep one function that
  names the key for an action on the current device; prompts, hints and tutorials all call it.
- **Every hint you show for touch needs a listener.** A prompt reading "TAP" with nothing bound to
  a tap is a dead end for a phone player (live 2026-11). When you add a touch label, add the
  `TouchTap`/button route and a test that it fires the same action.

## Device verification

If the Studio MCP exposes `get_roblox_skill`, use `rbx-device-simulator-lua` for form-factor checks: phone
portrait and landscape, tablet, desktop, console focus. **The device simulator is scriptable:**
`game:GetService("StudioDeviceSimulatorService")` runs in plugin context, which `execute_luau` has
(`GetDeviceListAsync`, `GetDeviceInfoAsync`, `SetDeviceAsync`, `SetOrientationAsync`,
`StopSimulationAsync`; wait about 0.2 s after a setter). Checked live 2026-11-26 in Edit: 43 presets, an
iPhone 7 set from a script turned the viewport into 666x374 and `StopSimulationAsync` restored it.
Reference: `rbforge docs read reference/engine/classes/StudioDeviceSimulatorService.yaml` (also
`SetResolutionAsync`, `SetPixelDensityAsync`, `SetScalingModeAsync`, `CreateDeviceAsync`). It works in Edit and
in the Play client; the setters error only in the Play server, so during a playtest switch devices with
`execute_luau` and `datamodel_type = "Client"`. Resolution, density and scaling calls need an active device,
and `SetDeviceAsync` clears earlier overrides. (docs; switching during Play was not run live)

The `device-layout` probe does the loop for UI in `StarterGui`: for each chosen preset (default the
smallest phone, tablet and console) it sets the device, reads the viewport, reports off-screen elements
and buttons under 44 px, and stops the simulation (`--set keep=true` leaves the last device on for a
`screen_capture`). UI built at runtime lives in `PlayerGui`: start Play, set the device from the client, wait
about 0.2 s, capture. A device that was not run is reported as not tested.

**Offline layout spec (works with no emulator).** Keep layout math pure (a function from viewport size
to each control's position and size) and spec it under Lune at a list of real sizes: checking every touch
button against the thumb zones at about a dozen sizes catches overlaps before any device run. Live, the
`ui-audit` probe reports off-screen and clipped elements at the current viewport.

**ScreenGui order is a table, not a guess.** Two screens with the same `DisplayOrder` draw in an order
you do not control, and one full-screen panel ends up covering another. Keep every `DisplayOrder` in one
module (`Hud = 10, Shop = 40, Dialog = 50`) and read it from there.

**Prompt glyphs follow the authored binding order.** `GetChildren()` order is not guaranteed, so a prompt can
show the glyph of the wrong binding. Name bindings with a trailing number (`Binding1`, `Binding2`) and sort
by it before choosing the glyph to show.

For a UI change, open the UI in its real state, capture it, look at the pixels, repeat on at least one
small-screen form factor, and recapture after the fix.

## If the project already uses Fusion 0.3

Fusion 0.3 rewrote lifetime management around **scopes**. Almost every failure is a 0.2 habit:
`:get()`, a `[Cleanup]` key, or a `cleanup()` call. Those do not exist in 0.3.

```lua
--!strict
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Fusion = require(ReplicatedStorage.Packages.Fusion)

local Children = Fusion.Children
local OnEvent = Fusion.OnEvent
local peek = Fusion.peek

export type Props = {
	ParentScope: any,
	Stamina: any, -- Fusion state, 0..1
	OnSprint: () -> (),
}

return function(props: Props): Instance
	local scope = props.ParentScope:innerScope()

	local fillSize = scope:Spring(
		scope:Computed(function(use)
			return UDim2.fromScale(math.clamp(use(props.Stamina), 0, 1), 1)
		end),
		25,
		0.85
	)

	return scope:New("Frame")({
		Name = "StaminaBar",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -32),
		Size = UDim2.fromOffset(280, 24),
		[Children] = {
			scope:New("Frame")({ Name = "Fill", Size = fillSize }),
			scope:New("TextButton")({
				Size = UDim2.fromScale(1, 1),
				BackgroundTransparency = 1,
				Text = "",
				[OnEvent("Activated")] = function()
					if peek(props.Stamina) > 0.1 then
						props.OnSprint()
					end
				end,
			}),
		},
	})
end
```

- Every constructor is a method of a scope: `scope:Value`, `scope:Computed`, `scope:Spring`,
  `scope:New`.
- Inside `Computed`, read state through `use(...)`; a read without it does not subscribe.
- `Fusion.peek(state)` for one-off reads.
- A child component takes `ParentScope:innerScope()`; `Fusion.doCleanup(scope)` tears a scope down.
- Check the version the project pins before relying on any of this: `rbforge docs search` does not cover
  third-party libraries, so read the package source.

--!strict
-- Makes ServerStorage.DevBridge in Studio only. The handler runs in this script, so fixtures it starts outlive
-- the test or exec call that asked for them. See DevBridge.luau.
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

if not RunService:IsStudio() then
	return
end

local DevBridge = require(script.Parent.DevBridge)

local fn = Instance.new("BindableFunction")
fn.Name = "DevBridge"
fn.OnInvoke = function(op: string, name: string?, ...: any): any
	return DevBridge.handle(op, name, ...)
end
fn.Parent = ServerStorage

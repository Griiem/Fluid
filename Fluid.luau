local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UIS = game:GetService("UserInputService")
local HttpService = game:GetService("HttpService")

local lp = Players.LocalPlayer
local env = (getgenv and getgenv()) or _G

if env.Fluid and env.Fluid.Stop then
    pcall(env.Fluid.Stop)
end

local Fluid = {
    Config = {
        Host = "ws://127.0.0.1:8765",
        ESP = true,
        MaxDistance = 1500,
        TeamCheck = false,
        FOVRadius = 120,
        Source = "Auto",
        Folder = "Characters",
        SendRate = "auto",
    },
    Hz = 60,
    Running = true,
}
env.Fluid = Fluid

local ALLOWED = {
    ESP = "boolean",
    MaxDistance = "number",
    TeamCheck = "boolean",
    FOVRadius = "number",
    Source = "string",
    Folder = "string",
}

local socket
local warned = false
local nextSend = 0
local folderCache = { path = nil, node = nil, stamp = 0 }

local function onMessage(message)
    local ok, data = pcall(function()
        return HttpService:JSONDecode(message)
    end)
    if not ok or type(data) ~= "table" then
        return
    end
    if type(data.hz) == "number" and data.hz >= 30 then
        Fluid.Hz = data.hz
    end
    if type(data.cfg) == "table" then
        for key, kind in pairs(ALLOWED) do
            local value = data.cfg[key]
            if type(value) == kind then
                Fluid.Config[key] = value
            end
        end
    end
end

local function connect()
    local ok, result = pcall(function()
        return WebSocket.connect(Fluid.Config.Host)
    end)
    if ok and result then
        socket = result
        warned = false
        print("[Fluid] connected to the app")
        socket.OnClose:Connect(function()
            socket = nil
        end)
        socket.OnMessage:Connect(onMessage)
    elseif not warned then
        warned = true
        warn("[Fluid] app not found. Open Fluid.exe and keep it running, it reconnects on its own. (" .. tostring(result) .. ")")
    end
end

task.spawn(function()
    while Fluid.Running do
        if not socket then
            connect()
        end
        task.wait(2)
    end
end)

local function round(value)
    return math.floor(value * 10 + 0.5) / 10
end

local function interval()
    local rate = Fluid.Config.SendRate
    if type(rate) == "number" and rate > 0 then
        return 1 / rate
    end
    return 1 / (Fluid.Hz * 1.1)
end

local function resolveFolder(path)
    local node = workspace
    for part in string.gmatch(path, "[^%.]+") do
        if part ~= "workspace" and part ~= "Workspace" then
            node = node:FindFirstChild(part)
            if not node then
                return nil
            end
        end
    end
    return node
end

local function getFolder(path)
    local now = os.clock()
    if folderCache.path ~= path or now - folderCache.stamp > 1 or (folderCache.node and not folderCache.node.Parent) then
        folderCache.path = path
        folderCache.node = resolveFolder(path)
        folderCache.stamp = now
    end
    return folderCache.node
end

local function isSelf(model, camera)
    if model == lp.Character then
        return true
    end
    local subject = camera.CameraSubject
    if subject and (subject == model or subject:IsDescendantOf(model)) then
        return true
    end
    if model.Name == lp.Name or model.Name == tostring(lp.UserId) then
        return true
    end
    return false
end

local function labelFor(model, player)
    if player then
        return player.DisplayName
    end
    local id = tonumber(model.Name)
    if id then
        local found = Players:GetPlayerByUserId(id)
        if found then
            return found.DisplayName
        end
    end
    local attribute = model:GetAttribute("DisplayName")
    if attribute then
        return tostring(attribute)
    end
    return model.Name
end

local function modelInfo(model)
    local humanoid = model:FindFirstChildOfClass("Humanoid")
    local health = 1
    if humanoid then
        if humanoid.Health <= 0 then
            return nil
        end
        if humanoid.MaxHealth > 0 then
            health = humanoid.Health / humanoid.MaxHealth
        end
    end
    local ok, cframe, size = pcall(function()
        return model:GetBoundingBox()
    end)
    if not ok then
        return nil
    end
    return cframe.Position, size.Y, health
end

local function collect(now)
    local camera = workspace.CurrentCamera
    if not camera then
        return nil
    end
    local config = Fluid.Config
    local viewport = camera.ViewportSize
    local mouse = UIS:GetMouseLocation()
    local frame = {
        vw = viewport.X,
        vh = viewport.Y,
        t = now,
        mx = round(mouse.X),
        my = round(mouse.Y),
        p = {},
    }
    if not config.ESP then
        return frame
    end
    local cameraPosition = camera.CFrame.Position
    local seen = {}

    local function consider(model, player)
        if seen[model] then
            return
        end
        seen[model] = true
        if isSelf(model, camera) then
            return
        end
        if config.TeamCheck and player and player.Team ~= nil and player.Team == lp.Team then
            return
        end
        local position, height, health = modelInfo(model)
        if not position then
            return
        end
        local distance = (cameraPosition - position).Magnitude
        if distance > config.MaxDistance then
            return
        end
        local half = Vector3.new(0, height / 2, 0)
        local top, onScreen = camera:WorldToViewportPoint(position + half)
        local bottom = camera:WorldToViewportPoint(position - half)
        if not onScreen or top.Z <= 0 then
            return
        end
        local boxHeight = math.abs(bottom.Y - top.Y)
        frame.p[#frame.p + 1] = {
            i = player and ("u" .. player.UserId) or ("m" .. model.Name),
            n = labelFor(model, player),
            x = round(top.X),
            y = round(top.Y),
            w = round(boxHeight / 2),
            h = round(boxHeight),
            d = math.floor(distance),
            hp = math.floor(health * 100 + 0.5) / 100,
        }
    end

    if config.Source ~= "Folder" then
        for _, player in ipairs(Players:GetPlayers()) do
            if player ~= lp and player.Character then
                consider(player.Character, player)
            end
        end
    end
    if config.Source ~= "Players" then
        local folder = getFolder(config.Folder)
        if folder then
            for _, child in ipairs(folder:GetChildren()) do
                if child:IsA("Model") then
                    consider(child, nil)
                end
            end
        end
    end
    return frame
end

pcall(function()
    RunService:UnbindFromRenderStep("FluidSend")
end)
RunService:BindToRenderStep("FluidSend", Enum.RenderPriority.Last.Value, function()
    if not socket then
        return
    end
    local now = os.clock()
    if now < nextSend then
        return
    end
    local step = interval()
    nextSend = math.max(nextSend + step, now - step)
    local frame = collect(now)
    if frame then
        pcall(function()
            socket:Send(HttpService:JSONEncode(frame))
        end)
    end
end)

function Fluid.SetFov(radius)
    Fluid.Config.FOVRadius = radius
end

function Fluid.Stop()
    Fluid.Running = false
    pcall(function()
        RunService:UnbindFromRenderStep("FluidSend")
    end)
    if socket then
        pcall(function()
            socket:Close()
        end)
    end
    env.Fluid = nil
end

return Fluid

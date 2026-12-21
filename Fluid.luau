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
        Players = true,
        Others = true,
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
    Players = "boolean",
    Others = "boolean",
}

local CONTAINER_WORDS = { "char", "player", "entit", "fighter", "avatar" }

local socket
local warned = false
local nextSend = 0
local registry = {}
local connections = {}
local lastCharacter
local lastMe = 0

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
        lastCharacter = nil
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

local function isContainer(instance)
    if not instance or instance == workspace then
        return false
    end
    local name = string.lower(instance.Name)
    for _, word in ipairs(CONTAINER_WORDS) do
        if string.find(name, word, 1, true) then
            return instance:IsA("Folder") or instance:IsA("Model")
        end
    end
    return false
end

local function register(model)
    if model and model ~= workspace and model:IsA("Model") then
        registry[model] = true
    end
end

local function inspect(instance)
    if instance:IsA("Humanoid") then
        register(instance.Parent)
    elseif instance.Name == "HumanoidRootPart" then
        register(instance.Parent)
    elseif instance:IsA("Model") and isContainer(instance.Parent) and not instance:FindFirstChildOfClass("Folder") then
        register(instance)
    end
end

task.spawn(function()
    local count = 0
    for _, instance in ipairs(workspace:GetDescendants()) do
        if not Fluid.Running then
            return
        end
        inspect(instance)
        count = count + 1
        if count % 3000 == 0 then
            task.wait()
        end
    end
end)

connections[#connections + 1] = workspace.DescendantAdded:Connect(inspect)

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

    local owned = {}
    for _, player in ipairs(Players:GetPlayers()) do
        if player.Character then
            owned[player.Character] = true
            if config.Players and player ~= lp then
                consider(player.Character, player)
            end
        end
    end
    if config.Others then
        for model in pairs(registry) do
            if not model:IsDescendantOf(workspace) then
                registry[model] = nil
            elseif not owned[model] then
                consider(model, nil)
            end
        end
    end
    return frame
end

local function hull(points)
    table.sort(points, function(a, b)
        if a[1] == b[1] then
            return a[2] < b[2]
        end
        return a[1] < b[1]
    end)
    local function cross(o, a, b)
        return (a[1] - o[1]) * (b[2] - o[2]) - (a[2] - o[2]) * (b[1] - o[1])
    end
    local lower = {}
    for _, point in ipairs(points) do
        while #lower >= 2 and cross(lower[#lower - 1], lower[#lower], point) <= 0 do
            table.remove(lower)
        end
        lower[#lower + 1] = point
    end
    local upper = {}
    for i = #points, 1, -1 do
        local point = points[i]
        while #upper >= 2 and cross(upper[#upper - 1], upper[#upper], point) <= 0 do
            table.remove(upper)
        end
        upper[#upper + 1] = point
    end
    table.remove(lower)
    table.remove(upper)
    for _, point in ipairs(upper) do
        lower[#lower + 1] = point
    end
    return lower
end

local function hex(color)
    return string.format("#%02x%02x%02x", math.floor(color.R * 255 + 0.5), math.floor(color.G * 255 + 0.5), math.floor(color.B * 255 + 0.5))
end

local function snapshot(character)
    local root = character:FindFirstChild("HumanoidRootPart") or character.PrimaryPart
    if not root then
        return nil
    end
    local origin = root.CFrame
    local parts = {}
    for _, part in ipairs(character:GetDescendants()) do
        if #parts >= 70 then
            break
        end
        if part:IsA("BasePart") and part.Transparency < 0.95 and part.Name ~= "HumanoidRootPart" then
            local corners = {}
            for _, sx in ipairs({ -1, 1 }) do
                for _, sy in ipairs({ -1, 1 }) do
                    for _, sz in ipairs({ -1, 1 }) do
                        local local_ = origin:ToObjectSpace(part.CFrame * CFrame.new(sx * part.Size.X / 2, sy * part.Size.Y / 2, sz * part.Size.Z / 2))
                        corners[#corners + 1] = { -local_.Position.X, local_.Position.Y }
                    end
                end
            end
            local shape = hull(corners)
            local flat = {}
            for _, point in ipairs(shape) do
                flat[#flat + 1] = math.floor(point[1] * 100 + 0.5) / 100
                flat[#flat + 1] = math.floor(point[2] * 100 + 0.5) / 100
            end
            local kind = "box"
            local ok, isBall = pcall(function()
                return part:IsA("Part") and part.Shape == Enum.PartType.Ball
            end)
            if ok and isBall then
                kind = "ball"
            elseif part:IsA("MeshPart") then
                kind = "mesh"
            end
            parts[#parts + 1] = {
                n = part.Name,
                k = kind,
                c = hex(part.Color),
                z = math.floor(origin:ToObjectSpace(part.CFrame).Position.Z * 100 + 0.5) / 100,
                p = flat,
            }
        end
    end
    return parts
end

local function sendMe(now)
    local character = lp.Character
    if not socket or not character then
        return
    end
    if character == lastCharacter and now - lastMe < 4 then
        return
    end
    local ok, parts = pcall(snapshot, character)
    if not ok or not parts then
        return
    end
    lastCharacter = character
    lastMe = now
    pcall(function()
        socket:Send(HttpService:JSONEncode({ me = { id = lp.UserId, name = lp.DisplayName, parts = parts } }))
    end)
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
    sendMe(now)
end)

function Fluid.SetFov(radius)
    Fluid.Config.FOVRadius = radius
end

function Fluid.Stop()
    Fluid.Running = false
    pcall(function()
        RunService:UnbindFromRenderStep("FluidSend")
    end)
    for _, connection in ipairs(connections) do
        pcall(function()
            connection:Disconnect()
        end)
    end
    if socket then
        pcall(function()
            socket:Close()
        end)
    end
    env.Fluid = nil
end

return Fluid

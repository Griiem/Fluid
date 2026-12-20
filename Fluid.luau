--[[
    Fluid - lado Lua
    Coleta posicao dos jogadores + FOV e manda pro overlay externo (FluidOverlay.exe).
    Nada e desenhado dentro do Roblox, entao o OBS nao ve nada.

    Uso: loadstring(game:HttpGet("https://raw.githubusercontent.com/Griiem/Fluid/refs/heads/main/Fluid.luau"))()
    Controle: getgenv().Fluid.Config.ESP = false, getgenv().Fluid.SetFov(150), getgenv().Fluid.Stop()
    Config.SendRate: "auto" (padrao, acompanha os Hz da tela) ou um numero.
    Config.Predict: 1 = previsao de movimento ligada, 0 = desligada.
]]

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UIS = game:GetService("UserInputService")
local HttpService = game:GetService("HttpService")

local lp = Players.LocalPlayer
local env = (getgenv and getgenv()) or _G

-- reexecutar = reiniciar limpo
if env.Fluid and env.Fluid.Stop then pcall(env.Fluid.Stop) end

local Fluid = {
    Config = {
        Host = "ws://127.0.0.1:8765",
        ESP = true,
        Names = true,
        Distance = true,
        TeamCheck = false,
        MaxDistance = 1500,
        FOV = true,
        FOVRadius = 120,    -- em pixels, a partir do mouse
        SendRate = "auto",  -- "auto" = Hz da tela (o overlay informa) | ou um numero fixo
        Predict = 1,        -- 0 desliga a previsao de movimento no overlay
    },
    Hz = 60,                -- atualizado pelo overlay
    Running = true,
}
env.Fluid = Fluid

local socket
local warned = false
local nextSend = 0

local function connect()
    local ok, s = pcall(function()
        return WebSocket.connect(Fluid.Config.Host)
    end)
    if ok and s then
        socket = s
        warned = false
        print("[Fluid] conectado ao overlay")
        socket.OnClose:Connect(function() socket = nil end)
        -- o overlay informa os Hz do monitor onde o Roblox esta
        socket.OnMessage:Connect(function(msg)
            local good, d = pcall(function() return HttpService:JSONDecode(msg) end)
            if good and type(d) == "table" and type(d.hz) == "number" and d.hz >= 30 then
                Fluid.Hz = d.hz
            end
        end)
    else
        if not warned then
            warned = true
            warn("[Fluid] overlay nao encontrado. Abra o FluidOverlay.exe e deixe aberto; reconecto sozinho. (" .. tostring(s) .. ")")
        end
    end
end

-- reconecta sozinho se o overlay ainda nao estiver aberto
task.spawn(function()
    while Fluid.Running do
        if not socket then connect() end
        task.wait(2)
    end
end)

local function round(n) return math.floor(n * 10 + 0.5) / 10 end

local function interval()
    local r = Fluid.Config.SendRate
    if type(r) == "number" and r > 0 then return 1 / r end
    return 1 / (Fluid.Hz * 1.1) -- um pouco acima dos Hz da tela, pra nao perder quadros
end

local function collect(now)
    local cam = workspace.CurrentCamera
    if not cam then return nil end
    local vs = cam.ViewportSize
    local cfg = Fluid.Config
    local frame = { vw = vs.X, vh = vs.Y, t = now, pr = cfg.Predict, p = {} }

    if cfg.FOV then
        local m = UIS:GetMouseLocation() -- ja em coordenadas de viewport
        frame.fov = { x = round(m.X), y = round(m.Y), r = cfg.FOVRadius }
    end

    if cfg.ESP then
        local myChar = lp.Character
        local myRoot = myChar and myChar:FindFirstChild("HumanoidRootPart")
        for _, plr in ipairs(Players:GetPlayers()) do
            if plr ~= lp and not (cfg.TeamCheck and plr.Team == lp.Team) then
                local char = plr.Character
                local root = char and char:FindFirstChild("HumanoidRootPart")
                local hum = char and char:FindFirstChildOfClass("Humanoid")
                if root and hum and hum.Health > 0 then
                    local dist = myRoot and (myRoot.Position - root.Position).Magnitude or 0
                    if dist <= cfg.MaxDistance then
                        local top, onTop = cam:WorldToViewportPoint(root.Position + Vector3.new(0, 3, 0))
                        local bot = cam:WorldToViewportPoint(root.Position - Vector3.new(0, 3.5, 0))
                        if onTop and top.Z > 0 then
                            local h = math.abs(bot.Y - top.Y)
                            frame.p[#frame.p + 1] = {
                                i = plr.UserId,
                                n = cfg.Names and plr.DisplayName or "",
                                x = round(top.X), y = round(top.Y),
                                w = round(h / 2), h = round(h),
                                d = cfg.Distance and math.floor(dist) or -1,
                            }
                        end
                    end
                end
            end
        end
    end
    return frame
end

-- prioridade "Last": roda DEPOIS da camera atualizar, entao a projecao bate com o quadro que sera mostrado
pcall(function() RunService:UnbindFromRenderStep("FluidSend") end)
RunService:BindToRenderStep("FluidSend", Enum.RenderPriority.Last.Value, function()
    if not socket then return end
    local now = os.clock()
    if now < nextSend then return end
    local step = interval()
    nextSend = math.max(nextSend + step, now - step) -- mantem o ritmo medio sem acumular atraso
    local frame = collect(now)
    if frame then
        pcall(function() socket:Send(HttpService:JSONEncode(frame)) end)
    end
end)

function Fluid.SetFov(r) Fluid.Config.FOVRadius = r end

function Fluid.Stop()
    Fluid.Running = false
    pcall(function() RunService:UnbindFromRenderStep("FluidSend") end)
    if socket then pcall(function() socket:Close() end) end
    env.Fluid = nil
end

return Fluid

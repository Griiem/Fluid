# Fluid

Streamer mode pro Roblox: o ESP e o FOV aparecem só pra você; o OBS grava o jogo limpo.

```
Roblox (Lua) ──WebSocket localhost──▶ FluidOverlay.exe ──▶ janela transparente
                                                          excluída da captura
```

Nada é desenhado dentro do Roblox. O Lua só envia posições; o `FluidOverlay.exe` desenha
numa janela própria que o Windows exclui da captura (`WDA_EXCLUDEFROMCAPTURE`).

## Pra usar (sem Python, sem terminal)

1. Baixe `FluidOverlay.exe` na aba **Releases** e abra. Deixe a janela do console aberta.
2. Abra o Roblox em **modo janela** ou **janela sem bordas** (não use tela cheia exclusiva).
3. No executor (precisa de suporte a `WebSocket.connect`):
   ```lua
   loadstring(game:HttpGet("https://raw.githubusercontent.com/Griiem/Fluid/refs/heads/main/Fluid.luau"))()
   ```
4. Controle em tempo real:
   ```lua
   getgenv().Fluid.Config.ESP = false
   getgenv().Fluid.SetFov(150)
   getgenv().Fluid.Config.SendRate = 30
   getgenv().Fluid.Stop()
   ```

## OBS

Funciona com Captura de Janela no método automático (WGC) e com Captura de Tela.
Requer Windows 10 versão 2004+ ou Windows 11.
O overlay só desenha com o Roblox em foco.

## Rodar pelo código-fonte

```
pip install -r requirements.txt
python overlay/overlay.py          # normal
python overlay/overlay.py --test   # desenha uma caixa e um FOV de teste
```

## Gerar o .exe

- Local: `build.bat` → `dist\FluidOverlay.exe`
- Automático: crie uma tag (`git tag v0.2.0 && git push --tags`) e o GitHub Actions publica o
  `.exe` na aba Releases.

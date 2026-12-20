# Fluid

Streamer mode pro Roblox: o ESP e o FOV aparecem só pra você; o OBS grava o jogo limpo.

## Como funciona

```
Roblox (Lua) ──WebSocket localhost──▶ overlay.py ──▶ janela transparente
                                                     excluída da captura
```

Nada é desenhado dentro do Roblox. O `lua/fluid.lua` só manda posições; o `overlay/overlay.py`
desenha numa janela própria que o Windows exclui de qualquer captura (`WDA_EXCLUDEFROMCAPTURE`).

## Instalar

```
pip install websockets
```

## Usar

1. Abra o Roblox em **modo janela** ou **janela sem bordas** (não use tela cheia exclusiva).
2. `python overlay/overlay.py`
3. No executor:
   ```lua
   loadstring(game:HttpGet("https://raw.githubusercontent.com/SEU_USUARIO/Fluid/main/lua/fluid.lua"))()
   ```
4. Controle em tempo real:
   ```lua
   getgenv().Fluid.Config.ESP = false
   getgenv().Fluid.SetFov(150)
   getgenv().Fluid.Stop()
   ```

## Testar se o OBS não vê (1 minuto)

1. `python overlay/overlay.py --test` (desenha uma caixa e um círculo fixos)
2. No OBS, adicione **Captura de Tela** (ou Captura de Janela) e confira o preview.
3. Você vê o desenho no monitor; o OBS não deve mostrar nada.

## Requisitos

Windows 10 versão 2004+ ou Windows 11 (a exclusão da captura não existe em versões antigas).

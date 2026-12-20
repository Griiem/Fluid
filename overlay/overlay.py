"""
Fluid - overlay externo (Windows 10 2004+ / Windows 11)

Janela transparente, sempre no topo, sem receber cliques e EXCLUIDA da captura
(SetWindowDisplayAffinity + WDA_EXCLUDEFROMCAPTURE). Voce ve; OBS/print/Discord nao.

    pip install websockets
    python overlay.py          # modo normal: segue a janela do Roblox
    python overlay.py --test   # desenha caixa + FOV de teste (pra checar o OBS)

Roblox precisa estar em modo janela ou janela sem bordas (nao tela cheia exclusiva).
"""
import asyncio
import ctypes
import json
import sys
import threading
import time
import tkinter as tk
from ctypes import wintypes

user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor: pixels reais
except Exception:
    user32.SetProcessDPIAware()

# declarar tipos evita truncar ponteiros em Python 64-bit
HWND = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = HWND
user32.GetClientRect.argtypes = [HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetForegroundWindow.restype = HWND
user32.GetAncestor.argtypes = [HWND, wintypes.UINT]
user32.GetAncestor.restype = HWND
user32.SetWindowDisplayAffinity.argtypes = [HWND, wintypes.DWORD]
user32.SetWindowDisplayAffinity.restype = wintypes.BOOL
user32.GetWindowDisplayAffinity.argtypes = [HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowDisplayAffinity.restype = wintypes.BOOL
user32.GetWindowLongPtrW.argtypes = [HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.GetClassNameW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
GA_ROOT = 2

HOST, PORT = "127.0.0.1", 8765
KEY = "#010101"  # cor que vira transparente
WDA_EXCLUDEFROMCAPTURE = 0x11
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW = 0x80000, 0x20, 0x80

TEST = "--test" in sys.argv

state = {"frame": None, "count": 0, "seq": 0, "t": 0.0}
lock = threading.Lock()


# ---------- servidor WebSocket (recebe do Lua) ----------
async def handler(ws):
    try:
        origin = ws.request.headers.get("Origin")
    except Exception:
        origin = "?"
    print(f"[Fluid] Lua CONECTADO (origin={origin})")
    try:
        async for msg in ws:
            try:
                data = json.loads(msg)
            except ValueError:
                continue
            with lock:
                state["frame"] = data
                state["count"] += 1
                state["seq"] += 1
                state["t"] = time.monotonic()
    finally:
        print("[Fluid] Lua desconectado")


def run_server():
    try:
        import websockets

        async def main():
            async with websockets.serve(handler, HOST, PORT):
                print(f"[Fluid] SERVIDOR NO AR em ws://{HOST}:{PORT}")
                await asyncio.Future()

        asyncio.run(main())
    except Exception as e:
        print(f"[Fluid] ERRO ao subir o servidor: {e!r}")
        print("        (porta ocupada? rode: pip install -r requirements.txt)")


# ---------- janela do Roblox ----------
def roblox_rect():
    """(x, y, w, h, em_foco) da area cliente do Roblox, ou None."""
    hwnd = user32.FindWindowW(None, "Roblox")
    if not hwnd:
        return None
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    focused = user32.GetForegroundWindow() == hwnd
    return pt.x, pt.y, rc.right, rc.bottom, focused


# ---------- overlay ----------
class Overlay:
    def __init__(self):
        self.root = tk.Tk()
        r = self.root
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        r.attributes("-transparentcolor", KEY)
        r.configure(bg=KEY)
        self.canvas = tk.Canvas(r, bg=KEY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        r.title("FluidOverlay")
        r.geometry("800x600+50+50")
        r.update()
        # janela de nivel superior (winfo_id e uma filha; a afinidade so vale na raiz)
        self.hwnd = user32.GetAncestor(r.winfo_id(), GA_ROOT) or r.winfo_id()
        ex = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongPtrW(
            self.hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
        )
        self.apply_affinity(verbose=True)
        self.geo = None
        self.tick_count = 0
        # objetos do canvas reaproveitados (sem apagar/recriar a cada quadro)
        self.rects, self.texts, self.fov_id = [], [], None
        self.drawn = False
        self.last_key = None

    def apply_affinity(self, verbose=False):
        """Aplica e le de volta: so imprime OK se o Windows realmente guardou o valor."""
        user32.SetWindowDisplayAffinity(self.hwnd, WDA_EXCLUDEFROMCAPTURE)
        got = wintypes.DWORD(0)
        user32.GetWindowDisplayAffinity(self.hwnd, ctypes.byref(got))
        ok = got.value == WDA_EXCLUDEFROMCAPTURE
        if verbose:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(self.hwnd, buf, 256)
            print(f"hwnd=0x{int(self.hwnd):X} classe={buf.value} afinidade=0x{got.value:X}")
            print("Excluido da captura:", "CONFIRMADO" if ok else "NAO APLICOU (Windows < 10 2004?)")
        return ok

    def sync_window(self):
        rect = roblox_rect()
        if TEST:
            return (50, 50, 800, 600, True)
        if not rect:
            return None
        x, y, w, h, focused = rect
        geo = (x, y, w, h)
        if geo != self.geo:
            self.root.geometry(f"{w}x{h}+{x}+{y}")
            self.geo = geo
        return rect

    def hide_all(self):
        c = self.canvas
        for i in self.rects + self.texts + ([self.fov_id] if self.fov_id else []):
            c.itemconfigure(i, state="hidden")
        self.drawn = False
        self.last_key = None

    def draw(self, rect):
        if not rect or not rect[4]:  # so desenha com o Roblox em foco
            if self.drawn:
                self.hide_all()
            return
        _, _, w, h, _ = rect
        if TEST:
            frame = {"vw": w, "vh": h, "fov": {"x": w // 2, "y": h // 2, "r": 120},
                     "p": [{"n": "TESTE", "x": w // 2, "y": 150, "w": 60, "h": 120, "d": 42}]}
            seq = 0
        else:
            with lock:
                frame, seq, t = state["frame"], state["seq"], state["t"]
            if time.monotonic() - t > 0.3:  # Lua parou de mandar: nao deixa desenho congelado
                if self.drawn:
                    self.hide_all()
                return
        if not isinstance(frame, dict):
            return
        key = (seq, w, h)
        if key == self.last_key:  # nada novo desde o ultimo desenho
            return
        try:
            sx, sy = w / float(frame["vw"]), h / float(frame["vh"])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            return
        self.last_key = key
        c = self.canvas

        fov = frame.get("fov")
        try:
            if isinstance(fov, dict):
                cx, cy, r = float(fov["x"]) * sx, float(fov["y"]) * sy, float(fov["r"]) * sx
                if self.fov_id is None:
                    self.fov_id = c.create_oval(0, 0, 0, 0, outline="#ffffff", width=1)
                c.coords(self.fov_id, cx - r, cy - r, cx + r, cy + r)
                c.itemconfigure(self.fov_id, state="normal")
            elif self.fov_id is not None:
                c.itemconfigure(self.fov_id, state="hidden")
        except (KeyError, TypeError, ValueError):
            pass

        players = frame.get("p")
        n = 0
        for p in (players if isinstance(players, list) else [])[:64]:
            try:
                x, y = float(p["x"]) * sx, float(p["y"]) * sy
                bw, bh = float(p["w"]) * sx, float(p["h"]) * sy
                label = str(p.get("n", "")) + (f" [{int(p['d'])}m]" if int(p.get("d", -1)) >= 0 else "")
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
            while len(self.rects) <= n:
                self.rects.append(c.create_rectangle(0, 0, 0, 0, outline="#ff3b3b", width=2, state="hidden"))
                self.texts.append(c.create_text(0, 0, fill="#ffffff", font=("Segoe UI", 9, "bold"), state="hidden"))
            c.coords(self.rects[n], x - bw / 2, y, x + bw / 2, y + bh)
            c.itemconfigure(self.rects[n], state="normal")
            c.coords(self.texts[n], x, y - 8)
            c.itemconfigure(self.texts[n], text=label, state="normal" if label.strip() else "hidden")
            n += 1
        for i in range(n, len(self.rects)):
            c.itemconfigure(self.rects[i], state="hidden")
            c.itemconfigure(self.texts[i], state="hidden")
        self.drawn = True

    def loop(self):
        self.tick_count += 1
        if self.tick_count % 120 == 0:
            self.apply_affinity()
        if not TEST and self.tick_count % 240 == 0:  # ~4s
            with lock:
                n, state["count"] = state["count"], 0
            alvo = "Roblox ENCONTRADO" if roblox_rect() else "janela 'Roblox' NAO encontrada"
            print(f"[Fluid] quadros recebidos em ~4s: {n} | {alvo}")
        self.draw(self.sync_window())
        self.root.after(16, self.loop)  # ~60 Hz, igual ao envio do Lua

    def run(self):
        self.loop()
        self.root.mainloop()


if __name__ == "__main__":
    if not TEST:
        threading.Thread(target=run_server, daemon=True).start()
        print(f"Aguardando o Lua em ws://{HOST}:{PORT} ...")
    Overlay().run()

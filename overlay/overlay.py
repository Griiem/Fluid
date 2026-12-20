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
import tkinter as tk
from ctypes import wintypes

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()  # coordenadas em pixels reais

HOST, PORT = "127.0.0.1", 8765
KEY = "#010101"  # cor que vira transparente
WDA_EXCLUDEFROMCAPTURE = 0x11
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW = 0x80000, 0x20, 0x80

TEST = "--test" in sys.argv

state = {"frame": None}
lock = threading.Lock()


# ---------- servidor WebSocket (recebe do Lua) ----------
async def handler(ws):
    async for msg in ws:
        try:
            data = json.loads(msg)
        except ValueError:
            continue
        with lock:
            state["frame"] = data


def run_server():
    import websockets

    async def main():
        async with websockets.serve(handler, HOST, PORT):
            await asyncio.Future()

    asyncio.run(main())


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
        r.geometry("800x600+50+50")
        r.update_idletasks()
        self.hwnd = user32.GetParent(r.winfo_id()) or r.winfo_id()
        # click-through + fora da barra de tarefas
        ex = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            self.hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
        )
        # o pulo do gato: invisivel pra qualquer captura
        ok = user32.SetWindowDisplayAffinity(self.hwnd, WDA_EXCLUDEFROMCAPTURE)
        print("Excluido da captura:", "OK" if ok else "FALHOU (Windows antigo?)")
        self.geo = None
        self.tick_count = 0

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

    def draw(self, rect):
        c = self.canvas
        c.delete("all")
        if not rect or not rect[4]:  # so desenha com o Roblox em foco
            return
        _, _, w, h, _ = rect
        if TEST:
            frame = {"vw": w, "vh": h, "fov": {"x": w // 2, "y": h // 2, "r": 120},
                     "p": [{"n": "TESTE", "x": w // 2, "y": 150, "w": 60, "h": 120, "d": 42}]}
        else:
            with lock:
                frame = state["frame"]
        if not frame:
            return
        sx, sy = w / frame["vw"], h / frame["vh"]

        fov = frame.get("fov")
        if fov:
            cx, cy, r = fov["x"] * sx, fov["y"] * sy, fov["r"] * sx
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#ffffff", width=1)

        for p in frame.get("p", []):
            x, y, bw, bh = p["x"] * sx, p["y"] * sy, p["w"] * sx, p["h"] * sy
            c.create_rectangle(x - bw / 2, y, x + bw / 2, y + bh, outline="#ff3b3b", width=2)
            label = p["n"] + (f" [{p['d']}m]" if p["d"] >= 0 else "")
            if label.strip():
                c.create_text(x, y - 8, text=label, fill="#ffffff", font=("Segoe UI", 9, "bold"))

    def loop(self):
        self.draw(self.sync_window())
        self.root.after(8, self.loop)  # ~120 Hz de tentativa

    def run(self):
        self.loop()
        self.root.mainloop()


if __name__ == "__main__":
    if not TEST:
        threading.Thread(target=run_server, daemon=True).start()
        print(f"Aguardando o Lua em ws://{HOST}:{PORT} ...")
    Overlay().run()

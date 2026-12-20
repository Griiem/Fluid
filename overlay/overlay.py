"""
Fluid - overlay externo (Windows 10 2004+ / Windows 11)

Janela transparente, sempre no topo, sem receber cliques e EXCLUIDA da captura
(SetWindowDisplayAffinity + WDA_EXCLUDEFROMCAPTURE). Voce ve; OBS/print/Discord nao.

    pip install websockets
    python overlay.py          # modo normal: segue a janela do Roblox
    python overlay.py --test   # alvo se mexendo rapido + FOV (testa fluidez e OBS)

- Descobre os Hz do monitor onde o Roblox esta e avisa o Lua (que passa a enviar nesse ritmo).
- Desenha nos Hz do monitor e PREVE a posicao (velocidade na tela) pra compensar a latencia.
Roblox precisa estar em modo janela ou janela sem bordas (nao tela cheia exclusiva).
"""
import asyncio
import ctypes
import json
import math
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
try:
    ctypes.windll.winmm.timeBeginPeriod(1)  # timers de ~1 ms (o padrao do Windows e ~15 ms)
except Exception:
    pass

HWND = wintypes.HWND


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                ("szDevice", wintypes.WCHAR * 32)]


class DEVMODEW(ctypes.Structure):
    _fields_ = [("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD),
                ("dmDriverVersion", wintypes.WORD), ("dmSize", wintypes.WORD),
                ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
                ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
                ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
                ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
                ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short),
                ("dmCollate", ctypes.c_short), ("dmFormName", wintypes.WCHAR * 32),
                ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
                ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
                ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
                ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
                ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
                ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
                ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)]


# declarar tipos evita truncar ponteiros em Python 64-bit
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
user32.MonitorFromWindow.argtypes = [HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HANDLE
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFOEXW)]
user32.GetMonitorInfoW.restype = wintypes.BOOL
user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DEVMODEW)]
user32.EnumDisplaySettingsW.restype = wintypes.BOOL
GA_ROOT = 2

HOST, PORT = "127.0.0.1", 8765
KEY = "#010101"  # cor que vira transparente
WDA_EXCLUDEFROMCAPTURE = 0x11
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW = 0x80000, 0x20, 0x80

TEST = "--test" in sys.argv

state = {"frame": None, "count": 0, "seq": 0, "t": 0.0, "hz": 60}
lock = threading.Lock()
clients = set()


def push_frame(data):
    with lock:
        state["frame"] = data
        state["count"] += 1
        state["seq"] += 1
        state["t"] = time.monotonic()


# ---------- servidor WebSocket (recebe do Lua, avisa os Hz) ----------
async def handler(ws):
    try:
        origin = ws.request.headers.get("Origin")
    except Exception:
        origin = "?"
    print(f"[Fluid] Lua CONECTADO (origin={origin})")
    clients.add(ws)
    try:
        await ws.send(json.dumps({"hz": state["hz"]}))
        async for msg in ws:
            try:
                data = json.loads(msg)
            except ValueError:
                continue
            if isinstance(data, dict):
                push_frame(data)
    finally:
        clients.discard(ws)
        print("[Fluid] Lua desconectado")


async def hz_pusher():
    """Se o monitor mudar (ou o Roblox for pra outro monitor), avisa o Lua."""
    last = None
    while True:
        await asyncio.sleep(0.5)
        hz = state["hz"]
        if hz != last:
            last = hz
            for c in list(clients):
                try:
                    await c.send(json.dumps({"hz": hz}))
                except Exception:
                    pass


def run_server():
    try:
        import websockets

        async def main():
            async with websockets.serve(handler, HOST, PORT):
                print(f"[Fluid] SERVIDOR NO AR em ws://{HOST}:{PORT}")
                await hz_pusher()

        asyncio.run(main())
    except Exception as e:
        print(f"[Fluid] ERRO ao subir o servidor: {e!r}")
        print("        (porta ocupada? rode: pip install -r requirements.txt)")


# ---------- Windows ----------
def find_roblox():
    return user32.FindWindowW(None, "Roblox")


def client_rect(hwnd):
    """(x, y, w, h, em_foco) da area cliente da janela, ou None."""
    rc = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rc)):
        return None
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, rc.right, rc.bottom, user32.GetForegroundWindow() == hwnd


def monitor_hz(hwnd):
    """Taxa de atualizacao (Hz) do monitor onde a janela esta. 60 se nao conseguir ler."""
    try:
        mon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(mi)
        if not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return 60
        dm = DEVMODEW()
        dm.dmSize = ctypes.sizeof(dm)
        if not user32.EnumDisplaySettingsW(mi.szDevice, 0xFFFFFFFF, ctypes.byref(dm)):
            return 60
        hz = int(dm.dmDisplayFrequency)
        return max(30, min(hz, 500)) if hz > 1 else 60
    except Exception:
        return 60


# ---------- previsao de movimento ----------
class Predictor:
    """Estima a velocidade de cada item na tela e projeta a posicao pra frente.
    Compensa a latencia (Lua -> socket -> janela -> monitor)."""

    def __init__(self):
        self.tracks = {}   # chave -> (posicao, velocidade), tuplas de 4 floats
        self.t_lua = 0.0   # relogio do Lua do ultimo quadro (so diferencas importam)
        self.t_recv = 0.0  # relogio local de quando o quadro chegou

    def feed(self, data, t_lua, t_recv, jump_limit):
        dt = t_lua - self.t_lua if self.t_lua else 0.0
        new = {}
        for k, p in data.items():
            old = self.tracks.get(k)
            if old and 0.0005 < dt < 0.25 and all(abs(a - b) <= jump_limit for a, b in zip(p, old[0])):
                v = tuple(0.6 * ((a - b) / dt) + 0.4 * o for a, b, o in zip(p, old[0], old[1]))
            else:  # item novo, pausa longa ou teleporte: sem velocidade
                v = (0.0, 0.0, 0.0, 0.0)
            new[k] = (p, v)
        self.tracks = new
        self.t_lua, self.t_recv = t_lua, t_recv

    def at(self, key, ahead):
        p, v = self.tracks[key]
        return tuple(a + b * ahead for a, b in zip(p, v))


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
        self.init_state()
        self.update_hz()
        print(f"[Fluid] monitor: {self.hz} Hz")

    def init_state(self):
        self.geo = None
        self.rect = None
        self.rb_hwnd = None
        self.hz = 60
        self.pred = Predictor()
        self.meta = {}
        self.vw = self.vh = 1.0
        self.pr = 1.0
        self.seq_fed = -1
        self.rects, self.texts, self.fov_id = [], [], None
        self.drawn = False
        self.next_draw = 0.0
        self.t_rect = self.t_hz = self.t_aff = self.t_stat = 0.0
        self.n_draw = 0
        self.fake_t = 0.0

    def apply_affinity(self, verbose=False):
        """Aplica e le de volta: so confirma se o Windows realmente guardou o valor."""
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

    def update_hz(self):
        self.hz = monitor_hz(self.rb_hwnd or self.hwnd)
        state["hz"] = self.hz

    def sync_window(self):
        if TEST:
            return (50, 50, 800, 600, True)
        self.rb_hwnd = find_roblox() or None
        if not self.rb_hwnd:
            return None
        rect = client_rect(self.rb_hwnd)
        if not rect:
            return None
        x, y, w, h, _ = rect
        if (x, y, w, h) != self.geo:
            self.root.geometry(f"{w}x{h}+{x}+{y}")
            self.geo = (x, y, w, h)
        return rect

    # --- modo teste: simula o Lua a 60 q/s com um alvo rapido ---
    def fake_lua(self, now, w, h):
        if now - self.fake_t < 1 / 60:
            return
        self.fake_t = now
        push_frame({"vw": w, "vh": h, "t": now, "pr": 1,
                    "fov": {"x": w / 2, "y": h / 2, "r": 120},
                    "p": [{"i": 1, "n": "TESTE", "x": w / 2 + 0.3 * w * math.sin(now * 3),
                           "y": h / 2 - 100 + 60 * math.sin(now * 5), "w": 60, "h": 120, "d": 42}]})

    # --- recebe um quadro novo: valida e alimenta o previsor ---
    def ingest(self, frame, t_recv):
        try:
            vw, vh = float(frame["vw"]), float(frame["vh"])
            if vw <= 0 or vh <= 0:
                return
            t_lua = float(frame.get("t", t_recv))
            pr = max(0.0, min(1.5, float(frame.get("pr", 1))))
            data, meta = {}, {}
            fov = frame.get("fov")
            if isinstance(fov, dict):
                data["fov"] = (float(fov["x"]), float(fov["y"]), float(fov["r"]), 0.0)
            players = frame.get("p")
            for p in (players if isinstance(players, list) else [])[:64]:
                try:
                    key = "p%s" % p.get("i", p.get("n", len(data)))
                    data[key] = (float(p["x"]), float(p["y"]), float(p["w"]), float(p["h"]))
                    d = int(p.get("d", -1))
                    meta[key] = str(p.get("n", "")) + (f" [{d}m]" if d >= 0 else "")
                except (KeyError, TypeError, ValueError, AttributeError):
                    continue
        except (KeyError, TypeError, ValueError, AttributeError):
            return
        self.vw, self.vh, self.pr, self.meta = vw, vh, pr, meta
        self.pred.feed(data, t_lua, t_recv, 0.35 * vw)

    def hide_all(self):
        c = self.canvas
        for i in self.rects + self.texts + ([self.fov_id] if self.fov_id else []):
            c.itemconfigure(i, state="hidden")
        self.drawn = False

    def render(self, rect, now):
        if not rect or not rect[4]:  # so desenha com o Roblox em foco
            if self.drawn:
                self.hide_all()
            return False
        _, _, w, h, _ = rect
        with lock:
            seq, frame, t_recv = state["seq"], state["frame"], state["t"]
        if seq != self.seq_fed:
            self.seq_fed = seq
            if isinstance(frame, dict):
                self.ingest(frame, t_recv)
        pred = self.pred
        if not pred.tracks or time.monotonic() - pred.t_recv > 0.3:  # Lua parou: nao deixa congelado
            if self.drawn:
                self.hide_all()
            return False

        # quanto empurrar pra frente: idade do quadro + ~1 quadro de tela (latencia ate o monitor)
        ahead = min(0.05, (time.monotonic() - pred.t_recv + 1.0 / self.hz) * self.pr)
        sx, sy = w / self.vw, h / self.vh
        c = self.canvas

        if "fov" in pred.tracks:
            fx, fy, fr, _ = pred.at("fov", ahead)
            cx, cy, r = fx * sx, fy * sy, fr * sx
            if self.fov_id is None:
                self.fov_id = c.create_oval(0, 0, 0, 0, outline="#ffffff", width=1)
            c.coords(self.fov_id, cx - r, cy - r, cx + r, cy + r)
            c.itemconfigure(self.fov_id, state="normal")
        elif self.fov_id is not None:
            c.itemconfigure(self.fov_id, state="hidden")

        n = 0
        for key in pred.tracks:
            if key == "fov":
                continue
            px, py, pw, ph = pred.at(key, ahead)
            x, y, bw, bh = px * sx, py * sy, pw * sx, ph * sy
            while len(self.rects) <= n:
                self.rects.append(c.create_rectangle(0, 0, 0, 0, outline="#ff3b3b", width=2, state="hidden"))
                self.texts.append(c.create_text(0, 0, fill="#ffffff", font=("Segoe UI", 9, "bold"), state="hidden"))
            c.coords(self.rects[n], x - bw / 2, y, x + bw / 2, y + bh)
            c.itemconfigure(self.rects[n], state="normal")
            label = self.meta.get(key, "")
            c.coords(self.texts[n], x, y - 8)
            c.itemconfigure(self.texts[n], text=label, state="normal" if label.strip() else "hidden")
            n += 1
        for i in range(n, len(self.rects)):
            c.itemconfigure(self.rects[i], state="hidden")
            c.itemconfigure(self.texts[i], state="hidden")
        self.drawn = True
        return True

    def loop(self):
        now = time.monotonic()
        if now >= self.next_draw:
            period = 1.0 / max(30, min(self.hz, 360))
            self.next_draw = max(self.next_draw + period, now - period)  # mantem o ritmo, sem acumular atraso
            if now - self.t_rect > 0.05:
                self.rect, self.t_rect = self.sync_window(), now
            if TEST and self.rect:
                self.fake_lua(now, self.rect[2], self.rect[3])
            if self.render(self.rect, now):
                self.n_draw += 1
            if now - self.t_hz > 1.0:
                self.t_hz = now
                self.update_hz()
            if now - self.t_aff > 2.0:
                self.t_aff = now
                self.apply_affinity()
            if now - self.t_stat > 4.0:
                dt, self.t_stat = (now - self.t_stat) if self.t_stat else 4.0, now
                with lock:
                    n, state["count"] = state["count"], 0
                drawn, self.n_draw = self.n_draw, 0
                alvo = "Roblox ENCONTRADO" if self.rb_hwnd or TEST else "janela 'Roblox' NAO encontrada"
                print(f"[Fluid] tela {self.hz} Hz | Lua->overlay {n / dt:.0f} q/s | "
                      f"desenho {drawn / dt:.0f} q/s | {alvo}")
        self.root.after(1, self.loop)

    def run(self):
        self.loop()
        self.root.mainloop()


if __name__ == "__main__":
    if not TEST:
        threading.Thread(target=run_server, daemon=True).start()
        print(f"Aguardando o Lua em ws://{HOST}:{PORT} ...")
    Overlay().run()

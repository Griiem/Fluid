import asyncio
import json
import threading
import time


class Bridge:
    def __init__(self, port=8765):
        self.host = "127.0.0.1"
        self.port = port
        self.lock = threading.Lock()
        self.frame = None
        self.seq = 0
        self.stamp = 0.0
        self.count = 0
        self.hz = 60
        self.cfg = {}
        self.me = None
        self.me_seq = 0
        self.clients = set()
        self.loop = None
        self.error = ""
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()

    def connected(self):
        return len(self.clients)

    def push(self, data):
        with self.lock:
            self.frame = data
            self.seq += 1
            self.count += 1
            self.stamp = time.monotonic()

    def snapshot(self):
        with self.lock:
            return self.seq, self.frame, self.stamp

    def take_count(self):
        with self.lock:
            value, self.count = self.count, 0
        return value

    def set_cfg(self, cfg):
        self.cfg = dict(cfg)
        self.broadcast({"cfg": self.cfg})

    def broadcast(self, payload):
        loop = self.loop
        if loop is None or not self.clients:
            return
        try:
            asyncio.run_coroutine_threadsafe(self.send_all(json.dumps(payload)), loop)
        except RuntimeError:
            pass

    async def send_all(self, text):
        for client in list(self.clients):
            try:
                await client.send(text)
            except Exception:
                pass

    async def handler(self, ws):
        self.clients.add(ws)
        try:
            await ws.send(json.dumps({"hz": self.hz, "cfg": self.cfg}))
            async for message in ws:
                try:
                    data = json.loads(message)
                except ValueError:
                    continue
                if not isinstance(data, dict):
                    continue
                if "me" in data:
                    self.me = data["me"]
                    self.me_seq += 1
                else:
                    self.push(data)
        finally:
            self.clients.discard(ws)

    async def pusher(self):
        last = None
        while True:
            await asyncio.sleep(0.5)
            if self.hz != last:
                last = self.hz
                await self.send_all(json.dumps({"hz": self.hz}))

    def run(self):
        try:
            import websockets
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)

            async def main():
                async with websockets.serve(self.handler, self.host, self.port):
                    await self.pusher()

            self.loop.run_until_complete(main())
        except Exception as error:
            self.error = repr(error)

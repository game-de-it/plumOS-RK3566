"""Isolated official Muse setup worker. stdin/stdout carry BLE frames, never log them."""
import base64
import logging
import os
import queue
import sys
import threading
import time
import types

from musegadget import config, network, pair
from musegadget.ble_framing import CHUNK_STAGGER_S

logging.disable(logging.CRITICAL)
pipe = None
lock = threading.Lock()


def out(s):
    with lock:
        print(s, flush=True)


class Transport:
    """Use the Mac peripheral in place of BlueZ. SDK owns BLE setup and credentials."""
    def __init__(self, name, on_write, on_disconnect):
        self.name = name
        self.rx = on_write
        self.lost = on_disconnect
        self.n = 23
        self.q = queue.Queue(128)

    def open(self):
        out("open " + self.name)
        if pipe.readline().strip() != "ready":
            raise RuntimeError()

    def run(self):
        def reader():
            for line in pipe:
                self.q.put(line.strip())
            self.stop()
        threading.Thread(target=reader, daemon=True).start()
        while True:
            line = self.q.get()
            if line == "stop":
                break
            if line.startswith("mtu "):
                self.n = min(517, max(23, int(line[4:])))
            elif line == "lost":
                self.lost()
                self.n = 23
            elif line.startswith("rx "):
                self.rx(base64.b64decode(line[3:], validate=True))

    def mtu(self):
        return self.n

    def send_packets(self, packets):
        for i, packet in enumerate(packets):
            if i:
                time.sleep(CHUNK_STAGGER_S)
            out("tx " + base64.b64encode(packet).decode())

    def disconnect(self, delay):
        timer = threading.Timer(delay, out, args=("drop",))
        timer.daemon = True
        timer.start()

    def stop(self):
        self.q.put("stop")


def main():
    os.umask(0o077)
    token = pipe.readline(512).strip()
    os.environ[config.SDK_TOKEN_ENV] = token
    try:
        if not config.sdk_token():
            raise ValueError()
    except ValueError:
        out("invalid_sdk_token")
        return
    if not network.is_online():
        out("offline")
        return
    module = types.ModuleType("musegadget.ble_server")
    module.BleServer = Transport
    sys.modules[module.__name__] = module
    result = pair.pair(on_open=lambda win: out("window"))
    if result.outcome == pair.PairOutcome.PAIRED:
        with (config.state_dir()/config.SDK_TOKEN_FILE).open("x") as f:
            f.write(token + "\n")
            f.flush()
            os.fsync(f.fileno())
    out(result.outcome.value)


if __name__ == "__main__":
    pipe = os.fdopen(os.dup(0), "r", encoding="ascii")
    try:
        main()
    except Exception:
        out("error")

#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Handle complete handset key clicks for the raphael_speaker ALSA PCM."""
from contextlib import ExitStack
from pathlib import Path
import selectors
import struct
import subprocess

EVENT = struct.Struct("@llHHi")
KEYS = {"pm8941_resin": 114, "gpio-keys": 115}


def listen():
    with ExitStack() as stack:
        poll = stack.enter_context(selectors.DefaultSelector())
        for entry in Path("/sys/class/input").glob("event*"):
            name = (entry / "device/name").read_text().strip()
            if name in KEYS:
                device = stack.enter_context((Path("/dev/input") / entry.name).open("rb", buffering=0))
                poll.register(device, selectors.EVENT_READ, KEYS[name])
        if {item.data for item in poll.get_map().values()} != set(KEYS.values()):
            raise RuntimeError("waiting for raphael volume keys")
        pressed = set()
        dropped = set()
        while True:
            for item, _ in poll.select():
                data = item.fileobj.read(EVENT.size * 32)
                if not data:
                    raise OSError("input device disconnected")
                for _, _, kind, code, value in EVENT.iter_unpack(data):
                    if kind == 0 and code == 3:  # SYN_DROPPED
                        pressed.discard(item.fd)
                        dropped.add(item.fd)
                    elif item.fd in dropped:
                        if kind == 0 and code == 0:
                            dropped.remove(item.fd)
                    elif kind == 1 and code == item.data:
                        if value == 1:
                            pressed.add(item.fd)
                        elif value == 0 and item.fd in pressed:
                            pressed.remove(item.fd)
                            change = "1+" if code == 115 else "1-"
                            subprocess.run(["amixer", "-q", "-c", "Raphael", "sset",
                                            "Raphael Speaker", change], check=True)


if __name__ == "__main__":
    listen()

#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Apply complete Linux volume-key clicks to the two J2 CS35L41 amplifiers."""
import os
from pathlib import Path
import re
import selectors
import struct
import subprocess
import sys

KEYS = {"pm8941_resin": 114, "cmi-volume-keys": 115}
CONTROLS = ("SPK Digital PCM Volume", "RCV Digital PCM Volume")
# CS35L41 digital gain uses 1/8 dB units. Keep the board's unity gain ceiling.
UNITY = 817
STEP = 24
STATE = Path("/var/lib/cmi-volume/levels")
EVENT = struct.Struct("@llHHi")


def levels():
    values = []
    for control in CONTROLS:
        output = subprocess.check_output(
            ["amixer", "-c", "cmispeakers", "cget", "name=" + control], text=True)
        values.append(int(re.search(r"^\s*: values=(\d+)$", output, re.M)[1]))
    return values


def set_levels(values):
    for control, value in zip(CONTROLS, values, strict=True):
        subprocess.run(["amixer", "-q", "-c", "cmispeakers", "cset",
                        "name=" + control, str(value)], check=True)


def restore():
    if STATE.exists():
        values = [int(item) for item in STATE.read_text().split()]
        if len(values) != 2 or not all(0 <= item <= UNITY for item in values):
            raise ValueError("invalid saved cmi speaker levels")
        set_levels(values)


def adjust(key):
    old = levels()
    delta = STEP if key == 115 else -STEP
    new = [max(0, min(UNITY, value + delta)) for value in old]
    if new == old:
        return
    pending = STATE.with_suffix(".new")
    pending.write_text(f"{new[0]} {new[1]}\n")
    try:
        set_levels(new)
        pending.replace(STATE)
    except Exception:
        set_levels(old)
        raise
    print(f"speaker levels {new[0]} {new[1]}", flush=True)


def listen():
    pressed = set()
    resync = set()
    with selectors.DefaultSelector() as selector:
        for event in Path("/sys/class/input").glob("event*"):
            name = (event / "device/name").read_text().strip()
            if name in KEYS:
                fd = os.open("/dev/input/" + event.name, os.O_RDONLY | os.O_NONBLOCK)
                selector.register(fd, selectors.EVENT_READ, KEYS[name])
        if {item.data for item in selector.get_map().values()} != set(KEYS.values()):
            raise RuntimeError("waiting for both cmi volume keys")
        while True:
            for item, _ in selector.select():
                data = os.read(item.fd, EVENT.size * 32)
                if not data:
                    raise OSError("volume input disconnected")
                for _, _, kind, code, value in EVENT.iter_unpack(data):
                    if kind == 0 and code == 3:  # SYN_DROPPED
                        pressed.discard(item.data)
                        resync.add(item.data)
                    elif item.data in resync:
                        if kind == 0 and code == 0:
                            resync.remove(item.data)
                    elif kind == 1 and code == item.data:
                        if value == 1:
                            pressed.add(code)
                        elif value == 0 and code in pressed:
                            pressed.remove(code)
                            adjust(code)


if __name__ == "__main__":
    if sys.argv[1:] == ["--restore"]:
        restore()
    elif not sys.argv[1:]:
        listen()
    else:
        sys.exit("usage: volume-keys.py [--restore]")

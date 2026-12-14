"""Power-key screen control for the raphael Debian arm64 console."""
import fcntl
import os
from pathlib import Path
import select
import subprocess
import struct
import time

EVENT = struct.Struct("@llHHi")
KEY_POWER = 116
KEY_DISPLAYTOGGLE = 431
HOLD = 5


def screen_timeout():
    try:
        seconds = int(os.environ.get("SCREEN_TIMEOUT_SEC", "15"))
        if 1 <= seconds <= 300:
            return seconds
    except ValueError:
        pass
    print("Invalid SCREEN_TIMEOUT_SEC (1..300), using 15 seconds", flush=True)
    return 15


def key_device():
    for device in sorted(Path("/sys/class/input").glob("event*")):
        name = (device / "device/name").read_text().strip()
        if name == "pm8941_pwrkey":
            return Path("/dev/input") / device.name
    raise RuntimeError("Waiting for pm8941_pwrkey")


def set_screen(tty, fb, on):
    # TIOCLINUX locks VT blanking against console output. FBIOBLANK
    # requests a display power transition on the framebuffer.
    fcntl.ioctl(tty, 0x541C, bytes([4 if on else 14]))
    fcntl.ioctl(fb, 0x4611, 0 if on else 4)
    print("screen on" if on else "screen off", flush=True)


def run(tty, fb, key):
    timeout = screen_timeout()
    deadline = timeout if time.monotonic() < timeout else None
    set_screen(tty, fb, deadline is not None)
    # EVIOCSCLOCKID on arm64: compare kernel event times with monotonic deadlines.
    fcntl.ioctl(key, 0x400445A0, struct.pack("@i", time.CLOCK_MONOTONIC))
    pressed = None
    while True:
        timers = [t for t in (deadline, pressed + HOLD if pressed is not None else None) if t is not None]
        wait = max(0, min(timers) - time.monotonic()) if timers else None
        release = False
        if select.select([key], [], [], wait)[0]:
            sec, usec, kind, code, value = EVENT.unpack(os.read(key, EVENT.size))
            if kind != 1 or code not in (KEY_POWER, KEY_DISPLAYTOGGLE):
                continue
            now = sec + usec / 1_000_000
            if value == 1 and pressed is None:
                pressed = now
            release = value == 0 and pressed is not None
        else:
            now = time.monotonic()
        if pressed is not None and now >= pressed + HOLD:
            print("power key held 5s: requesting poweroff", flush=True)
            subprocess.run(["/usr/bin/systemctl", "--no-block", "poweroff"], check=True)
            return
        if release:
            pressed = None
            on = deadline is None
            set_screen(tty, fb, on)
            deadline = now + timeout if on else None
        elif deadline is not None and now >= deadline:
            set_screen(tty, fb, False)
            deadline = None


if __name__ == "__main__":
    with open("/dev/tty0", "rb+", buffering=0) as tty, open("/dev/fb0", "rb+", buffering=0) as fb, key_device().open("rb", buffering=0) as key:
        run(tty.fileno(), fb.fileno(), key.fileno())

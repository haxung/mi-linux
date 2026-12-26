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
HOLD = 3
HINT = b"Release POWER to shut down"
FONT = Path("/usr/local/share/raphael/menu-ascii-16x32.bin")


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
    # Lock VT blanking before changing framebuffer power.
    fcntl.ioctl(tty, 0x541C, bytes([4 if on else 14]))
    fcntl.ioctl(fb, 0x4611, 0 if on else 4)
    print("screen on" if on else "screen off", flush=True)


def show_shutdown_hint(fb):
    font = FONT.read_bytes()
    cell_width, cell_height = 16, 32
    row_bytes = cell_width // 8
    glyph_bytes = row_bytes * cell_height
    if len(font) != 95 * glyph_bytes:
        raise ValueError("unexpected U-Boot font size")

    var = bytearray(160)
    fcntl.ioctl(fb, 0x4600, var)  # FBIOGET_VSCREENINFO
    width, height, _, _, xoff, yoff, bpp = struct.unpack_from("=7I", var)
    stride = int(Path("/sys/class/graphics/fb0/stride").read_text())
    hint_width = (len(HINT) + 2) * cell_width
    if bpp != 32 or width < hint_width or height < cell_height or stride < (xoff + width) * 4:
        raise ValueError("unsupported hint framebuffer layout")
    left = (xoff + (width - hint_width) // 2) * 4
    top = yoff + (height - cell_height) // 2
    for y in range(cell_height):
        row = bytearray(hint_width * 4)
        for cell, char in enumerate(HINT, start=1):
            start = (char - 32) * glyph_bytes + y * row_bytes
            bits = int.from_bytes(font[start:start + row_bytes], "big")
            for x in range(cell_width):
                if bits & (0x8000 >> x):
                    offset = (cell * cell_width + x) * 4
                    row[offset:offset + 4] = b"\xff" * 4
        if os.pwrite(fb, row, (top + y) * stride + left) != len(row):
            raise OSError("short framebuffer write")


def run(tty, fb, key):
    timeout = screen_timeout()
    deadline = timeout if time.monotonic() < timeout else None
    set_screen(tty, fb, deadline is not None)
    # EVIOCSCLOCKID keeps input timestamps on the timer clock.
    fcntl.ioctl(key, 0x400445A0, struct.pack("@i", time.CLOCK_MONOTONIC))
    pressed = None
    shutdown_ready = False
    while True:
        hold_at = pressed + HOLD if pressed is not None and not shutdown_ready else None
        timers = [t for t in (deadline, hold_at) if t is not None]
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
        if release and now - pressed >= HOLD:
            print(f"power key released after {now - pressed:.3f}s: requesting poweroff", flush=True)
            subprocess.run(["/usr/bin/systemctl", "--no-block", "poweroff"], check=True)
            return
        if not release and hold_at is not None and now >= hold_at:
            shutdown_ready = True
            deadline = None
            try:
                set_screen(tty, fb, True)
                show_shutdown_hint(fb)
            except (OSError, ValueError) as error:
                print(f"shutdown hint: {error}", flush=True)
            else:
                print("shutdown hint shown; waiting for release", flush=True)
        if release:
            pressed = None
            on = deadline is None and not shutdown_ready
            shutdown_ready = False
            set_screen(tty, fb, on)
            deadline = now + timeout if on else None
        elif deadline is not None and now >= deadline:
            set_screen(tty, fb, False)
            deadline = None


if __name__ == "__main__":
    with open("/dev/tty0", "rb+", buffering=0) as tty, open("/dev/fb0", "rb+", buffering=0) as fb, key_device().open("rb", buffering=0) as key:
        run(tty.fileno(), fb.fileno(), key.fileno())

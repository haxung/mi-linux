#!/usr/bin/python3
"""Boot, shutdown and external USB power feedback on the raphael handset."""
from array import array
from contextlib import contextmanager
import errno
import fcntl
import math
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import time

IIO = Path("/sys/bus/iio/devices")
REGULATORS = Path("/sys/class/regulator")
ROLE = Path("/sys/class/typec/port0/power_role")
BOOT_PLAYED = Path("/run/raphael-boot-tone-played")
ROUTE = "name=QUAT_MI2S_RX Audio Mixer MultiMedia1"
MIXER = ["amixer", "-c", "Raphael"]
NOTES = {"boot": (440, 554, 659), "shutdown": (659, 554, 440),
         "plug": (660, 880), "unplug": (660, 494)}
RATE = 48000


def pcm(cue):
    samples = array("h", [0]) * (RATE // 12 * 2)
    length = RATE * 14 // 100
    for hz in NOTES[cue]:
        for i in range(length):
            envelope = min(1, i / 600, (length - 1 - i) / 1200)
            value = round(5800 * envelope * math.sin(2 * math.pi * hz * i / RATE))
            samples.extend((value, value))
        samples.extend([0] * (RATE // 32 * 2))
    if sys.byteorder != "little":
        samples.byteswap()
    return samples.tobytes()


@contextmanager
def speaker_pcm():
    state = subprocess.check_output(MIXER + ["cget", ROUTE], timeout=2, text=True)
    enable = ": values=off" in state
    if not enable and ": values=on" not in state:
        raise ValueError("unexpected speaker mixer state")
    try:
        if enable:
            subprocess.run(MIXER + ["-q", "cset", ROUTE, "on"], check=True, timeout=2)
        if Path("/etc/alsa/conf.d/70-raphael-speaker.conf").is_file():
            yield "raphael_speaker"
        else:
            yield "hw:CARD=Raphael,DEV=0"
    finally:
        if enable:
            subprocess.run(MIXER + ["-q", "cset", ROUTE, "off"], check=True, timeout=2)


def play(cue):
    previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
    try:
        with open("/run/raphael-feedback.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with speaker_pcm() as device:
                subprocess.run(["aplay", "-q", "-D", device, "-t", "raw", "-f", "S16_LE",
                                "-c", "2", "-r", str(RATE)],
                               input=pcm(cue), check=True, timeout=3)
        print(f"played {cue}", flush=True)
        return True
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"{cue}: {exc}", flush=True)
        return False
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)


def external_power():
    # The PM8150B driver's USBIN ADC reports microvolts even when ICL is zero.
    # Local OTG VBUS is also about 5 V, but originates from the phone.
    try:
        if ROLE.exists() and "[source]" in ROLE.read_text():
            return False
        for regulator in REGULATORS.glob("regulator*"):
            if (regulator / "name").read_text().strip() == "usb_vbus":
                if (regulator / "state").read_text().strip() == "enabled":
                    return False
                break
        sensor = next(IIO.glob("iio:device*/in_voltage_usbin_v_input"), None)
        if sensor is not None:
            uv = int(sensor.read_text())
            if uv >= 4_000_000:
                return True
            if 0 <= uv <= 1_000_000:
                return False
    except (OSError, ValueError):
        pass
    return None


def power_event(data):
    fields = data.split(b"\0")
    return (b"SUBSYSTEM=typec" in fields or
            (b"SUBSYSTEM=power_supply" in fields and
             b"POWER_SUPPLY_NAME=pm8150b-charger" in fields))


def monitor():
    with socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, 15) as events:
        events.bind((0, 1))  # kernel kobject uevents
        state = None
        candidate = None
        sample_at = time.monotonic()
        boot_until = sample_at + 180
        boot_at = float("inf") if BOOT_PLAYED.exists() else sample_at
        while True:
            now = time.monotonic()
            if now >= sample_at:
                reading = external_power()
                if reading is None:
                    candidate = None
                    sample_at = now + 2
                elif state is None or reading != state:
                    if candidate == reading:
                        if state is not None:
                            play("plug" if reading else "unplug")
                        else:
                            print("initial external power " + ("on" if reading else "off"), flush=True)
                        state = reading
                        candidate = None
                        sample_at = now + 30
                    else:
                        candidate = reading
                        sample_at = now + 0.25
                else:
                    candidate = None
                    sample_at = now + 30
            if now >= boot_at:
                if Path("/proc/asound/Raphael").exists() and play("boot"):
                    BOOT_PLAYED.touch()
                    boot_at = float("inf")
                elif now < boot_until:
                    boot_at = now + 3
                else:
                    print("startup sound timed out waiting for audio", flush=True)
                    boot_at = float("inf")
            wait = max(0, min(sample_at, boot_at) - time.monotonic())
            if select.select([events], [], [], wait)[0]:
                try:
                    data, (pid, _) = events.recvfrom(65536)
                except OSError as exc:
                    if exc.errno != errno.ENOBUFS:
                        raise
                    sample_at = time.monotonic()
                    continue
                if pid == 0 and power_event(data):
                    sample_at = min(sample_at, time.monotonic() + 0.15)


def wake_display():
    # Release the console blanking lock before Plymouth takes over the panel.
    with open("/dev/tty0", "rb+", buffering=0) as tty, open("/dev/fb0", "rb+", buffering=0) as fb:
        fcntl.ioctl(tty, 0x541C, bytes([4]))
        fcntl.ioctl(fb, 0x4611, 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["monitor"]:
        monitor()
    elif sys.argv[1:] == ["shutdown"]:
        state = subprocess.run(["systemctl", "is-system-running"], capture_output=True, text=True)
        if state.stdout.strip() == "stopping":
            sys.exit(0 if play("shutdown") else 1)
    elif len(sys.argv) == 3 and sys.argv[1] == "play":
        with open("/run/raphael-feedback.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with speaker_pcm() as device:
                subprocess.run(["aplay", "-q", "-D", "plug:" + device, "--", sys.argv[2]],
                               check=True)
    elif sys.argv[1:] == ["wake-display"]:
        wake_display()
    else:
        sys.exit("usage: raphael-feedback {monitor|shutdown|wake-display|play FILE.wav}")

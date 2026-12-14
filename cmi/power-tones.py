#!/usr/bin/env python3
"""Play a cue on a stable PM8150B external-power transition."""

import subprocess
import time
from pathlib import Path


def monitor(present):
    previous = stable = None
    while True:
        try:
            value = present.read_text().strip()
        except OSError:
            value = None
        if value not in ("0", "1"):
            previous = None
        else:
            if previous == value and stable != value:
                initial = stable is None
                stable = value
                if not initial:
                    cue = "plug" if value == "1" else "unplug"
                    try:
                        subprocess.run(["/usr/bin/aplay", "-q", "-N", "-D",
                                        "hw:CARD=cmispeakers,DEV=0",
                                        f"/usr/local/share/cmi/{cue}.wav"],
                                       check=True, timeout=3)
                        print(f"played {cue}", flush=True)
                    except (OSError, subprocess.SubprocessError) as error:
                        print(f"{cue}: {error}", flush=True)
            previous = value
        time.sleep(0.5)


if __name__ == "__main__":
    paths = list(Path("/sys/bus/platform/drivers/cmi-charge").glob("*/usb_present"))
    if len(paths) != 1:
        raise SystemExit("expected one cmi USB input")
    monitor(paths[0])

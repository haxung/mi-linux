#!/usr/bin/env python3
"""Generate the cmi boot and shutdown cues for the 48 kHz playback route."""

import math
import struct
import sys
import wave
from pathlib import Path


def write_tone(path, notes):
    rate = 48000
    frames = bytearray(4 * (rate // 4))
    length = rate // 4
    for frequency in notes:
        for i in range(length):
            envelope = min(1, i / 900, (length - 1 - i) / 1500)
            sample = round(820 * envelope * math.sin(2 * math.pi * frequency * i / rate))
            frames.extend(struct.pack("<hh", sample, sample))
        frames.extend(bytes(4 * (rate // 20)))
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(frames)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: make-boot-tones.py OUTPUT_DIRECTORY")
    output = Path(sys.argv[1])
    notes = (440, 554, 659)
    write_tone(output / "boot.wav", notes)
    write_tone(output / "shutdown.wav", reversed(notes))
    write_tone(output / "plug.wav", (660, 880))
    write_tone(output / "unplug.wav", (660, 494))

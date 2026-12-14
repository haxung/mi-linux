#!/usr/bin/env python3
"""Supply a stable local address when the cmi UART controller requests one."""

from pathlib import Path
import re
import subprocess
import sys
import time


def configure(controller):
    if not re.fullmatch(r"hci[0-9]+", controller):
        raise ValueError("Invalid controller name")
    node = Path("/sys/class/bluetooth", controller, "device/of_node")
    if not node.is_dir() or node.resolve().parts[-2:] != ("serial@998000", "bluetooth"):
        return
    if b"qcom,qca6390-bt" not in (node / "compatible").read_bytes().split(b"\0"):
        return

    command = ["btmgmt", "-i", controller[3:]]
    for _ in range(30):
        result = subprocess.run(command + ["config"], capture_output=True, timeout=5)
        missing = re.search(rb"^\s*missing options:([^\n]*)", result.stdout, re.M)
        if result.returncode == 0 and missing:
            if b"public-address" not in missing[1].split():
                return
            break
        time.sleep(1)
    else:
        raise RuntimeError("Controller did not report configuration options")

    value = subprocess.check_output([
        "systemd-id128", "machine-id", "--app-specific=97f156f997454873bf654ed93ff4ace1",
    ], text=True).strip()
    address = bytearray.fromhex(value)[:6]
    if len(address) != 6:
        raise ValueError("Invalid application-specific machine ID")
    address[0] = (address[0] & 0xfc) | 0x02
    result = subprocess.run(command + ["public-addr", address.hex(":")],
                            capture_output=True, timeout=15)
    if result.returncode:
        raise RuntimeError("Controller rejected the local address")


if __name__ == "__main__":
    configure(sys.argv[1])

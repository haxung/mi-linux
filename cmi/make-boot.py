#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build a cmi J2 boot v2 image using locally obtained firmware and initramfs."""
import argparse
import gzip
import hashlib
import json
import struct
import subprocess
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
for name in ('stock_boot', 'stock_dtbo', 'kernel', 'initramfs', 'output'):
    parser.add_argument(name, type=Path)
parser.add_argument('--volume-keys', action='store_true',
                    help='apply the J2 Linux volume-key overlay to the three Kona DTBs (requires dtc and fdtoverlay)')
parser.add_argument('--cpu-power', action='store_true',
                    help='use the J2 mainline CPU frequency and per-core PSCI idle bindings (requires dtc)')
parser.add_argument('--fedora-j2', metavar='LINUX-SOURCE', type=Path,
                    help='include volume keys, CPU, speakers, Bluetooth/video, microphone, RTC and GPU bindings')
args = parser.parse_args()
digest = lambda data: hashlib.sha256(data).hexdigest()
stock = args.stock_boot.read_bytes()
if digest(stock) != '75f46e63e5a6fbd905d332c07a1fb68c6b55a2d094e0c3cbaeaa1a6259768059':
    parser.error('expected cmi OS1.0.9.0.TJACNXM stock boot')
dtbo = args.stock_dtbo.read_bytes()
if digest(dtbo) != '5ca70c3f5a1411a192a1a323f16f2827c8d85c81adb038e4d24708aa02efa80d':
    parser.error('unexpected cmi stock dtbo')
page = 4096
def padded(n):
    return (n + page - 1) // page * page
offset = page
for field in (8, 16, 24, 1632):
    offset += padded(struct.unpack_from('<I', stock, field)[0])
size = struct.unpack_from('<I', stock, 1648)[0]
source = stock[offset:offset+size]
recipe = json.loads(gzip.decompress(Path(__file__).with_name('dtb-transform.json.gz').read_bytes()))
if digest(source) != recipe['source']:
    parser.error('unexpected stock DTB table')
# Pinned J2 DTBO, overlay 24, fragment@40, timing@0 (offsets within the overlay).
entry_size, _, entries = struct.unpack_from('>3I', dtbo, 12)
start, = struct.unpack_from('>I', dtbo, entries + 24 * entry_size + 4)
panel = {'on': dtbo[start+115156:start+115560], 'off': dtbo[start+115572:start+115599]}

def segment(op):
    if isinstance(op, list):
        offset, length = op
        return source[offset:offset+length]
    return panel[op] if op in panel else bytes.fromhex(op)

ops = recipe['operations']
if any(ops.count(name) != 3 for name in panel):
    parser.error('expected one local on/off pair per Kona DTB')
dtbs = b''.join(map(segment, ops))
if digest(dtbs) != recipe['result']:
    parser.error('DTB reconstruction failed')
if args.volume_keys or args.cpu_power or args.fedora_j2:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        overlay = work / 'keys.dtbo'
        base = work / 'base.dtb'
        result = work / 'patched.dtb'
        pos = 0
        patched = bytearray()
        try:
            board = Path(__file__).parent
            fragments = b''
            if args.cpu_power or args.fedora_j2:
                fragments = (board / 'cpu-power.dtsi').read_bytes()
            if args.fedora_j2:
                for name in ('speakers-j2', 'bluetooth-video', 'microphone-j2', 'hall-j2', 'rtc-thermal-j2', 'adreno-j2'):
                    fragments += subprocess.check_output([
                        'cpp', '-P', '-nostdinc', '-undef', '-x', 'assembler-with-cpp',
                        '-I', args.fedora_j2 / 'include', board / (name + '.dtsi'),
                    ])
            if args.volume_keys or args.fedora_j2:
                subprocess.run(['dtc', '-@', '-I', 'dts', '-O', 'dtb', '-o', overlay,
                                Path(__file__).with_name('volume-keys.dtso')], check=True)
            for _ in range(3):
                length = struct.unpack_from('>I', dtbs, pos + 4)[0]
                blob = dtbs[pos:pos + length]
                if args.volume_keys or args.fedora_j2:
                    base.write_bytes(blob)
                    subprocess.run(['fdtoverlay', '-i', base, '-o', result, overlay], check=True)
                    blob = result.read_bytes()
                if fragments:
                    source = subprocess.check_output(['dtc', '-q', '-I', 'dtb', '-O', 'dts'], input=blob)
                    blob = subprocess.check_output(['dtc', '-q', '-I', 'dts', '-O', 'dtb'],
                                                   input=source + fragments)
                patched.extend(blob)
                pos += length
        except (FileNotFoundError, subprocess.CalledProcessError) as err:
            parser.error(str(err))
        dtbs = bytes(patched) + dtbs[pos:]  # Preserve the stock end-of-table DTB.
kernel = args.kernel.read_bytes()
rd = args.initramfs.read_bytes()
if kernel[56:60] != b'ARM\x64' or b'xiaomi,cmi-wlan-vote-microvolt\0' not in kernel:
    parser.error('expected patched raw arm64 Image')
if not gzip.decompress(rd).startswith(b'070701'):
    parser.error('expected gzip-compressed newc initramfs')
header = bytearray(page)
header[:8] = b'ANDROID!'
for field in (12, 20, 28, 32, 36, 40, 1644):
    header[field:field+4] = stock[field:field+4]
header[1652:1660] = stock[1652:1660]
cmd = b'console=tty0 console=ttyMSM0,115200n8 clk_ignore_unused pd_ignore_unused fbcon=nodefer systemd.unit=multi-user.target'
header[64:64+len(cmd)] = cmd
components = [kernel, rd, b'', b'', dtbs]
identifier = hashlib.sha1()  # Android v2 layout identifier
for field, part in zip((8, 16, 24, 1632, 1648), components):
    length = struct.pack('<I', len(part))
    header[field:field+4] = length
    identifier.update(part)
    identifier.update(length)
header[576:596] = identifier.digest()
image = header + b''.join(part + bytes(padded(len(part))-len(part)) for part in components)
if len(image) > 128*1024**2:
    parser.error('larger than supported boot partition')
with args.output.open('xb') as output:
    output.write(image)
print(digest(image), args.output)

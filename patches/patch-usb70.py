#!/usr/bin/env python3
"""Patch QNX 7.0 io-usb-otg non-PCI controller mapping size for VL805.

QNX 7.0 io-usb-otg has no iosize= option; usb_controller_bus_nonpci_init stores
0x1000 (mov w2,#0x1000 at 0x20e54) as the mapping size. The VL805 xHCI needs
the runtime/doorbell registers at 0x1000..0x3000, so change it to 0x10000.

Usage:
    patch-usb70.py <stock io-usb-otg> [output]
"""
import struct
import sys

SITE = 0x20E54
EXPECT = 0x52820002      # mov w2, #0x1000
PATCH = 0x52A00022       # mov w2, #1, lsl #16  -> 0x10000


def main():
    if len(sys.argv) < 2:
        raise SystemExit('usage: patch-usb70.py <stock io-usb-otg> [output]')
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src + '.patched'
    with open(src, 'rb') as f:
        data = bytearray(f.read())
    cur = struct.unpack_from('<I', data, SITE)[0]
    if cur != EXPECT:
        raise SystemExit(f'unexpected word at 0x{SITE:x}: 0x{cur:08x} != 0x{EXPECT:08x}')
    struct.pack_into('<I', data, SITE, PATCH)
    with open(dst, 'wb') as f:
        f.write(data)
    print(f'patched io-usb-otg at 0x{SITE:x}: 0x{cur:08x} -> 0x{PATCH:08x}; wrote {dst} ({len(data)} bytes)')


if __name__ == '__main__':
    main()

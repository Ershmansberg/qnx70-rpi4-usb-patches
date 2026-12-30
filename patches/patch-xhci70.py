#!/usr/bin/env python3
"""Binary patch for QNX 7.0 devu-hcd-xhci.so on BCM2711/VL805.

Replace 64-bit MMIO stores (str x) to xHCI runtime/operational registers with
pairs of 32-bit stores (low, then high). Stubs are placed in the unused
xhci_dump_evtring() code area.

Usage:
    patch-xhci70.py <stock devu-hcd-xhci.so> [output]
"""
import struct
import sys

CAVE = 0x5AA0


def enc_add_x_x_x(rd, rn, rm):
    return 0x8B000000 | (rm << 16) | (rn << 5) | rd


def enc_add_imm(rd, rn, imm):
    return 0x91000000 | ((imm & 0xFFF) << 10) | (rn << 5) | rd


def enc_ldr_x_imm(rt, rn, imm):
    assert imm % 8 == 0
    return 0xF9400000 | (((imm // 8) & 0xFFF) << 10) | (rn << 5) | rt


def enc_str_w_imm(rt, rn, imm):
    assert imm % 4 == 0
    return 0xB9000000 | (((imm // 4) & 0xFFF) << 10) | (rn << 5) | rt


def enc_lsr_x_imm(rd, rn, shift):
    return 0xD3400000 | ((shift & 0x3F) << 16) | (63 << 10) | (rn << 5) | rd


def enc_dsb_sy():
    return 0xD5033F9F


def enc_b(pc, target):
    delta = target - pc
    assert delta % 4 == 0
    assert -(1 << 27) <= delta < (1 << 27), delta
    return 0x14000000 | ((delta >> 2) & 0x03FFFFFF)


def build_stubs(base):
    cur = base
    stubs = {}

    def add(label, fn):
        nonlocal cur
        start = cur
        words = []

        def emit(w):
            words.append(w)

        def pc():
            return start + 4 * len(words)

        fn(pc, emit)
        cur = start + 4 * len(words)
        stubs[label] = (start, words)

    # do_cmd CRCR abort: 0x4998 ldr/orr/str RMW -> return 0x49a4
    # hc->cmdring handle is [x20,#240]; mem object paddr64 is at +40
    def s_docmd(pc, emit):
        emit(enc_ldr_x_imm(16, 20, 240))
        emit(enc_ldr_x_imm(16, 16, 40))
        emit(enc_add_imm(16, 16, 4))           # | CA
        emit(enc_str_w_imm(16, 2, 24))         # CRCR low
        emit(enc_lsr_x_imm(17, 16, 32))
        emit(enc_str_w_imm(17, 2, 28))         # CRCR high
        emit(enc_dsb_sy())
        emit(enc_b(pc(), 0x49A4))
    add('docmd_crcr', s_docmd)

    # cmdring_create CRCR: 0x4ba4 str x0,[x23,#24] -> return 0x4ba8
    def s_cmd_crcr(pc, emit):
        emit(enc_str_w_imm(0, 23, 24))
        emit(enc_lsr_x_imm(16, 0, 32))
        emit(enc_str_w_imm(16, 23, 28))
        emit(enc_dsb_sy())
        emit(enc_b(pc(), 0x4BA8))
    add('cmdring_crcr', s_cmd_crcr)

    # evtring_create ERDP: 0x653c str x7,[x25,x5] -> return 0x6540
    def s_evt_erdp(pc, emit):
        emit(enc_add_x_x_x(16, 25, 5))
        emit(enc_str_w_imm(7, 16, 0))
        emit(enc_lsr_x_imm(17, 7, 32))
        emit(enc_str_w_imm(17, 16, 4))
        emit(enc_dsb_sy())
        emit(enc_b(pc(), 0x6540))
    add('evtring_erdp', s_evt_erdp)

    # evtring_create ERSTBA: 0x65d0 str x0,[x28,x3] -> return 0x65d4
    def s_evt_erstba(pc, emit):
        emit(enc_add_x_x_x(16, 28, 3))
        emit(enc_str_w_imm(0, 16, 0))
        emit(enc_lsr_x_imm(17, 0, 32))
        emit(enc_str_w_imm(17, 16, 4))
        emit(enc_dsb_sy())
        emit(enc_b(pc(), 0x65D4))
    add('evtring_erstba', s_evt_erstba)

    # evt_handler ERDP: 0x6d48 str x0,[x3,x1] -> return 0x6d4c
    def s_evth_erdp(pc, emit):
        emit(enc_add_x_x_x(16, 3, 1))
        emit(enc_str_w_imm(0, 16, 0))
        emit(enc_lsr_x_imm(17, 0, 32))
        emit(enc_str_w_imm(17, 16, 4))
        emit(enc_dsb_sy())
        emit(enc_b(pc(), 0x6D4C))
    add('evthandler_erdp', s_evth_erdp)

    # xhci_controller_start DCBAAP: 0xc640 str x1,[x19,#48] -> return 0xc644
    def s_start_dcbaap(pc, emit):
        emit(enc_str_w_imm(1, 19, 48))
        emit(enc_lsr_x_imm(16, 1, 32))
        emit(enc_str_w_imm(16, 19, 52))
        emit(enc_dsb_sy())
        emit(enc_b(pc(), 0xC644))
    add('start_dcbaap', s_start_dcbaap)

    return stubs, cur


def main():
    if len(sys.argv) < 2:
        raise SystemExit('usage: patch-xhci70.py <stock devu-hcd-xhci.so> [output]')
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src + '.patched'
    with open(src, 'rb') as f:
        data = bytearray(f.read())

    def rd32(addr):
        return struct.unpack_from('<I', data, addr)[0]

    def wr32(addr, val):
        struct.pack_into('<I', data, addr, val & 0xFFFFFFFF)

    expect = {
        0x4998: 0xF9400C40,
        0x4BA4: 0xF9000EE0,
        0x653C: 0xF8256B27,
        0x65D0: 0xF8236B80,
        0x6D48: 0xF8216860,
        0xC640: 0xF9001A61,
    }
    for a, w in expect.items():
        if rd32(a) != w:
            raise SystemExit(f'unexpected word at 0x{a:x}: 0x{rd32(a):08x} != 0x{w:08x}')

    stubs, cave_end = build_stubs(CAVE)
    if cave_end > 0x5BAC:
        raise SystemExit(f'stubs overflow cave: 0x{cave_end:x} > 0x5bac')

    for label, (addr, words) in stubs.items():
        for i, w in enumerate(words):
            wr32(addr + 4 * i, w)
        print(f'stub {label}: 0x{addr:x}..0x{addr + 4*len(words):x}')

    patch = [
        (0x4998, 'docmd_crcr'),
        (0x4BA4, 'cmdring_crcr'),
        (0x653C, 'evtring_erdp'),
        (0x65D0, 'evtring_erstba'),
        (0x6D48, 'evthandler_erdp'),
        (0xC640, 'start_dcbaap'),
    ]
    for site, label in patch:
        target = stubs[label][0]
        wr32(site, enc_b(site, target))
        print(f'site 0x{site:x} -> b 0x{target:x} (0x{rd32(site):08x})')

    with open(dst, 'wb') as f:
        f.write(data)
    print(f'wrote {dst} ({len(data)} bytes)')


if __name__ == '__main__':
    main()

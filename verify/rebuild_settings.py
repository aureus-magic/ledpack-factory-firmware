#!/usr/bin/env python3
"""Does the factory firmware rebuild its settings when the SPI flash holds only the fonts?

  pip install unicorn
  python3 verify/rebuild_settings.py

Runs the original machine code from images/ in the CPU emulator Unicorn (tested with 2.1.4): the C start-up code,
then the part of the start sequence (0x0800A8FC) that loads fonts, settings, and the program directory. The SPI
flash is a 16 MB buffer: 0x000000-0x1DEFFF from the fonts image, the rest blank, random, or zero. The functions
that read, program, and erase the flash are replaced with a model of the chip: programming only clears bits,
erasing sets a whole 4 KB sector to 0xFF.

Not covered: the real SPI driver, timing, interrupts, the watchdog, the panel, the Wi-Fi module, and everything
that the firmware does after this part. No hardware is used, and no file is written.
Exit code: 0 = all checks passed, 1 = a check failed, 2 = the script could not run.

Copyright (c) 2026 ledpack contributors. SPDX-License-Identifier: MIT (this script only, not the images).
"""
import collections
import hashlib
import random
import struct
import sys
from pathlib import Path

try:
    from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc, UcError
    from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                                   UC_ARM_REG_SP)
except ImportError:
    print("This script needs the CPU emulator: pip install unicorn", file=sys.stderr)
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent
MCU_IMAGE, FONTS_IMAGE = "exyw-a_v2.7.4_mcu-flash-128k.bin", "exyw-a_v2.7.4_spi-fonts-0x000000.bin"
CHIP = 0x1000000                                    # GD25Q127C, 16 MB
SETTINGS, COPY = 0x1DF000, 0x1E2000                 # 3 sectors each
SCAN_MAP, GAMMA = (0x1E6000, 32), (0x1E8000, 768)   # address, size
DIRECTORY = 0x213000
WIFI_BLOCK = range(7, 11)                           # records of the Wi-Fi settings

# SHA-256 of the default tables. The same bytes were in the SPI flash of the unit that the images come from.
SCAN_MAP_SHA256 = "ae71c9ef132ed80663954dd5a0dd1c33644937230a2f8f95267ea0d8905e5ce6"
GAMMA_SHA256 = "e58f37de3a2019ebf7a5a35c9f85b97bc0dea332cde3ad26b38cde35982051db"

# Addresses in the application
READ, PROGRAM, ERASE = 0x08009568, 0x080095CC, 0x0800931E   # (address, buffer, size) twice, (address, sectors)
RESETS = (0x08003938, 0x080038F8)                           # functions that reset the MCU
C_START, MAIN, STACK = 0x08002150, 0x0800A874, 0x2000FDB8
FLASH_SIZE_VARIABLE = 0x2000D508                            # the start code sets it from the JEDEC ID
STEPS = (0x080097F0, 0x0800BB3C, 0x0800E470, 0x0800BE04, 0x08017AAC)  # in the order of 0x0800A8FC
RETURN = 0x0801FFF0                                         # blank flash: the emulation stops there


def load():
    """The two images, checked against SHA256SUMS."""
    sums = dict(reversed(line.split()) for line in (ROOT / "SHA256SUMS").read_text().splitlines() if line.strip())
    out = []
    for name in (MCU_IMAGE, FONTS_IMAGE):
        data = (ROOT / "images" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != sums.get(f"images/{name}"):
            raise ValueError(f"images/{name} does not match SHA256SUMS")
        out.append(data)
    return out


def start(mcu, spi):
    """One power-on with an empty SRAM. Changes spi in place; returns (finished, counters)."""
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for base, size in ((0x08000000, 0x20000), (0x20000000, 0x10000), (0x22000000, 0x2000000),
                       (0x40000000, 0x100000), (0xE0000000, 0x100000)):  # flash, SRAM, bit-band, peripherals
        uc.mem_map(base, size)
    uc.mem_write(0x08000000, mcu)
    n = collections.Counter()

    def hook(u, pc, _size, _data):
        if pc in RESETS:
            n["resets"] += 1
            u.emu_stop()
        elif pc in (READ, PROGRAM, ERASE):
            a, r1, r2, lr = (u.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_LR))
            result = r2
            if pc == READ:
                u.mem_write(r1, bytes(spi[a:a + r2]))
                n["reads"] += 1
                n["bytes read"] += r2
            elif pc == PROGRAM:
                for i, b in enumerate(u.mem_read(r1, r2)):
                    spi[a + i] &= b
                n["programs"] += 1
            else:
                a &= ~0xFFF
                spi[a:a + 0x1000 * r1] = b"\xff" * (0x1000 * r1)
                n["sectors erased"] += r1
                result = 1
            u.reg_write(UC_ARM_REG_R0, result)
            u.reg_write(UC_ARM_REG_PC, lr)

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.reg_write(UC_ARM_REG_SP, STACK)
    uc.emu_start(C_START | 1, MAIN)
    uc.mem_write(FLASH_SIZE_VARIABLE, struct.pack("<I", len(spi)))
    for step in STEPS:
        uc.reg_write(UC_ARM_REG_R0, 0)  # argument 0: normal start, SW1 not held
        uc.reg_write(UC_ARM_REG_LR, RETURN | 1)
        uc.emu_start(step | 1, RETURN)
        if n["resets"] or uc.reg_read(UC_ARM_REG_PC) & ~1 != RETURN:
            return False, n
    return True, n


def record(spi, number):
    """The 60 data bytes of a 64-byte settings record, or b"" if its 16-bit sum is wrong."""
    r = bytes(spi[SETTINGS + 64 * number:][:64])
    return r[4:] if struct.unpack_from("<H", r, 2)[0] == sum(r[4:]) & 0xFFFF else b""


def sha(spi, area):
    return hashlib.sha256(spi[area[0]:area[0] + area[1]]).hexdigest()


def check(mcu, fonts, rest):
    spi = bytearray(fonts + rest)
    ok1, n1 = start(mcu, spi)
    first = bytes(spi)
    ok2, n2 = start(mcu, spi) if ok1 else (False, collections.Counter())
    print("  first start: " + ", ".join(f"{v:,} {k}" for k, v in n1.items()))
    print("  second start: " + ", ".join(f"{v:,} {k}" for k, v in n2.items()))
    device_id = record(spi, 0)[8:18]
    good = True
    for text, ok in (
            ("first start finishes without a reset", ok1),
            ("second start finishes and changes nothing", ok2 and spi == first),
            ("fonts untouched", spi[:len(fonts)] == fonts),
            ("settings: both copies are equal", spi[SETTINGS:COPY] == spi[COPY:COPY + 0x3000]),
            ("scan map has the expected SHA-256", sha(spi, SCAN_MAP) == SCAN_MAP_SHA256),
            ("gamma tables have the expected SHA-256", sha(spi, GAMMA) == GAMMA_SHA256),
            (f"network name YS{device_id.decode('ascii', 'replace')}", device_id == b"TLVDEFIDV5"),
            ("default Wi-Fi password in the settings", any(b"12345678" in record(spi, i) for i in WIFI_BLOCK))):
        print(f"  {'ok    ' if ok else 'FAILED'}  {text}")
        good &= ok
    return good


def main():
    try:
        mcu, fonts = load()
    except (OSError, ValueError) as e:
        print(f"rebuild_settings: {e}", file=sys.stderr)
        return 2
    size, rnd = CHIP - len(fonts), random.Random(1)
    noise = bytes(rnd.getrandbits(8) for _ in range(0x300000))  # 3 MB: more than the code reads or writes here
    results = []
    for name, rest in (("blank (0xFF)", b"\xff" * size), ("random for 3 MB, then blank", noise.ljust(size, b"\xff")),
                       ("zero", bytes(size))):
        print(f"SPI flash after the fonts: {name}", flush=True)
        try:
            results.append(check(mcu, fonts, rest))
        except UcError as e:
            print(f"  FAILED  the emulation stopped: {e}")
            results.append(False)
    good = all(results)
    print("RESULT: " + ("all checks passed (in the emulator, not on hardware)" if good else "FAILED"))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())

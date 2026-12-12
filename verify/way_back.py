#!/usr/bin/env python3
"""way_back.py: the return to the factory firmware, run in software from end to end. No device is touched.

  python3 verify/way_back.py [--firmware ../ledpack-firmware] [--spi backup/<date-time>-spi/spi.bin]

For every case below:
  1. An SPI flash in the state that the factory firmware leaves.
  2. The custom firmware (its simulator, firmware/sim.c) formats its library and stores random items over it.
  3. tools/restore_spi.py of ledpack-firmware writes the file back over UDP.
  4. The original factory start code runs twice on the result in the CPU emulator (rebuild_settings.py).

Cases: the public fonts file after a small and after a large library, and with --spi your own dump of the SPI flash
(nothing in it is printed). Needs a C compiler, Unicorn (tested with 2.1.4), and a copy of the repository
ledpack-firmware, by default next to this one. Takes less than a minute. Exit code 0: every check passed.
"""
import argparse
import random
import socket
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import rebuild_settings as rs

LIB_END = 0xFD0000                      # end of the area that restore_spi.py can write
MB = 1 << 20


def use_library(ledfw, dev, size):
    """Formats the library and fills `size` bytes from SPI address 0 on."""
    dev.call(ledfw.CMD["format"], struct.pack("<I", ledfw.FORMAT_MAGIC))
    rnd = random.Random(1)
    for i, at in enumerate(range(0, size, MB // 2)):
        ledfw.put(dev, rnd.getrandbits(8 * min(MB // 2, size - at)).to_bytes(min(MB // 2, size - at), "little"), 1,
                  f"item {i}")


def way_back(fw, ledfw, exe, tmp, before, file, size):
    """One pass of steps 1 to 3 -> the SPI flash afterwards."""
    flash = tmp / "flash.bin"
    flash.write_bytes(before)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    sim = subprocess.Popen([exe, str(port), flash, tmp / "frame.ppm"], stdout=subprocess.PIPE, text=True)
    try:
        sim.stdout.readline()           # it listens now
        use_library(ledfw, ledfw.Dev("127.0.0.1", port), size)
        if flash.read_bytes()[:size] == before[:size]:
            raise RuntimeError("the library did not overwrite the flash")
        r = subprocess.run([sys.executable, fw / "tools" / "restore_spi.py", file, "--yes", "--host", "127.0.0.1",
                            "--port", str(port)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"restore_spi.py failed: {r.stderr}")
    finally:
        sim.kill()
        sim.wait()
    return bytearray(flash.read_bytes())


def check(mcu, fonts, before, spi, same):
    """Step 4. same: the first start must find everything as it was before the custom firmware."""
    ok1, n = rs.start(mcu, spi)
    first = bytes(spi)
    ok2, _ = rs.start(mcu, spi)
    good = True
    for text, ok in (
            ("both starts finish without a reset", ok1 and ok2),
            ("the second start changes nothing", spi == first),
            ("fonts as in the public file", first[:len(fonts)] == fonts),
            ("settings: both copies are equal", first[rs.SETTINGS:rs.COPY] == first[rs.COPY:rs.COPY + 0x3000]),
            (f"0x000000-{LIB_END - 1:#08x} as before the custom firmware" if same else
             "settings rebuilt with the default device ID",
             first[:LIB_END] == before[:LIB_END] if same else
             n["sectors erased"] > 0 and rs.record(first, 0)[8:18] == b"TLVDEFIDV5")):
        print(f"  {'ok    ' if ok else 'FAILED'}  {text}")
        good &= ok
    return good


def main():
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--firmware", type=Path, default=here.parent / "ledpack-firmware", metavar="DIR")
    ap.add_argument("--spi", type=Path, metavar="FILE", help="your own 16 MB dump, made before the installation")
    a = ap.parse_args()
    fw = a.firmware.resolve()
    if not (fw / "tools" / "restore_spi.py").is_file():
        sys.exit(f"way_back: no copy of ledpack-firmware in {fw}; give its folder with --firmware")
    sys.path.insert(0, str(fw / "driver"))
    import ledfw
    mcu, fonts = rs.load()
    factory = bytearray(fonts.ljust(rs.CHIP, b"\xff"))
    rs.start(mcu, factory)              # what a first start leaves: settings, tables, empty program directory
    factory, public = bytes(factory), here / "images" / rs.FONTS_IMAGE
    cases = [("public fonts file, library of 1 MB (the settings behind the fonts survive)", factory, public, MB, True),
             ("public fonts file, library of 4 MB", factory, public, 4 * MB, False)]
    if a.spi:
        own = a.spi.read_bytes()
        if len(own) != rs.CHIP or own[:len(fonts)] != fonts:
            sys.exit(f"way_back: {a.spi} is not a 16 MB dump with the fonts of this firmware version")
        cases.append(("your dump, library of 4 MB", own, a.spi.resolve(), 4 * MB, True))
    good = True
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        exe = tmp / "sim"
        subprocess.run(["cc", "-O2", "-o", exe] + [fw / "firmware" / f for f in ("sim.c", "store.c", "play.c", "proto.c")],
                       check=True)
        for name, before, file, size, same in cases:
            print(name, flush=True)
            good &= check(mcu, fonts, before, way_back(fw, ledfw, exe, tmp, before, file, size), same)
    print("RESULT: " + ("all checks passed (in software, not on hardware)" if good else "FAILED"))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())

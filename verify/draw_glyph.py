#!/usr/bin/env python3
"""Draws a character from the fonts image as text. Standard library only.

  python3 verify/draw_glyph.py CHARACTER [16|24|32]      # the height in pixels, default 16

Copyright (c) 2026 ledpack contributors. SPDX-License-Identifier: MIT (this script only, not the images).
"""
import sys
from pathlib import Path

FONTS = Path(__file__).resolve().parent.parent / "images" / "exyw-a_v2.7.4_spi-fonts-0x000000.bin"
ASCII = {16: (0x004000, 8), 24: (0x004A00, 12), 32: (0x006800, 16)}     # height: address, width
GB2312 = {16: (0x009000, 16), 24: (0x04B000, 24), 32: (0x0DB000, 32)}


def glyph(fonts, char, height):
    """Rows of the character as text, one letter per pixel."""
    code = char.encode("gb2312")
    if len(code) == 1:
        (base, width), index = ASCII[height], code[0]
    else:
        (base, width), index = GB2312[height], (code[0] - 0xA1) * 94 + code[1] - 0xA1
    row = (width + 7) // 8  # bytes per row
    at = base + index * row * height
    return [f"{int.from_bytes(fonts[at + y * row:at + (y + 1) * row], 'big'):0{row * 8}b}"[:width]
            .replace("0", ".").replace("1", "#") for y in range(height)]


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or len(sys.argv[1]) != 1 or sys.argv[2:] not in ([], ["16"], ["24"], ["32"]):
        sys.exit(__doc__)
    try:
        print("\n".join(glyph(FONTS.read_bytes(), sys.argv[1], int((sys.argv[2:] or ["16"])[0]))))
    except UnicodeEncodeError:
        sys.exit("The fonts hold only ASCII and GB2312 characters.")

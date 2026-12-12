# Image contents

This page lists what is stored at which position in the three files of [`images/`](../images/):
memory maps, version strings, vectors, the fonts, and the table GB2312 to Unicode. It also describes
the part of the SPI flash that is not in the files, because the factory firmware creates it.

How the firmware works is described in the main repository:
[Factory firmware](https://github.com/aureus-magic/ledpack-firmware/blob/main/docs/reference/factory-firmware.md).

**Status.** Contents, sizes, and positions are Verified: you can read them from the files. The
meaning of a field, or what the firmware does with it, is marked From the code (read in the
disassembly) or Inferred (fits everything that is known, but is not proven). The labels are the same
as in the
[main repository](https://github.com/aureus-magic/ledpack-firmware/blob/main/docs/reference/measurements.md#status-labels).

KB and MB are 1024-based. Ranges include their last address.

## The files and the two memories

```mermaid
flowchart LR
  A["mcu-flash-128k.bin<br/>131,072 bytes"] --> M["MCU flash<br/>from 0x08000000"]
  B["app-0x08002000.bin<br/>93,636 bytes"] --> N["MCU flash<br/>from 0x08002000"]
  C["spi-fonts-0x000000.bin<br/>1,961,984 bytes"] --> S["SPI flash<br/>from 0x000000"]
```

## MCU flash: `exyw-a_v2.7.4_mcu-flash-128k.bin`

| Offset in the file | Address | Size | Content |
|---|---|---|---|
| 0x00000-0x00B57 | 0x08000000-0x08000B57 | 2,904 B | Bootloader CL_IAP V0.3: code and constants |
| 0x00B58-0x017FF | 0x08000B58-0x080017FF | 3,240 B | Zeros |
| 0x01800-0x01FFF | 0x08001800-0x08001FFF | 2 KB | Parameter page: all zeros except the byte 3 at 0x08001810 |
| 0x02000-0x18DC3 | 0x08002000-0x08018DC3 | 93,636 B | Application EXYW-A V2.7.4 |
| 0x18DC4-0x1FFFF | 0x08018DC4-0x0801FFFF | 29,244 B | Erased (0xFF) |

The SHA-256 of the bootloader area (0x08000000-0x080017FF, 6 KB) is
`ffc6a2e004f6c75540bf6cc102297c7bf076368f125f13cfbb44d9f1954f1dea`. The install and restore tool in the
main repository compares the chip with this value and refuses any other bootloader.

The parameter page is the place where the application orders an update from the bootloader. An order
starts with the word 0x5A3CA5C3 at 0x08001800 (From the code). In the image this word is 0, so no
update is waiting.

### Version strings

| Address | String |
|---|---|
| 0x08000B28 | `DevName=CL_IAP` |
| 0x08000B37 | `DevVersion=V0.3` |
| 0x08017FF4 | `DevName=EXYW-A#GGMJXZ#V08` |
| 0x0801800E | `DevVersion=V2.7.4` |

To find them in a dump of your own:

```bash
strings -n 8 images/exyw-a_v2.7.4_mcu-flash-128k.bin | grep '^Dev'
```

### Default values in the application

| Address | Value | Use |
|---|---|---|
| 0x0800C74C | `TLVDEFIDV5` | Default device ID. The network name is `YS` and the device ID |
| 0x0800C844 | `12345678` | Default Wi-Fi password |
| 0x08018075 | `Amusing`, and `LED` behind it | Text on the panel when no program is stored |

### Vectors

The first words of a Cortex-M3 program are the initial stack pointer and the addresses of the
handlers. Bit 0 of a handler address is set: it marks Thumb code and is not part of the address.

| Vector | Bootloader, table at 0x08000000 | Application, table at 0x08002000 |
|---|---|---|
| Initial stack pointer | 0x20001200 | 0x2000FDB8 |
| Reset | 0x08000195 | 0x08002AED |

The table of the application has 84 entries (16 system vectors and 68 interrupts) and ends at
0x0800214F. These entries have a handler of their own:

| Entry | Interrupt | Vector | Use |
|---|---|---|---|
| 15 | SysTick | 0x08003DC9 | Switches the LEDs of the current row off (From the code) |
| 17 | 1, low-voltage detector | 0x08003979 | Resets the MCU (From the code) |
| 19 | 3, RTC | 0x08003B9D | Clock. The board has no crystal for it, so it is not used |
| 41 | 25, TIMER0 update | 0x08003E39 | Drives the panel (From the code) |
| 44 | 28, TIMER1 | 0x0800401D | Software tick of 1 ms (From the code) |
| 54 | 38, USART1 | 0x080042B1 | Wi-Fi module |
| 55 | 39, USART2 | 0x08004379 | Connector J5 |

All other interrupts point to one common handler at 0x08002B06 or are zero (entries 59 to 65). That
handler and the system vectors 2 to 6, 11, 12, and 14 are endless loops. The entries 7 to 10 and 13 are
zero.

## Application: `exyw-a_v2.7.4_app-0x08002000.bin`

The file holds the bytes 0x02000 to 0x18DC3 of the 128 KB image, without the erased rest. Offset 0 of
the file is address 0x08002000.

| Property | Value |
|---|---|
| Size | 93,636 bytes (46 pages of 2 KB, the last one partly used) |
| Highest possible size | 122,880 bytes (120 KB, 60 pages) |
| Sum of all bytes modulo 65,536 | 0xE49E. The bootloader uses this kind of checksum for updates (From the code) |

## SPI flash: `exyw-a_v2.7.4_spi-fonts-0x000000.bin`

The offset in the file is the address in the SPI flash. Unused parts are erased (0xFF).

| Address | Size | Content |
|---|---|---|
| 0x000000-0x003B7B | 15,228 B | Table GB2312 to Unicode |
| 0x003B7C-0x003FFF | 1,156 B | Erased |
| 0x004000-0x0049FF | 2,560 B | ASCII 8 × 16 |
| 0x004A00-0x0067FF | 7,680 B | ASCII 12 × 24 |
| 0x006800-0x008FFF | 10,240 B | ASCII 16 × 32 |
| 0x009000-0x048E3F | 261,696 B | GB2312 16 × 16 |
| 0x048E40-0x04A55F | 5,920 B | More 16 × 16 drawings, behind row F7 |
| 0x04A560-0x04AFFF | 2,720 B | Erased |
| 0x04B000-0x0DAC0F | 588,816 B | GB2312 24 × 24 |
| 0x0DAC10-0x0DAFFF | 1,008 B | Erased |
| 0x0DB000-0x1DA8FF | 1,046,784 B | GB2312 32 × 32 |
| 0x1DA900-0x1DAFFF | 1,792 B | Erased |
| 0x1DB000-0x1DD337 | 9,016 B | Data that look like glyphs; purpose unknown |
| 0x1DD338-0x1DDFFF | 3,272 B | Erased |
| 0x1DE000-0x1DEE69 | 3,690 B | Data that look like glyphs; purpose unknown |
| 0x1DEE6A-0x1DEFFF | 406 B | Erased |

A header `YSZK01` at address 0 would describe another set of fonts at other positions. This image has
no such header, so the firmware uses the positions in the table, which are built into its code (From
the code).

## Fonts

All fonts are stored the same way: 1 bit per pixel, 1 = lit. The rows run from top to bottom. Each row
starts at a new byte, and the most significant bit is the leftmost pixel.

| Font | Start | Bytes per row | Bytes per glyph | Glyphs | Index |
|---|---|---|---|---|---|
| ASCII 8 × 16 | 0x004000 | 1 | 16 | 160 | Character code |
| ASCII 12 × 24 | 0x004A00 | 2 | 48 | 160 | Character code |
| ASCII 16 × 32 | 0x006800 | 2 | 64 | 160 | Character code |
| GB2312 16 × 16 | 0x009000 | 2 | 32 | 8,178 | GB2312 index |
| GB2312 24 × 24 | 0x04B000 | 3 | 72 | 8,178 | GB2312 index |
| GB2312 32 × 32 | 0x0DB000 | 4 | 128 | 8,178 | GB2312 index |

In the ASCII 12 × 24 font, the last 4 bits of each row are 0 for the codes 0x20 to 0x7F. The other 64
entries of this font hold data that do not look like characters of this size; their purpose is unknown.

### Index and address

A GB2312 character has two bytes, each from 0xA1 to 0xFE. The first byte selects one of 87 rows (0xA1
to 0xF7), the second one of 94 cells:

```text
index   = (high - 0xA1) x 94 + (low - 0xA1)          87 x 94 = 8,178 glyphs
address = start of the font + index x bytes per glyph
```

Rows 0xAA to 0xAF have no characters in GB2312. In the 24 × 24 and 32 × 32 fonts they are blank; in the
16 × 16 font, rows 0xAA to 0xAE hold further symbols.

### Example

The character 中 has the bytes 0xD6 0xD0:

```text
index   = (0xD6 - 0xA1) x 94 + (0xD0 - 0xA1) = 53 x 94 + 47 = 5,029
address = 0x009000 + 5,029 x 32 = 0x0304A0
```

`python3 verify/draw_glyph.py 中` reads the 32 bytes at this address. The table shows them with the
bytes of each row:

```text
01 00  .......#........
01 00  .......#........
01 04  .......#.....#..
7F FE  .##############.
41 04  .#.....#.....#..
41 04  .#.....#.....#..
41 04  .#.....#.....#..
41 04  .#.....#.....#..
7F FC  .#############..
41 04  .#.....#.....#..
01 00  .......#........
01 00  .......#........
01 00  .......#........
01 00  .......#........
01 00  .......#........
01 00  .......#........
```

The script draws every ASCII and GB2312 character in the heights 16, 24, and 32:

```bash
python3 verify/draw_glyph.py A 32
```

## Table GB2312 to Unicode

The table at address 0 holds one 16-bit value per character, high byte first (UCS-2, big-endian).
There are 7,614 values (81 rows of 94 cells), because the six rows 0xAA to 0xAF are left out:

```text
row     = high - 0xA1                 for high = 0xA1 to 0xA9
row     = high - 0xA7                 for high = 0xB0 to 0xF7
address = (row x 94 + low - 0xA1) x 2
```

For 中 the address is ((0xD6 - 0xA7) x 94 + 47) x 2 = 0x22E2, and the value there is 0x4E2D = U+4E2D.

**Comparison with the `gb2312` codec of Python:** 7,436 of the 7,445 GB2312 characters have the same
value. The other 9 are punctuation marks with more than one common mapping:

| GB2312 | Image | Python | GB2312 | Image | Python | GB2312 | Image | Python |
|---|---|---|---|---|---|---|---|---|
| A1A4 | U+00B7 | U+30FB | A1AD | U+22EF | U+2026 | A3A4 | U+00A5 | U+FFE5 |
| A1AA | U+2014 | U+2015 | A1E9 | U+00A2 | U+FFE0 | A3FE | U+203E | U+FFE3 |
| A1AB | U+301C | U+FF5E | A1EA | U+00A3 | U+FFE1 | A9A5 | U+2500 | U+2501 |

The remaining 169 cells have no character in GB2312. 118 of them repeat the last valid value before
them; the other 51 hold further values, for example vertical punctuation in row 0xA6.

## What is not in the files

The SPI flash from 0x1DF000 is left out; the [README](../README.md#what-was-left-out) explains why. The
factory firmware writes these parts at its first start, if it finds no valid settings (Verified in the
emulator, Not tested on hardware):

| Address | Content after the first start | Check in `verify/rebuild_settings.py` |
|---|---|---|
| 0x1DF000-0x1E1FFF | Settings with default values, 3 sectors of 4 KB | Device ID `TLVDEFIDV5`, password `12345678` |
| 0x1E2000-0x1E4FFF | Second copy of the settings | Equal to the first copy |
| 0x1E6000-0x1E601F | Scan map: 16 entries of 2 bytes, from `00 00` to `00 0F`. First byte = column, second byte = row (From the code) | SHA-256 |
| 0x1E8000-0x1E82FF | Three equal gamma tables for red, green, and blue, 256 B each | SHA-256 |
| 0x213000-0x229FFF | Empty program directory, 23 sectors of 4 KB | None |

| Table | SHA-256 |
|---|---|
| Scan map, 32 B | `ae71c9ef132ed80663954dd5a0dd1c33644937230a2f8f95267ea0d8905e5ce6` |
| Gamma tables, 768 B | `e58f37de3a2019ebf7a5a35c9f85b97bc0dea332cde3ad26b38cde35982051db` |

Both tables were byte for byte the same in the SPI flash of the unit that the images come from
(Verified). Every value of the gamma tables is 255 × (v / 255)^2.2, rounded down (Verified for all 256
inputs).

The settings are not byte for byte the same in every case. Compared between a blank, a random, and a
zero flash, 130 of the 12,288 bytes differ: 40 bytes are checksums, and the other 90 are bytes that
the default values do not set (Inferred).

## See also

- [README](../README.md): identification of the board, sources of the images, and how to write them
- [Restore the factory firmware](https://github.com/aureus-magic/ledpack-firmware/blob/main/docs/how-to/restore-the-factory-firmware.md)
- [Factory firmware](https://github.com/aureus-magic/ledpack-firmware/blob/main/docs/reference/factory-firmware.md):
  start sequence, display method, Wi-Fi start, and update mechanism

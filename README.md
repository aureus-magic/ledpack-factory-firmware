# Factory firmware images for the 64 × 64 Wi-Fi LED backpack (EXYW-A V2.7.4)

[![Verify](https://github.com/aureus-magic/ledpack-factory-firmware/actions/workflows/verify.yml/badge.svg)](https://github.com/aureus-magic/ledpack-factory-firmware/actions/workflows/verify.yml)

Images of the **factory firmware** of Wi-Fi LED backpacks with a 64 × 64 RGB screen, the
controller board **`EX-YW-V01S02`**, and the **LED Space** app. Use them to repair a backpack
whose memory is damaged or erased, or to go back from the
[custom firmware](https://github.com/aureus-magic/ledpack-firmware) to the original state.

> [!WARNING]
> - The images fit **one** controller board. Compare yours with the table in
>   [Is this your board?](#is-this-your-board) before you write anything.
> - The complete way back is verified in software only: a firmware simulator, a simulated programmer,
>   and a CPU emulator. It is not tested on hardware; see [What was tested](#what-was-tested).
> - If your backpack still works, make a backup of it first. Your device ID, your settings, and
>   your programs are not in these files.

We found no public copy of this firmware as of December 2026.

## Is this your board?

| Property | Value |
|---|---|
| Controller board | Marked `EX-YW-V01S02`, `2018.07.25` |
| MCU | GigaDevice `GD32F105RBT6`: 128 KB flash, 64 KB SRAM |
| SPI flash | GigaDevice `GD25Q127C`: 16 MB, JEDEC ID `C8 40 18` |
| Wi-Fi module | 99IOT `AFW121T` (Realtek RTL8710BX) |
| Panel | `P3.75-2121-32S-64X64-V1.2`: 64 × 64 pixels, HUB75E, 1/32 scan |
| Firmware | `EXYW-A#GGMJXZ#V08`, version `V2.7.4`. The [driver for the factory firmware](https://github.com/aureus-magic/led-space-wifi-backpack) shows it as `EXYW-A#GGMJXZ_V2.7.4#V08` |
| Bootloader | `CL_IAP`, version `V0.3` |

**Do not use the images for:**

- backpacks with Bluetooth;
- boards with other markings, even if the backpack looks the same;
- other firmware families, such as `EXYB-…`.

## Files

| File in [`images/`](images/) | Size | Address | Content |
|---|---|---|---|
| `exyw-a_v2.7.4_mcu-flash-128k.bin` | 131,072 bytes | 0x08000000 in the MCU flash | The whole MCU flash: bootloader, parameter page, application |
| `exyw-a_v2.7.4_app-0x08002000.bin` | 93,636 bytes | 0x08002000 in the MCU flash | The application alone; the same bytes as in the file above |
| `exyw-a_v2.7.4_spi-fonts-0x000000.bin` | 1,961,984 bytes | 0x000000 in the SPI flash | Fonts and the table GB2312 to Unicode |

| File | SHA-256 |
|---|---|
| `…mcu-flash-128k.bin` | `106b1b42cdb80f3b5c909ac0f0d730af0fef19fe9845689315ffd5ab22a0f6b0` |
| `…app-0x08002000.bin` | `e55c08fa20886108cf7332aecc47d882ac8a88c91f34c00bef0af9a120495737` |
| `…spi-fonts-0x000000.bin` | `037cff911219852eba61b337e7845c20d38140e18d93e2fafceaab193e711586` |

Check the files after the download:

```bash
shasum -a 256 -c SHA256SUMS
```

On Linux, `sha256sum` works the same way as `shasum -a 256`.

The memory maps, the vectors, and the font layout are in [Image contents](docs/image-contents.md).

### Compare with your own backup

Your `flash.bin` from `tools/swd_read.py dump` in the main repository holds the same application if
this command prints the SHA-256 of `…app-0x08002000.bin`:

```bash
tail -c +8193 flash.bin | head -c 93636 | shasum -a 256
```

## Where the images come from

All files were read from one backpack over SWD, the debug port of the MCU. Its read protection was
off.

| Memory | How the copy was checked |
|---|---|
| MCU flash, 128 KB | Read twice; both copies are identical |
| SPI flash, 16 MB | Each 32 KB block read twice by a helper program in the SRAM of the MCU and compared by CRC-32. Then the MCU read the whole chip a third time, and the CRC-32 of every 1 MB part matched the copy |

### What was left out

The image of the MCU flash is complete. It holds no data of the unit: the device ID is not in it,
and the only Wi-Fi password is the built-in default `12345678`.

The SPI flash was cut after the fonts. Everything from 0x1DF000 was left out:

| Address | Content | Why it is missing |
|---|---|---|
| 0x1DF000-0x1E4FFF | Settings and their second copy | They hold the device ID and the Wi-Fi password of that unit in plain text |
| 0x1E5000-0x1EBFFF | Display tables: scan map and gamma tables | The factory firmware creates them |
| 0x1EC000-0x209FFF | Buffer for a firmware update | Not needed to run |
| 0x20A000-0xFFFFFF | Stored programs; 0x20A000-0x212FFF probably holds the play schedule (Inferred) | They belong to the owner of that unit |

## What the factory firmware rebuilds

The factory firmware writes default values if it finds no valid settings. The fonts are the only part
of the SPI flash that it cannot create. If the chip holds the fonts but no valid settings, expect this
after the first start:

| Item | Value |
|---|---|
| Device ID | `TLVDEFIDV5`, the built-in default |
| Wi-Fi network | `YSTLVDEFIDV5` |
| Wi-Fi password | `12345678`, the factory default. It is publicly known, so change it |
| Scan map and gamma tables | The same bytes as in the unit that the images come from |
| Stored programs | None |

If valid settings are still in the chip behind the fonts, the factory firmware keeps them, with the
old device ID, password, and programs. This is the case when the library of the custom firmware never
grew past 0x1DF000 (1.87 MB) (Verified in the emulator, not tested on hardware).

**Evidence.** [`verify/rebuild_settings.py`](verify/rebuild_settings.py) runs the original machine
code in a CPU emulator with a simulated 16 MB flash that holds only the fonts. The rest is blank,
zero, or random (3 MB behind the fonts). In each of the three cases:

- the first start finishes: 111,105 reads (5,630,351 bytes), 520 page programs, and 37 erased sectors of
  4 KB;
- the second start finishes and changes nothing;
- the fonts stay untouched, and both copies of the settings are equal;
- the scan map, the gamma tables, the network name, and the password have the values in the table.

**Limits of this evidence.** The script runs the part of the start sequence that loads fonts,
settings, and the program directory. It does not run the real SPI driver, the panel, or the Wi-Fi
module, and it does not model time. On a backpack, the first start probably takes several seconds
longer than later ones (an estimate from the number of erase operations).

To run the check yourself (one to two minutes):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install unicorn
.venv/bin/python verify/rebuild_settings.py
```

## Write the images back

The guide and the tools are in the main repository:
**[Restore the factory firmware](https://github.com/aureus-magic/ledpack-firmware/blob/main/docs/how-to/restore-the-factory-firmware.md)**.
You need an ST-Link V2, OpenOCD, Python 3.9 or later, and a computer with Wi-Fi. The commands expect
both repositories in the same folder.

The SPI flash is written over Wi-Fi by the custom firmware, so the custom firmware must run first. The
MCU flash is written over SWD and needs no running firmware.

1. Go to the main repository:

   ```bash
   cd ../ledpack-firmware
   ```

2. Get the custom firmware running:

   - **It is installed:** it runs after you switch the backpack on.
   - **It is not installed,** for example because you repair a backpack with damaged memory: start it
     from SRAM. This does not change the MCU flash. This way follows from the code and was not tested:

     ```bash
     python3 tools/fw_ram.py start firmware/prebuilt/fw_ram.bin
     ```

   If only the MCU flash is damaged and the SPI flash is intact, skip to step 5.

3. Join the network of the custom firmware: `LEDPACK-xxxx` with the password `12345678`, or the name and
   the password that you set.

4. Write the SPI flash. This deletes the library of the custom firmware:

   ```bash
   python3 tools/restore_spi.py ../ledpack-factory-firmware/images/exyw-a_v2.7.4_spi-fonts-0x000000.bin --yes
   ```

5. Write the MCU flash over SWD. The factory firmware starts at the end:

   ```bash
   python3 tools/fw_flash.py restore --backup ../ledpack-factory-firmware/images/exyw-a_v2.7.4_mcu-flash-128k.bin
   ```

6. Keep the power on for at least a minute, so that the first start can finish.

If you have your own backups from before the custom firmware, use them instead of these files. They
bring back your device ID, your settings, and your programs.

The tools do not use `exyw-a_v2.7.4_app-0x08002000.bin`. It is for analysis, and for other programmers
that write the application alone to 0x08002000.

`fw_flash.py` takes only the application area (0x08002000-0x0801FFFF) from the file, and it refuses a
chip with a different bootloader. If the bootloader itself is damaged, or if you replaced the MCU, you
have to write the whole 128 KB image with a tool of your own, such as OpenOCD. That case is not
covered by the guide and was not tested.

### What was tested

| Part | Status |
|---|---|
| Reading the images, and comparing the reads | Verified on one unit |
| First start with the fonts alone | Verified in the emulator, not tested on hardware |
| `fw_flash.py`: erase, write, and read back the application area | Verified on one unit with the custom firmware, not tested with the factory image. `restore` with the factory image is verified against a simulated programmer |
| `restore_spi.py`: write the SPI flash over Wi-Fi | Verified against a simulator with the fonts file; on the unit only with library items of up to 656,688 bytes |
| The SPI flash and the start of the factory firmware, in one run: the simulator of the custom firmware overwrites the SPI flash, `restore_spi.py` writes the fonts file, then the factory start code runs in the emulator | Verified in software, with libraries of 1 MB (the old settings stay) and 4 MB (default settings) |
| The whole sequence on a backpack, then a start of the factory firmware | Not tested |

To repeat the software run (less than a minute), prepare `.venv` as described in
[What the factory firmware rebuilds](#what-the-factory-firmware-rebuilds). You also need a C compiler
and the main repository next to this one:

```bash
.venv/bin/python verify/way_back.py
```

The workflow [Verify](.github/workflows/verify.yml) repeats the checksums, the first start, this run, and
the tests of the tools with these images after every change of the `main` branch.

If you complete the sequence on a backpack, open an issue in the
[main repository](https://github.com/aureus-magic/ledpack-firmware/issues) and describe the result.

## Before you write to the board

- Never change the option bytes or the read protection of the MCU. Removing the protection erases the
  whole MCU flash, including the bootloader.
- Do not let the power fail while a tool writes. A half-written application does not work, but SWD
  still does, so you can repeat the step.
- Connect only GND, SWCLK, and SWDIO of the programmer. The backpack supplies itself.
- Do not publish a dump of your own SPI flash. It holds your device ID and your Wi-Fi password.

## Copyright

The files in `images/` are the work of **Shenzhen Yanse Technology Co., Ltd.**
(深圳市研色科技有限公司, brand BiosLed), and the fonts may have further owners. We do not own them, and
**this repository grants no license for them**. They are published only for repair, so that owners can
restore the original state of these backpacks, and for interoperability.

If you hold the rights and want the files removed, open a
[GitHub issue](https://github.com/aureus-magic/ledpack-factory-firmware/issues) in this repository. We
will remove them.

The scripts in `verify/` are our own work: Copyright (c) 2026 ledpack contributors, under the
[MIT License](https://github.com/aureus-magic/ledpack-firmware/blob/main/LICENSE). That license does
not cover the images.

This is an independent project. It is not affiliated with, endorsed by, or supported by Shenzhen
Yanse Technology Co., Ltd. or any seller of these backpacks. The files come without warranty of any
kind. Writing firmware can make a device unusable, and you do it at your own risk.

## Related repositories

| Repository | Use it for |
|---|---|
| [ledpack-firmware](https://github.com/aureus-magic/ledpack-firmware) | Open firmware for the same board, the backup and restore tools, and the analysis of the [factory firmware](https://github.com/aureus-magic/ledpack-firmware/blob/main/docs/reference/factory-firmware.md) |
| [led-space-wifi-backpack](https://github.com/aureus-magic/led-space-wifi-backpack) | Driver and protocol documentation for a backpack that runs this factory firmware; needs no programmer |

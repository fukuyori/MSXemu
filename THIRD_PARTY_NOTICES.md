# Third-party notices

## FORTH Sigma

Z80 CPU, memory bus and AY components originate from
[ForthSigma](https://github.com/fukuyori/ForthSigma), commit
`5bb81144f57bb46308b95a58703f07b7a648aabd`.
Copyright (c) 2026 fukuyori, MIT: [license](vendor/forth-sigma/LICENSE).
See [source paths and changes](vendor/forth-sigma/ORIGIN.md).

## C-BIOS 0.33

The international and Japanese 60 Hz Main ROMs for MSX1, MSX2 and MSX2+,
the shared Logo/Sub ROMs and the MSX-MUSIC ROM come from the
[official release](https://github.com/cbios/cbios/releases/tag/v0.33).
Their BSD-2-Clause copyright notices, conditions and disclaimers are retained
in [C-BIOS.txt](licenses/C-BIOS.txt). Names, sizes and hashes are fixed in
[manifest.json](firmware/cbios/manifest.json).
The C-BIOS release's machine configurations were used to select these firmware
files and the MSX2/MSX2+ slot layout. Japanese keyboard tables and the limited
CODE/KANA handling were checked in the release's `src/scancodes_jp.asm` and
`src/main.asm`; the firmware is distributed unmodified.
No openMSX implementation code is included.

Original MSX firmware and games are not included. FORTH Sigma and its runtime
dependencies must be installed separately; they are not redistributed here.

## V9938 specification references

VDP commands and their tests were written from the Yamaha/ASCII V9938
[Technical Data Book (1985)](https://map.grauw.nl/resources/video/yamaha_v9938.pdf),
printed pages 54-85. The EQ discrepancy and LINE/boundary assumptions are
documented in [PLAN.md](docs/PLAN.md). No implementation code from other
emulators is incorporated. Reference documents and user game ROMs are not
included in the distribution.

V9958 extensions follow the Yamaha
[V9958 Technical Data Book (1988)](https://map.grauw.nl/resources/video/yamaha_v9958.pdf),
printed pages 5-10, and Grauw's
[YJK explanation](https://map.grauw.nl/articles/yjk/) for color encoding and rounding.
The [openMSX software database](https://github.com/openMSX/openMSX/blob/master/share/softwaredb.xml)
was consulted only to identify the local R-Type Smooth Scroll, Relics and
Jailbreak ROMs by SHA-1.
No VDP implementation code or game ROM is incorporated.

The standard MSX2+ WAIT wiring decision follows the note in
[MSX-Datapack 8.2.2](https://ngs.no.coocan.jp/doc/wiki.cgi/datapack?page=8%BE%CF%20V9958%A4%CE%B9%BD%C0%AE#p5).
The generic ROM-only mapper size limits were checked against
[MSXgl's mapped ROM documentation](https://aoineko.org/msxgl/index.php?title=Create_a_mapped_ROM)
and the [MSX Wiki mapper descriptions](https://www.msx.org/wiki/MegaROM_Mappers).
These sources were used as specifications, without copying implementation code.

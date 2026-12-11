# Third-party notices

## FORTH Sigma

Z80 CPU, memory bus and AY components originate from
[ForthSigma](https://github.com/fukuyori/ForthSigma), commit
`5bb81144f57bb46308b95a58703f07b7a648aabd`.
Copyright (c) 2026 fukuyori, MIT: [license](vendor/forth-sigma/LICENSE).
See [source paths and changes](vendor/forth-sigma/ORIGIN.md).

## C-BIOS 0.33

The international/60 Hz main and logo ROMs for MSX1, MSX2 and MSX2+, the Sub ROM
and the MSX-MUSIC ROM come from the
[official release](https://github.com/cbios/cbios/releases/tag/v0.33).
Their BSD-2-Clause copyright notices, conditions and disclaimers are retained
in [C-BIOS.txt](licenses/C-BIOS.txt). Names, sizes and hashes are fixed in
[manifest.json](firmware/cbios/manifest.json).
The C-BIOS release's machine configurations were used to select these firmware
files, the international/60 Hz profile and the MSX2/MSX2+ slot layout.
No openMSX implementation code is included.

Original MSX firmware and games are not included. FORTH Sigma and its runtime
dependencies must be installed separately; they are not redistributed here.

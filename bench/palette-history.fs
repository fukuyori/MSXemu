\ Compare end-of-frame palette interpretation with captured per-line RGB.
\ MIT copyright 2026 fukuyori. Run from the repository root.
INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS MSX-RESET
6 0 V2-REG! 64 1 V2-REG! 0 2 V2-REG! 2 8 V2-REG!
128 9 V2-REG! V2-TIMING-RESET VRAM 27136 102 FILL
6 16 V2-REG! 112 V2-PALETTE! 0 V2-PALETTE!
22800 DUP CYCLES ! DEVICES-TO
." First line before change (RGB): " PICTURE C@ CELLS V2-RGB + @ . CR
6 16 V2-REG! 7 V2-PALETTE! 0 V2-PALETTE!
48336 DUP CYCLES ! DEVICES-TO
." First line using final palette (RGB): " PICTURE C@ CELLS V2-RGB + @ . CR
." Last line using final palette (RGB): " PICTURE 211 512 * + C@ CELLS V2-RGB + @ . CR
." Captured first line RGB: " RGB-PICTURE L@ . CR
." Captured last line RGB: " RGB-PICTURE 211 2048 * + L@ . CR
.S BYE

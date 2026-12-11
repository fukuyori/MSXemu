\ MSX1 machine, MIT copyright 2026 fukuyori. Load from the project root.
BASE @ DECIMAL
VOCABULARY Z80 ALSO Z80 DEFINITIONS
INCLUDE vendor/forth-sigma/bus.fs
INCLUDE vendor/forth-sigma/cpu.fs
PREVIOUS DEFINITIONS
VOCABULARY MSX ALSO Z80 ALSO MSX DEFINITIONS
-4700 CONSTANT BAD-ROM -4701 CONSTANT BAD-OPTION -4702 CONSTANT BAD-STATE
3579545 CONSTANT CPU-HZ
228 CONSTANT LINE-TICKS 262 CONSTANT FRAME-LINES
\ Machine: 0 MSX1 (TMS9918A), 1 MSX2 (V9938), 2 MSX2+ (V9958). Chosen before reset.
VARIABLE MACHINE
\ Bundled firmware region: 0 international (default), 1 Japanese. Host uses US keys.
VARIABLE REGION
INCLUDE vendor/forth-sigma/ay.fs
INCLUDE src/psg.fs
INCLUDE src/vdp.fs
INCLUDE src/v9938.fs
INCLUDE src/machine.fs
INCLUDE src/files.fs
INCLUDE src/state.fs
PREVIOUS PREVIOUS DEFINITIONS BASE !

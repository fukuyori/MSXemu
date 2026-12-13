"""Self-authored Z80 MSX-MUSIC port/clock/PCM probe. MIT 2026 fukuyori."""
from pathlib import Path


def generate(output, machine=2, frames=120, sustain=False, video=False, psg=False):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    code = bytearray.fromhex('f33100f3')

    def write(reg, value):
        code.extend(bytes([0x3e, reg, 0xd3, 0x7c])+bytes(3))
        code.extend(bytes([0x3e, value, 0xd3, 0x7d])+bytes(21))

    def delay():
        code.extend(bytes.fromhex('0130750b78b120fb'))  # BC=30000; 26 clocks/iteration

    if video:
        for reg, value in [(0,10),(1,64),(9,128)]:
            code.extend(bytes([0x3e,value,0xd3,0x99,0x3e,128+reg,0xd3,0x99]))
    if psg:
        for reg, value in [(0,29),(1,0),(7,62),(8,15)]:
            code.extend(bytes([0x3e,reg,0xd3,0xa0,0x3e,value,0xd3,0xa1]))
    for reg, value in enumerate([0xf1,0xf1,0x10,7,0xf0,0xf0,0x55,0x55]): write(reg, value)
    for ch in range(9):
        write(48+ch, 0)
        write(16+ch, 128+ch*7)
        write(32+ch, 24+(ch&1))
    if not sustain:
        delay(); write(3,0); write(4,0x56); delay()
        for ch in range(9): write(32+ch,8+(ch&1))
        delay(); write(14,63); delay(); write(14,32)
    code.append(0x76)
    rom = b'AB\x10\x40'+bytes(12)+code
    if len(rom)>32768: raise ValueError('Probe too large')
    (output/'probe.rom').write_bytes(rom+bytes(32768-len(rom)))
    stem = output.as_posix()
    script = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
{machine} MACHINE ! LOAD-CBIOS 0 MAPPER ! FALSE MAPPER-AUTO !
S" {stem}/probe.rom" LOAD-CART MSX-RESET
244 SLOT-A ! 160 SUBSLOTS 3 + C! REMAP 16400 R.PC ! 62208 R.SP !
CREATE EVENTS 4096 CELLS ALLOT VARIABLE EVENT# VARIABLE FILE
: TRACE-OUT {{ value port | entry -- }}
 port 255 AND DUP 124 = SWAP 125 = OR IF
  EVENT# @ 1024 >= IF -1 THROW THEN
  EVENTS EVENT# @ 3 * CELLS + TO entry
  CYCLES @ entry ! port 255 AND entry CELL+ ! value entry 2 CELLS + ! 1 EVENT# +!
 THEN value port PORT-WRITE ;
' TRACE-OUT PORT-OUT-XT !
: CAPTURE {frames} 0 DO RUN-FRAME PCM PCM# @ 2* FILE @ WRITE-FILE THROW LOOP ;
S" {stem}/pcm.bin" W/O BIN CREATE-FILE THROW FILE ! CAPTURE FILE @ CLOSE-FILE THROW
S" {stem}/events.bin" W/O BIN CREATE-FILE THROW FILE !
EVENTS EVENT# @ 3 * CELLS FILE @ WRITE-FILE THROW FILE @ CLOSE-FILE THROW
." MUSIC probe: " EVENT# @ . CYCLES @ . MUSIC-NEXT @ . HALTED @ . CR .S BYE
'''
    (output/'probe.fs').write_text(script, encoding='utf-8')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--machine', type=int, choices=[0,1,2], default=2)
    args = parser.parse_args()
    generate(args.output, args.machine)

"""Generate a self-authored NTSC ROM switching G4/G7 twice per field.

MIT copyright 2026 fukuyori. No external ROM assets are included.
"""
import argparse
from pathlib import Path
from vram_address_probe import register


def generate(out):
    out.mkdir(parents=True, exist_ok=False)
    code = bytearray(b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0'))
    code += register(0, 22)+register(1, 64)+register(8, 2)
    code += register(9, 128)+register(19, 100)+register(23, 0)+register(15, 2)
    start = 0x4000+len(code)
    # S#2 VR becomes 1: enter G4 during vertical blank.
    code += bytes.fromhex('db99e64028fa')+register(0, 22)
    # S#2 VR becomes 0: select FH and wait for active line 100.
    code += bytes.fromhex('db99e64020fa')+register(15, 1)
    code += bytes.fromhex('db99e60128fa')+register(0, 30)+register(15, 2)
    # Count completed G4/G7 pairs in RAM; DI leaves CPU interrupt handling off.
    code += bytes.fromhex('2141c134')+bytes([0xC3, start & 255, start >> 8])
    (out/'stress.rom').write_bytes(code+bytes(32768-len(code)))
    root = out.resolve().as_posix()
    (out/'warm.fs').write_text(f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/stress.rom" LOAD-CART MSX-RESET
: WARM 600 0 DO RUN-FRAME LOOP ; WARM
S" {root}/warm.mss" MSX-SAVE
." Mode: " V2-MODE . ." Pairs modulo 256: " $C141 READ . CR .S BYE
''', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    generate(parser.parse_args().output)

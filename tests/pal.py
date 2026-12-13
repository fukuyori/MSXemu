"""PAL timing, audio continuity, and checksummed snapshot migration regressions."""
import struct
from state_formats import sigmsx02
import zlib


def state_crc(data):
    struct.pack_into('<I', data, 8, len(data))
    struct.pack_into('<I', data, 32, zlib.crc32(data[64:]))
    struct.pack_into('<I', data, 36, zlib.crc32(data[:36]))


def pal_tests(root, out, msx2_forth, forth):
    for machine in (1, 2):
        msx2_forth(f'pal-timing-{machine}', machine, r'''
: AT DUP CYCLES ! DEVICES-TO ;
: FH 1 15 V2-REG! V2-STATUS@ 1 AND ;
: SETUP { ln -- }
 MSX-RESET 6 0 V2-REG! 64 1 V2-REG! ln 9 V2-REG! V2-TIMING-RESET ;
: TIMING { ln | top boundary epoch samples -- }
 ln SETUP V2-TOP @ TO top 262 top - TO boundary
 100 LINE-TICKS * AT ln 2 OR 9 V2-REG!
 FRAME-LINES 262 = ASSERT V2-PAL @ 0= ASSERT
 boundary LINE-TICKS * 1- AT V2-PAL @ 0= ASSERT
 boundary LINE-TICKS * AT V2-PAL @ 1 = ASSERT FRAME-LINES 289 = ASSERT
 289 LINE-TICKS * AT VFRAMES @ 1 = ASSERT VLINE @ 0= ASSERT FRAME-LINES 313 = ASSERT
 V2-EPOCH @ TO epoch 0 PCM# !
 epoch 313 LINE-TICKS * + AT VFRAMES @ 2 = ASSERT FRAME-LINES 313 = ASSERT
 PCM# @ DUP 957 <= SWAP 956 >= AND ASSERT
 epoch 313 LINE-TICKS * + TO epoch
 ln 9 V2-REG! V2-PAL @ 1 = ASSERT
 epoch 313 top 27 + - LINE-TICKS * + AT
 V2-PAL @ 0= ASSERT FRAME-LINES 286 = ASSERT
 epoch 286 LINE-TICKS * + AT VFRAMES @ 3 = ASSERT FRAME-LINES 262 = ASSERT
 \ Vertical status remains tied to active display height, independent of PAL.
 ln SETUP ln 2 OR 9 V2-REG!
 289 LINE-TICKS * AT
 VSTART @ ACTIVE-LINES LINE-TICKS * + 33 + AT
 2 15 V2-REG! V2-STATUS@ 64 AND 0= ASSERT
 CYCLES @ 1+ AT V2-STATUS@ 64 AND 64 = ASSERT
 VSTATUS @ 128 AND 128 = ASSERT
 \ PAL supports the full 8-bit FH comparison, including 255.
 ln SETUP ln 2 OR 9 V2-REG! 289 LINE-TICKS * AT
 V2-EPOCH @ TO epoch 255 19 V2-REG!
 epoch 255 LINE-TICKS * 214 + + AT FH 1 = ASSERT
 epoch 256 LINE-TICKS * 34 + + AT FH 0= ASSERT
 \ Late NTSC->PAL writes wait until the following physical frame.
 ln SETUP boundary 1+ LINE-TICKS * AT ln 2 OR 9 V2-REG!
 262 LINE-TICKS * AT FRAME-LINES 262 = ASSERT V2-PAL @ 0= ASSERT
 262 boundary + LINE-TICKS * AT V2-PAL @ 1 = ASSERT FRAME-LINES 289 = ASSERT
 \ Cancelling the request before the latch keeps the frame NTSC.
 ln SETUP ln 2 OR 9 V2-REG! ln 9 V2-REG!
 262 LINE-TICKS * AT FRAME-LINES 262 = ASSERT VFRAMES @ 1 = ASSERT ;
0 TIMING 128 TIMING
\ Actual CPU OUT instructions select PAL, with no host-side register shortcut.
CREATE PAL-PROGRAM $F3 C, $3E C, $82 C, $D3 C, $99 C,
 $3E C, $89 C, $D3 C, $99 C, $76 C,
: CPU-PAL
 MSX-RESET 192 SLOT-A ! 128 SUBSLOTS 3 + C! REMAP
 10 0 DO PAL-PROGRAM I + C@ $C000 I + WRITE LOOP $C000 R.PC !
 1000 RUN CYCLES @ DEVICES-TO 9 VR@ 130 = ASSERT V2-PAL @ 0= ASSERT
 RUN-FRAME V2-PAL @ 1 = ASSERT FRAME-LINES 313 = ASSERT
 V2-EPOCH @ 279 LINE-TICKS * = ASSERT ; CPU-PAL
CREATE PAL-MAIN $FB C, $00 C, $18 C, $FE C,
CREATE PAL-ISR $3E C, $01 C, $32 C, $00 C, $C4 C, $F3 C, $76 C,
: PAL-IRQ { | edge -- }
 4 0 DO PAL-MAIN I + C@ $C000 I + WRITE LOOP
 7 0 DO PAL-ISR I + C@ $C300 I + WRITE LOOP
 0 $C1FF WRITE $C3 $C200 WRITE
 $C1 R.I ! 2 R.IM ! $C000 R.PC ! $FF00 R.SP ! 0 HALTED !
 255 19 V2-REG! 22 0 V2-REG!
 V2-EPOCH @ 255 LINE-TICKS * + 214 + TO edge
 INT-FROM @ edge = ASSERT edge 1- RUN $C400 READ 0= ASSERT
 edge 100 + RUN CYCLES @ DEVICES-TO $C400 READ 1 = ASSERT ; PAL-IRQ
''')
        # Preserve both a pending request and the hybrid interval after latching.
        for line in (100, 231, 280, 400):
            name = f'pal-resume-{machine}-{line}'
            msx2_forth(name, machine, f'''
: AT DUP CYCLES ! DEVICES-TO ;
128 9 V2-REG! V2-TIMING-RESET 130 9 V2-REG!
{line} LINE-TICKS * AT
S" build/validation/{name}-start.mss" MSX-SAVE
: FRAMES 100 0 DO RUN-FRAME LOOP ; FRAMES
S" build/validation/{name}-direct.mss" MSX-SAVE
S" build/validation/{name}-start.mss" MSX-LOAD FRAMES
S" build/validation/{name}-restore.mss" MSX-SAVE
''')
            assert (out/f'{name}-direct.mss').read_bytes() == (out/f'{name}-restore.mss').read_bytes()

        name = f'pal-legacy-{machine}'
        msx2_forth(name, machine, f'''
128 9 V2-REG! V2-TIMING-RESET 130 9 V2-REG!
22800 DUP CYCLES ! DEVICES-TO RGB-RESTORE
S" build/validation/{name}-source.mss" MSX-SAVE
''')
        source = sigmsx02((out/f'{name}-source.mss').read_bytes())
        variables = struct.unpack_from('<I', source, 24)[0]
        blocks = struct.unpack_from('<I', source, 28)[0]
        end = 64 + variables*8
        for stage, missing, rgb in [('pre-pal', 32, 0), ('stage4', 32, 434176), ('stage3', 48, 434176)]:
            legacy = source[:end-missing] + source[end:len(source)-rgb]
            struct.pack_into('<I', legacy, 24, variables-missing//8)
            struct.pack_into('<I', legacy, 28, blocks-bool(rgb))
            state_crc(legacy)
            path = out/f'{name}-{stage}.mss'
            path.write_bytes(legacy)
            msx2_forth(f'{name}-{stage}-load', machine, f'''
S" build/validation/{path.name}" MSX-LOAD
V2-PAL @ 0= ASSERT FRAME-LINES 262 = ASSERT CYCLES @ 22800 = ASSERT
S" build/validation/{name}-{stage}-upgraded.mss" MSX-SAVE
230 LINE-TICKS * DUP CYCLES ! DEVICES-TO
V2-PAL @ 1 = ASSERT FRAME-LINES 289 = ASSERT
''')
            assert sigmsx02((out/f'{name}-{stage}-upgraded.mss').read_bytes()) == source
        # Recompute CRCs so rejection checks semantics, not just damaged bytes.
        for cell, value in enumerate((2, 43, 312, 228)):
            invalid = bytearray(source)
            struct.pack_into('<q', invalid, end-32+cell*8, value)
            state_crc(invalid)
            path = out/f'{name}-invalid-{cell}.mss'
            path.write_bytes(invalid)
            msx2_forth(f'{name}-reject-{cell}', machine, f'''
S" build/validation/{name}-source.mss" MSX-LOAD
S" build/validation/{path.name}" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/{name}-rejected.mss" MSX-SAVE
''')
            assert (out/f'{name}-source.mss').read_bytes() == (out/f'{name}-rejected.mss').read_bytes()
    forth('pal-msx1-ntsc', r''': ASSERT 0= IF -1 THROW THEN ;
LOAD-CBIOS S" build/fixtures/demo.rom" LOAD-CART MSX-RESET
130 9 VREG + C! FRAME-LINES 262 = ASSERT
59736 DUP CYCLES ! DEVICES-TO VFRAMES @ 1 = ASSERT VLINE @ 0= ASSERT
''')

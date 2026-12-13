"""R12 CPU port protocol, RGB history, and legacy pending-write migration."""
import importlib.util
from pathlib import Path
import tempfile


def palette_tests(root, out, msx2_forth, run):
    spec = importlib.util.spec_from_file_location('palette_probe', root/'bench/palette_latch_probe.py')
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    # Independently observed reference rows: palette 3 RB/G, R#7, R#16.
    colors = [(82, 6, 0), (82, 6, 0), (17, 6, 17), (17, 6, 17),
              (82, 6, 0), (82, 6, 0), (17, 6, 17), (3, 6, 0),
              (3, 6, 0), (82, 6, 82)]
    expected = b''.join(bytes(6)+bytes([rb, g])+bytes(24)+bytes([r7, 4]) for rb, g, r7 in colors)
    for machine in (1, 2):
        capture = Path(tempfile.mkdtemp(prefix=f'palette-cpu-{machine}-', dir=out))/'capture'
        probe.generate(capture)
        script = capture/'sigma.fs'
        script.write_text(script.read_text().replace('1 MACHINE !', f'{machine} MACHINE !'), encoding='utf-8')
        text = run([str(script.relative_to(root))], 'Rows: 10')
        assert '<0>' in text
        actual = (capture/'native.bin').read_bytes()
        assert actual == expected, (machine, actual.hex(), expected.hex())

        name = f'palette-history-{machine}'
        setup = r'''
: AT DUP CYCLES ! DEVICES-TO ;
: VW! ( value reg -- ) SWAP V2-CONTROL! 128 OR V2-CONTROL! ;
: COLOR6 ( rb -- ) 6 16 VW! V2-PALETTE! 0 V2-PALETTE! ;
: SETUP
 MSX-RESET 6 0 VW! 64 1 VW! 0 2 VW! 2 8 VW!
 128 9 VW! V2-TIMING-RESET VRAM 65536 102 FILL 112 COLOR6 ;
: RGB@ ( y -- rgb ) 2048 * RGB-PICTURE + L@ ;
: FINISH 0 V2-PALETTE! 48336 AT ;
'''
        msx2_forth(name, machine, setup + fr'''
SETUP 22800 AT
0 RGB@ $FF0000 = ASSERT 99 RGB@ $FF0000 = ASSERT
6 16 VW! 7 V2-PALETTE! V2-PALLATCH @ 1 = ASSERT
S" build/validation/{name}-mid.mss" MSX-SAVE FINISH
0 RGB@ $FF0000 = ASSERT 99 RGB@ $FF0000 = ASSERT
100 RGB@ $0000FF = ASSERT 211 RGB@ $0000FF = ASSERT
S" build/validation/{name}-direct.mss" MSX-SAVE
S" build/validation/{name}-mid.mss" MSX-LOAD
V2-LEGACY-LATCH? 0= ASSERT 0 RGB@ $FF0000 = ASSERT FINISH
S" build/validation/{name}-restored.mss" MSX-SAVE
\ Switching GRAPHIC4 -> GRAPHIC7 must not reinterpret earlier RGB lines.
SETUP 22800 AT 14 0 VW! 48336 AT
0 RGB@ $FF0000 = ASSERT
100 RGB@ G7-RGB 102 CELLS + @ = ASSERT
211 RGB@ G7-RGB 102 CELLS + @ = ASSERT
\ The 192-line profile stores active RGB at rows 10..201 inside the canvas.
SETUP 0 9 VW! V2-TIMING-RESET 22800 AT
7 COLOR6 43776 AT
10 RGB@ $FF0000 = ASSERT 109 RGB@ $FF0000 = ASSERT
110 RGB@ $0000FF = ASSERT 201 RGB@ $0000FF = ASSERT
''')
        assert (out/f'{name}-direct.mss').read_bytes() == (out/f'{name}-restored.mss').read_bytes()
        # Legacy marker + both distinct pending values. Resave after each stage.
        name = f'palette-legacy-{machine}'
        msx2_forth(name, machine, setup + fr'''
MSX-RESET 1 AT 3 16 VW!
17 VFIRST ! 82 V2-PALFIRST ! 1 VLATCH ! 1 V2-PALLATCH ! 4 VDRAW !
S" build/validation/{name}-old.mss" MSX-SAVE
S" build/validation/{name}-old.mss" MSX-LOAD
V2-LEGACY-LATCH? ASSERT VFIRST @ 17 = ASSERT V2-PALFIRST @ 82 = ASSERT
S" build/validation/{name}-bridge.mss" MSX-SAVE
S" build/validation/{name}-bridge.mss" MSX-LOAD V2-LEGACY-LATCH? ASSERT
135 V2-CONTROL! 7 VR@ 17 = ASSERT V2-LEGACY-LATCH? ASSERT
22801 AT V2-LEGACY-LATCH? ASSERT
S" build/validation/{name}-half.mss" MSX-SAVE
6 V2-PALETTE!
PALREG 6 + C@ 82 = ASSERT PALREG 7 + C@ 6 = ASSERT V2-LEGACY-LATCH? 0= ASSERT
S" build/validation/{name}-direct.mss" MSX-SAVE
S" build/validation/{name}-half.mss" MSX-LOAD V2-LEGACY-LATCH? ASSERT
6 V2-PALETTE! V2-LEGACY-LATCH? 0= ASSERT
S" build/validation/{name}-restored.mss" MSX-SAVE
\ Once the bridge finishes, all subsequent writes use the shared first byte.
3 16 VW! 82 V2-PALETTE! 17 V2-CONTROL! 6 V2-PALETTE! 135 V2-CONTROL!
7 VR@ 17 = ASSERT PALREG 6 + C@ 17 = ASSERT V2-LEGACY-LATCH? 0= ASSERT
\ Cancellation ends the bridge too; status/VRAM reads preserve a pending palette.
: CANCEL-CASES
 3 0 DO
  MSX-RESET 1 AT 1 VLATCH ! 28 VDRAW !
  I CASE 0 OF V2-STATUS@ DROP ENDOF 1 OF V2-DATA@ DROP ENDOF 2 OF 0 V2-DATA! ENDOF ENDCASE
  VLATCH @ 0= ASSERT V2-LEGACY-LATCH? 0= ASSERT
 LOOP
 MSX-RESET 1 AT 1 VLATCH ! 1 V2-PALLATCH ! 82 V2-PALFIRST ! 28 VDRAW !
 V2-STATUS@ DROP V2-LEGACY-LATCH? ASSERT
 6 V2-PALETTE! V2-LEGACY-LATCH? 0= ASSERT
 \ R#16 cancels the palette half only inside the explicitly restored old model.
 MSX-RESET 1 AT 3 VFIRST ! 1 VLATCH ! 1 V2-PALLATCH ! 28 VDRAW !
 144 V2-CONTROL! V2-PALLATCH @ 0= ASSERT V2-LEGACY-LATCH? 0= ASSERT ; CANCEL-CASES
\ Old MSX2 indexed output is expanded on load; an absent old FH tag is supported.
SETUP 22800 AT {'RGB-PICTURE RGB-PICTURE# ERASE' if machine == 1 else ''} 0 VDRAW !
S" build/validation/{name}-indexed.mss" MSX-SAVE
S" build/validation/{name}-indexed.mss" MSX-LOAD
0 RGB@ $FF0000 = ASSERT VDRAW @ 12 AND 12 = ASSERT
''')
        assert (out/f'{name}-direct.mss').read_bytes() == (out/f'{name}-restored.mss').read_bytes()
        for label, control, palette in [('control-only', 1, 0), ('palette-only', 0, 1), ('idle', 0, 0)]:
            msx2_forth(f'{name}-{label}', machine, setup + f'''
MSX-RESET 1 AT 3 16 VW!
17 VFIRST ! 82 V2-PALFIRST ! {control} VLATCH ! {palette} V2-PALLATCH ! 4 VDRAW !
S" build/validation/{name}-{label}.mss" MSX-SAVE
S" build/validation/{name}-{label}.mss" MSX-LOAD
V2-LEGACY-LATCH? {bool(control or palette) and '-1' or '0'} = ASSERT
''' + (r'''
82 V2-PALETTE! 135 V2-CONTROL! V2-LEGACY-LATCH? ASSERT
6 V2-PALETTE! PALREG 6 + C@ 82 = ASSERT
''' if control else r'''
6 V2-PALETTE! PALREG 6 + C@ 82 = ASSERT
''' if palette else '') + 'V2-LEGACY-LATCH? 0= ASSERT\n')
        # No R12 tag may be silently lost; a bridge with no pending write is invalid.
        msx2_forth(f'palette-invalid-{machine}', machine, setup + f'''
MSX-RESET 1 AT S" build/validation/palette-valid-{machine}.mss" MSX-SAVE
28 VDRAW ! S" build/validation/palette-bad-{machine}.mss" MSX-SAVE
S" build/validation/palette-valid-{machine}.mss" MSX-LOAD
S" build/validation/palette-bad-{machine}.mss" ' MSX-LOAD CATCH DUP -4702 = ASSERT DROP 2DROP
S" build/validation/palette-after-{machine}.mss" MSX-SAVE
''')
        assert (out/f'palette-valid-{machine}.mss').read_bytes() == (out/f'palette-after-{machine}.mss').read_bytes()
    # V9958-only registers must not enable scrolling/YJK/masking on MSX2.
    msx2_forth('palette-msx2-profile', 1, setup + r'''
SETUP 27 25 VW! 33 26 VW! 7 27 VW! 22800 AT
0 RGB@ $FF0000 = ASSERT
''')

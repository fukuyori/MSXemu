"""R14 CPU S#2 boundary probe, MIT copyright 2026 fukuyori.

Capture the bus-access time, not the later instruction breakpoint time.
The reference records a read-I/O timestamp and the resulting A at the next PC.
"""
import argparse
import json
from pathlib import Path


def generate(out, machine):
    out.mkdir(parents=True, exist_ok=False)
    root = out.resolve().as_posix()
    rom = b'AB\x10\x40'+bytes(12)+bytes.fromhex('f33100f0db99c31440')
    (out/'poll.rom').write_bytes(rom+bytes(32768-len(rom)))
    cases = [{'name': name, 'r0': r0, 'r1': base | enabled, 'r9': r9}
             for name, r0, base in [('text1', 0, 16), ('text2', 4, 16),
                                    ('gfx4', 6, 0), ('gfx6', 10, 0), ('gfx7', 14, 0)]
             for r9 in (0, 128, 2, 130) for enabled in (0, 64)]
    (out/'cases.json').write_text(json.dumps(cases, indent=2)+'\n')
    forth = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
{machine} MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/poll.rom" LOAD-CART MSX-RESET
: FRAMES 0 ?DO RUN-FRAME LOOP ; 600 FRAMES
VARIABLE PROBE-CASE VARIABLE PROBE-ON VARIABLE UNTIL-TICK
: CHECK-ROM R.PC @ DUP 16404 = SWAP 16406 = OR 0= IF -1 THROW THEN ; CHECK-ROM
: SAMPLE {{ v | y x -- }}
 VLINE @ TO y CYCLES @ VSTART @ - TO x
 y 20 40 WITHIN IF ." HR " PROBE-CASE @ . v 32 AND . y . x . CR THEN
 y 0= y ACTIVE-LINES = OR y ACTIVE-LINES 1- = OR y FRAME-LINES 1- = OR IF
  ." VR " PROBE-CASE @ . v 64 AND . y . x . CR THEN ;
: PROBE-IN {{ port | v -- byte }}
 port PORT-READ TO v PROBE-ON @ port 255 AND 153 = AND IF v SAMPLE THEN v ;
' PROBE-IN PORT-IN-XT !
: CASE-RUN {{ id r0 r1 r9 -- }}
 0 PROBE-ON ! id PROBE-CASE ! r0 0 V2-REG! r1 1 V2-REG! r9 9 V2-REG!
 0 18 V2-REG! 2 15 V2-REG! 3 FRAMES
 -1 PROBE-ON ! CYCLES @ FRAME-LINES LINE-TICKS * 24 * + UNTIL-TICK !
 BEGIN CYCLES @ UNTIL-TICK @ < WHILE CYCLES @ 1+ RUN CYCLES @ DEVICES-TO REPEAT 0 PROBE-ON ! ;
'''
    for i, c in enumerate(cases):
        forth += f"{i} {c['r0']} {c['r1']} {c['r9']} CASE-RUN\n"
    (out/'sigma.fs').write_text(forth+'.S BYE\n', encoding='utf-8')
    tcl = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
set f [open {ROOT/reference.tsv} w]
set probe_id -1
set probe_rows {CASES}
set probe_enabled 0
proc probe_start {} {
 global probe_id probe_rows f
 incr probe_id
 if {$probe_id == [llength $probe_rows]} {close $f;exit}
 if {[reg PC] ni {16404 16406}} {puts $f ERROR;close $f;exit}
 lassign [lindex $probe_rows $probe_id] r0 r1 r9
 vdpreg 0 $r0;vdpreg 1 $r1;vdpreg 9 $r9;vdpreg 18 0;vdpreg 15 2
 after time 0.05 probe_measure
}
proc probe_measure {} {global probe_enabled;set probe_enabled 1;after time 0.5 probe_stop}
proc probe_stop {} {global probe_enabled;set probe_enabled 0;probe_start}
proc probe_stamp {} {
 global probe_enabled probe_x probe_y
 if {!$probe_enabled} {return}
 set probe_y [machine_info VDP_msx_y_pos];set probe_x [machine_info VDP_cycle_in_line]
}
proc probe_sample {} {
 global f probe_enabled probe_id probe_x probe_y probe_rows
 if {!$probe_enabled} {return}
 set a [reg A];set lines [expr {([lindex [lindex $probe_rows $probe_id] 2] & 128) ? 212 : 192}]
 if {$probe_y >= 20 && $probe_y < 40} {puts $f "HR $probe_id [expr {$a & 32}] $probe_y $probe_x"}
 if {$probe_y in [list -1 0 [expr {$lines-1}] $lines]} {puts $f "VR $probe_id [expr {$a & 64}] $probe_y $probe_x"}
}
debug watchpoint create -type read_io -address 153 -command probe_stamp
debug breakpoint create -address 16406 -command probe_sample
after time 10 probe_start
set power on
'''.replace('ROOT', root).replace('CASES', ' '.join(
        '{'+f"{c['r0']} {c['r1']} {c['r9']}"+'}' for c in cases))
    (out/'reference.tcl').write_text(tcl, encoding='utf-8')


def compare(out):
    cases = json.loads((out/'cases.json').read_text())
    result = {}
    for source in ('native', 'reference'):
        rows = [[] for _ in cases]
        coverage = [{'HR': set(), 'VR-before': set(), 'VR-after': set()} for _ in cases]
        for line in (out/f'{source}.tsv').read_text().splitlines():
            if line.strip() == '<0>':
                continue
            kind, ident, value, y, x = line.split()
            ident, value, y, x = map(int, (ident, value, y, x))
            assert kind in ('HR', 'VR') and 0 <= ident < len(cases)
            if source == 'reference':
                assert x % 6 == 0
                x //= 6
            assert 0 <= x < 228
            c = cases[ident]
            height, total = (212 if c['r9'] & 128 else 192), (313 if c['r9'] & 2 else 262)
            if source == 'native' and y == total-1:
                y = -1
            if kind == 'HR':
                coverage[ident]['HR'].add(x)
                low, high = (49, 209) if c['name'].startswith('text') else (38, 214)
                expected = 0 if low <= x < high else 32
            else:
                if y == -1:
                    coverage[ident]['VR-before'].add(x)
                if y == height:
                    coverage[ident]['VR-after'].add(x)
                expected = 0 if (y == -1 and x >= 34) or y in (0, height-1) or (y == height and x < 34) else 64
            rows[ident].append((kind, value == expected))
        assert all(any(k == 'HR' for k, _ in r) and any(k == 'VR' for k, _ in r) for r in rows)
        assert all(values == set(range(228)) for c in coverage for values in c.values()), source
        result[source] = [{'case': c, 'samples': len(r), 'mismatches': sum(not ok for _, ok in r)}
                          for c, r in zip(cases, rows)]
    (out/'comparison.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({n: {'cases': len(r), 'samples': sum(x['samples'] for x in r),
                          'mismatches': sum(x['mismatches'] for x in r)} for n, r in result.items()}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--machine', choices=('msx2', 'msx2+'), default='msx2')
    p.add_argument('--compare', action='store_true')
    a = p.parse_args()
    compare(a.output) if a.compare else generate(a.output, 1 if a.machine == 'msx2' else 2)

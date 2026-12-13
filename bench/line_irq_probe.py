"""Generate a self-authored CPU S#1 polling probe for MSX2 (MIT, 2026 fukuyori).

Outputs a ROM, a Sigma runner and an openMSX Tcl script. No game data/code.
The reference machine must use the same bundled C-BIOS as the Sigma runner.
"""
import argparse
from pathlib import Path


def generate(out):
    out.mkdir(parents=True, exist_ok=False)
    # DI; LD SP,F000; loop: IN A,(99); JP loop. The BIOS ISR cannot read S#1.
    code = bytes.fromhex('f33100f0db99c31440')
    rom = b'AB\x10\x40' + bytes(12) + code
    (out / 'poll.rom').write_bytes(rom + bytes(32768 - len(rom)))
    root = out.resolve().as_posix()
    forth = f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! 0 REGION ! LOAD-CBIOS 0 MAPPER !
S" {root}/poll.rom" LOAD-CART
VARIABLE PROBE-SCROLL VARIABLE PROBE-TARGET VARIABLE OLD VARIABLE STARTED
: SAMPLE {{ | value -- }}
 R.PC @ 16406 = IF
  R.A C@ 1 AND TO value value OLD @ <> IF
   PROBE-SCROLL @ . PROBE-TARGET @ . value . VLINE @ . CYCLES @ VSTART @ - . CR
   value OLD !
  THEN
 THEN ;
: CASE-RUN {{ scroll target -- }}
 scroll PROBE-SCROLL ! target PROBE-TARGET ! MSX-RESET 600 0 DO RUN-FRAME LOOP
 R.PC @ DUP 16404 = SWAP 16406 = OR 0= IF ." ROM did not start" CR -1 THROW THEN
 4 0 V2-REG! 64 1 V2-REG! 128 9 V2-REG! 1 15 V2-REG!
 scroll 23 V2-REG! target 19 V2-REG! 0 V2-FH ! -1 OLD !
 CYCLES @ STARTED !
 BEGIN CYCLES @ STARTED @ - 64432 < WHILE
  CYCLES @ 1+ RUN CYCLES @ DEVICES-TO SAMPLE
 REPEAT ;
0 23 CASE-RUN 130 76 CASE-RUN 0 255 CASE-RUN 255 1 CASE-RUN
." DONE" CR .S BYE
'''
    (out / 'sigma.fs').write_text(forth, encoding='utf-8')
    tcl = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
set f [open {ROOT/reference.tsv} w]
set cases {{0 23} {130 76} {0 255} {255 1}}
set enabled 0
proc nextcase {} {
 global cases scroll target previous enabled f
 if {[llength $cases] == 0} {close $f; exit}
 if {[reg PC] ni {16404 16406} || [binary encode hex [debug read_block memory 16400 9]] ne "f33100f0db99c31440"} {
  puts $f "ERROR: probe ROM did not start"; close $f; exit
 }
 lassign [lindex $cases 0] scroll target
 set cases [lrange $cases 1 end]
 vdpreg 0 4
 vdpreg 1 64
 vdpreg 9 128
 vdpreg 15 1
 vdpreg 23 $scroll
 vdpreg 19 $target
 set previous -1
 set enabled 1
 after time 0.018 nextcase
}
proc sample {} {
 global f scroll target previous enabled
 if {!$enabled} {return}
 set value [expr {[reg A] & 1}]
 if {$value != $previous} {
  puts $f "$scroll $target $value [machine_info VDP_msx_y_pos] [machine_info VDP_cycle_in_line]"
  flush $f; set previous $value
 }
}
debug breakpoint create -address 16406 -command sample
# Three emulated seconds was too early for this C-BIOS logo; verify at ten.
after time 10 nextcase
set power on
'''.replace('ROOT', root)
    (out / 'reference.tcl').write_text(tcl, encoding='utf-8')
    boundary = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
set f [open {ROOT/boundary.tsv} w]
set probe_cases {}
foreach probe_reg9 {0 128 2 130} {
 foreach probe_target {191 192 211 212 223 224 225 230 234 235 236 237 238 239 240 241 242 243 244 245 246 247 248 254 255} {
  lappend probe_cases [list $probe_reg9 $probe_target]
 }
}
set probe_enabled 0
proc probe_next {} {
 global probe_cases probe_reg9 probe_target probe_enabled probe_seen f
 if {$probe_enabled} {puts $f "$probe_reg9 $probe_target $probe_seen";flush $f}
 if {[llength $probe_cases] == 0} {close $f;exit}
 if {[reg PC] ni {16404 16406} || [binary encode hex [debug read_block memory 16400 9]] ne "f33100f0db99c31440"} {
  puts $f "ERROR: probe ROM did not start";close $f;exit
 }
 lassign [lindex $probe_cases 0] probe_reg9 probe_target
 set probe_cases [lrange $probe_cases 1 end]
 set probe_seen 0
 set probe_enabled 1
 vdpreg 0 4
 vdpreg 1 64
 vdpreg 9 $probe_reg9
 vdpreg 15 1
 vdpreg 23 0
 vdpreg 19 $probe_target
 after time 0.022 probe_next
}
proc probe_sample {} {
 global probe_enabled probe_seen
 if {$probe_enabled && ([reg A] & 1)} {set probe_seen 1}
}
debug breakpoint create -address 16406 -command probe_sample
after time 10 probe_next
set power on
'''.replace('ROOT', root)
    (out / 'boundary.tcl').write_text(boundary, encoding='utf-8')
    toggle = '''set renderer none
set throttle off
set save_settings_on_exit off
set save_setup_at_exit_depth none
set f [open {ROOT/ie-toggle.tsv} w]
set probe_case -1
set probe_phase -1
proc probe_next {} {
 global probe_case probe_phase f
 incr probe_case
 if {$probe_case == 2} {close $f;exit}
 if {[reg PC] ni {16404 16406}} {puts $f "ERROR: probe ROM not started";close $f;exit}
 vdpreg 0 [expr {$probe_case == 0 ? 6 : 22}]
 vdpreg 1 64
 vdpreg 9 128
 vdpreg 15 1
 vdpreg 23 0
 vdpreg 19 10
 set probe_phase 0
}
proc probe_sample {} {
 global probe_case probe_phase f
 if {$probe_phase < 0} {return}
 set a [expr {[reg A] & 1}]
 if {$probe_phase == 0 && !$a} {return}
 puts $f "$probe_case $probe_phase $a [machine_info VDP_msx_y_pos] [machine_info VDP_cycle_in_line]"
 flush $f
 if {$probe_case == 0} {
  if {$probe_phase == 0} {vdpreg 0 22}
  if {$probe_phase == 2} {vdpreg 0 6}
 } else {
  if {$probe_phase == 0} {vdpreg 0 6}
  if {$probe_phase == 1} {vdpreg 0 22}
 }
 incr probe_phase
 if {$probe_phase == 5} {probe_next}
}
debug breakpoint create -address 16406 -command probe_sample
after time 10 probe_next
set power on
'''.replace('ROOT', root)
    (out / 'ie-toggle.tcl').write_text(toggle, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True,
                        help='new output directory; refuses to overwrite')
    args = parser.parse_args()
    generate(args.output)

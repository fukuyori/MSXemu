"""R19 self-authored CPU mapper/RTC probe, MIT copyright 2026 fukuyori.

Only the test ROM writes the ports. A stopped RTC clock isolates register masks
from wall-clock time. Reference output is intercepted after actual CPU OUTs.
"""
import argparse
import json
from pathlib import Path


def generate(out):
    out.mkdir(parents=True,exist_ok=False);root=out.resolve().as_posix()
    code=bytearray(bytes.fromhex('f33100f0'));cases=[]
    def output(port,value):code.extend((0x3e,value,0xd3,port))
    def read(port,case):
        code.extend((0xdb,port,0xd3,47));cases.append(case)
    def select(reg):output(180,reg)
    def rtc(reg,value):select(reg);output(181,value)
    def mode(bank):rtc(13,bank)
    # Keep each clock-digit write independent and within a coherent 24h date.
    # CALL is safe here: mapper RAM is selected in page 3, with interrupts off.
    code.extend((0xc3,0,0));jump=len(code)-2;clock_init=0x4010+len(code)
    mode(1);rtc(10,1);mode(0)
    for reg,value in enumerate((0,0,0,0,0,0,0,1,0,1,0,0,0)):rtc(reg,value)
    code.append(0xc9);code[jump:jump+2]=(0x4010+len(code)).to_bytes(2,'little')
    masks=(15,7,15,7,15,3,7,15,3,15,1,15,15)
    radices=(10,6,10,6,10,3,7,10,4,10,2,10,10)
    def prepare(bank,reg,value):
        if bank==0:
            code.extend((0xcd,clock_init&255,clock_init>>8))
            if reg==7:rtc(8,1)  # 10..19 days permit every decimal units digit.
            if reg==9 and value&masks[reg]==0:rtc(10,1)  # October permits a units 0.
        select(reg)
    def legal(bank,reg,value):return bank!=0 or (value&masks[reg])<radices[reg]
    for port in range(252,256):read(port,dict(kind='mapper-boot',port=port))
    # Valid clock contents still exist here, before deliberately exercising nibbles.
    for value in range(16):
        rtc(13,value);read(181,dict(kind='rtc-mode',value=value))
    mode(0);rtc(14,0)
    for port in range(252,256):
        code.extend((6,0,0x78,0xd3,port,0xdb,port,0xd3,47,0x10,0xf7))
        for value in (0,*range(255,0,-1)):
            cases.append(dict(kind='mapper',port=port,value=value))
    for bank in range(4):
        mode(bank)
        for reg in range(13):
            for value in range(16):
                prepare(bank,reg,value)
                output(181,value);read(181,dict(kind='rtc-mask',bank=bank,reg=reg,value=value,legal_clock_value=legal(bank,reg,value)))
    mode(2)
    for reg in (14,15):
        for value in (0,1,2,4,8,15,255):
            rtc(reg,value);read(181,dict(kind='rtc-write-only',reg=reg,value=value))
        if reg==14:rtc(14,0)
    for high in range(16):
        rtc(high*16,high);read(181,dict(kind='rtc-select-alias',select=high*16,value=high))
    read(180,dict(kind='rtc-address-read'))
    # Write the upper bus nibble too, not just nibble-sized values.
    for bank in range(4):
        mode(bank)
        for reg in range(13):
            for value in (240,255):
                prepare(bank,reg,value)
                output(181,value);read(181,dict(kind='rtc-mask-upper',bank=bank,reg=reg,value=value,legal_clock_value=legal(bank,reg,value)))
    # RESET bit 0 clears alarm data, not 12/24/leap settings or either RAM block.
    mode(1)
    for reg in range(2,9):rtc(reg,1)
    rtc(10,1);rtc(11,3)
    for bank,value in ((2,5),(3,10)):
        mode(bank)
        for reg in range(13):rtc(reg,value)
    mode(2);rtc(15,1)
    for bank in (1,2,3):
        mode(bank)
        for reg in range(13):
            select(reg);read(181,dict(kind='rtc-alarm-reset',bank=bank,reg=reg))
    output(45,165);code.append(0x76)
    rom=b'AB\x10\x40'+bytes(12)+code
    # C-BIOS only promises the initial cartridge page here; stay below 8000h.
    assert len(rom)<16384,len(rom)
    (out/'probe.rom').write_bytes(rom+bytes(32768-len(rom)))
    (out/'cases.json').write_text(json.dumps(cases,indent=2)+'\n')
    forth=f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX
1 MACHINE ! LOAD-CBIOS 0 MAPPER ! S" {root}/probe.rom" LOAD-CART MSX-RESET
CREATE R19-RESULT 4096 ALLOT VARIABLE R19-COUNT VARIABLE R19-DONE
: R19-OUTPUT {{ value port -- }} value port PORT-WRITE
 port 255 AND CASE
 47 OF value R19-RESULT R19-COUNT @ + C! 1 R19-COUNT +! ENDOF
 45 OF value 165 = R19-DONE ! ENDOF ENDCASE ;
' R19-OUTPUT PORT-OUT-XT !
: R19-RUN 1200 0 DO RUN-FRAME R19-DONE @ IF LEAVE THEN LOOP
 R19-DONE @ 0= IF -1 THROW THEN ; R19-RUN
S" {root}/native.bin" W/O BIN CREATE-FILE THROW >R
R19-RESULT R19-COUNT @ R@ WRITE-FILE THROW R> CLOSE-FILE THROW
." Cases: " R19-COUNT @ . CR .S BYE
'''
    (out/'sigma.fs').write_text(forth,encoding='utf-8')
    tcl='''set renderer none
set throttle off
set mute on
set save_settings_on_exit off
set save_setup_at_exit_depth none
set r19_data ""
proc r19_byte {} {append ::r19_data [binary format c $::wp_last_value]}
proc r19_done {} {
 set f [open {ROOT/reference.bin} wb];fconfigure $f -translation binary
 puts -nonewline $f $::r19_data;close $f
 set f [open {ROOT/complete.txt} w];puts $f $::wp_last_value;close $f;exit
}
debug watchpoint create -type write_io -address 47 -command r19_byte
debug watchpoint create -type write_io -address 45 -command r19_done
after time 30 {exit}
set power on
'''.replace('ROOT',root)
    (out/'reference.tcl').write_text(tcl,encoding='utf-8')


def compare(out):
    table=json.loads((out/'cases.json').read_text());a=(out/'native.bin').read_bytes();b=(out/'reference.bin').read_bytes()
    assert len(a)==len(b)==len(table),(len(a),len(b),len(table))
    result=[dict(id=i,case=c,native=a[i],reference=b[i],equal=a[i]==b[i]) for i,c in enumerate(table)]
    (out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n')
    different=[c for c in result if not c['equal']]
    print('Peripheral cases:',len(result),'different:',len(different));print(json.dumps(different[:20],indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--compare',action='store_true');a=p.parse_args()
    (compare if a.compare else generate)(a.output)

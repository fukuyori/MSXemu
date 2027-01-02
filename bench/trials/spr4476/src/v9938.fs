\ V9938 (MSX2) and V9958 (MSX2+) VDP, MIT copyright 2026 fukuyori.
\ Register, status, palette and table layouts follow the V9938 Technical Data Book
\ (Grauw edition) and the Grauw VDP tutorial; see docs/PLAN.md for references.
\ Each scanline is drawn whole at its end, so register writes take effect per line.
\ Display: TEXT1-2, GRAPHIC1-7, MULTICOLOR, sprite modes 1 and 2. All twelve V9938 commands.
\ Mode, sprite and colour details were checked against the Yamaha/ASCII V9938 MSX-VIDEO
\ Technical Data Book (1985); items it does not state are listed as A-numbers in docs/PLAN.md.
VARIABLE V2-ADDR VARIABLE V2-FH VARIABLE V2-PALFIRST VARIABLE V2-PALLATCH VARIABLE V2-S7
\ VDRAW bit 4 temporarily preserves the two old first-byte latches on restore.
\ Retire the bridge only after both pending writes have completed or cancelled.
: V2-LEGACY-LATCH? ( -- flag ) VDRAW @ 16 AND 0<> ;
: V2-LATCH-FINISH ( -- )
 V2-LEGACY-LATCH? VLATCH @ V2-PALLATCH @ OR 0= AND IF
  VDRAW @ 16 INVERT AND VDRAW !
 THEN ;
VARIABLE CMD VARIABLE CMD-END VARIABLE CMD-TR
VARIABLE CMD-X VARIABLE CMD-Y VARIABLE CMD-LEFT VARIABLE CMD-ROWS VARIABLE CMD-NXB
VARIABLE V2-BD VARIABLE V2-BX
\ TEXT2 blink phase, the frame's GRAPHIC7 flag and the latched sprite collision point.
VARIABLE BLINK-ON VARIABLE BLINK-COUNT VARIABLE SHOW-G7 VARIABLE S2-X VARIABLE S2-Y VARIABLE S2-HIT
CREATE PALREG 32 ALLOT
\ Host RGB for GFX-INDEXED: entries 0..15 follow the palette registers.
CREATE V2-RGB 256 CELLS ALLOT V2-RGB 256 CELLS ERASE
\ Reset palette as G<<8 | R<<4 | B (Grauw VDP tutorial's default palette).
CREATE PAL-DEFAULT
 $000 , $000 , $611 , $733 , $117 , $327 , $151 , $627 ,
 $171 , $373 , $661 , $664 , $411 , $265 , $555 , $777 ,
: LEVEL ( 0..7 -- 0..255 ) 255 * 7 / ;
: PAL-LEVEL ( 0..7 -- 0..255 )
 MACHINE @ 2 = IF DUP 2 LSHIFT SWAP 1 RSHIFT OR 255 * 31 / ELSE LEVEL THEN ;

CREATE RC-TAGS 212 CELLS ALLOT
CREATE RC-PIX 108544 ALLOT
CREATE RC-OUT 434176 ALLOT
VARIABLE RC-GEN VARIABLE RC-ROWS VARIABLE RC-HITS VARIABLE RC-SKIP
\ Games may change display registers in every frame. Drop the stored rows, but
\ keep the sampling counters and pause, or conversion would never be paused.
: RC-FLUSH ( -- ) RC-TAGS 212 CELLS ERASE 1 RC-GEN ! ;
: RC-CLEAR ( -- ) RC-FLUSH 0 RC-ROWS ! 0 RC-HITS ! 0 RC-SKIP ! ;
RC-CLEAR
: RC-ADVANCE ( -- )
 RC-GEN @ 2147483647 = IF RC-CLEAR ELSE 1 RC-GEN +! THEN ;
: PAL-RGB! { i | b1 b2 -- }
 PALREG i 2* + C@ TO b1 PALREG i 2* + 1+ C@ TO b2
 b1 4 RSHIFT 7 AND PAL-LEVEL 16 LSHIFT b2 7 AND PAL-LEVEL 8 LSHIFT OR b1 7 AND PAL-LEVEL OR
 V2-RGB i CELLS + 2DUP @ <> IF RC-ADVANCE THEN ! ;
: PAL-RESET ( -- )
 16 0 DO PAL-DEFAULT I CELLS + @ { w -- }
  w 4 RSHIFT 7 AND 4 LSHIFT w 7 AND OR PALREG I 2* + C!
  w 8 RSHIFT 7 AND PALREG I 2* + 1+ C! I PAL-RGB! LOOP ;
: PAL-ALL ( -- ) RC-CLEAR 16 0 DO I PAL-RGB! LOOP ;
\ GRAPHIC7 bytes are GGGRRRBB. Two blue bits map to levels 0, 2, 4, 7 (Grauw VDP guide;
\ the data book gives only the bit layout).
CREATE G7-RGB 256 CELLS ALLOT CREATE B2LEVEL 0 C, 2 C, 4 C, 7 C,
: G7-RGB-INIT ( -- )
 256 0 DO I 2 RSHIFT 7 AND LEVEL 16 LSHIFT I 5 RSHIFT LEVEL 8 LSHIFT OR
  B2LEVEL I 3 AND + C@ LEVEL OR G7-RGB I CELLS + ! LOOP ;
G7-RGB-INIT
\ Fixed GRAPHIC7 sprite colours (data book, Setting the Sprite Colors) as GRAPHIC7 bytes.
CREATE G7-SPR 0 C, 1 C, 12 C, 13 C, 96 C, 97 C, 108 C, 109 C,
 157 C, 3 C, 28 C, 31 C, 224 C, 227 C, 252 C, 255 C,
\ Mode number M5 M4 M3 M2 M1: G1 0, T1 1, MC 2, G2 4, G3 8, T2 9, G4 12, G5 16, G6 20, G7 28.
: V2-MODE ( -- mode ) 1 VR@ 4 RSHIFT 1 AND 1 VR@ 2 RSHIFT 2 AND OR 0 VR@ 1 LSHIFT 28 AND OR ;
\ VRAM is always the selected mode's linear logical view, including snapshots.
\ Reorder once when entering/leaving G6/G7, which alternate the two 64 KiB banks.
\ Four bytes from each bank become one 64-bit cell; no DRAM bus timing is added.
CREATE V2-VRAM-WORK 131072 ALLOT
: V2-INTERLEAVED? ( -- flag ) V2-MODE DUP 20 = SWAP 28 = OR ;
: V2-SPREAD32 ( u32 -- u64 )
 DUP 16 LSHIFT OR $0000FFFF0000FFFF AND
 DUP 8 LSHIFT OR $00FF00FF00FF00FF AND ;
: V2-COMPACT32 ( u64 -- u32 )
 $00FF00FF00FF00FF AND DUP 8 RSHIFT OR $0000FFFF0000FFFF AND
 DUP 16 RSHIFT OR $FFFFFFFF AND ;
: V2-VRAM-VIEW { interleaved -- }
 interleaved IF
  16384 0 DO
   VRAM I 4 * + L@ V2-SPREAD32
   VRAM 65536 + I 4 * + L@ V2-SPREAD32 8 LSHIFT OR
   V2-VRAM-WORK I 8 * + !
  LOOP
 ELSE
  16384 0 DO
   VRAM I 8 * + @ DUP V2-COMPACT32 V2-VRAM-WORK I 4 * + L!
   8 RSHIFT V2-COMPACT32 V2-VRAM-WORK 65536 + I 4 * + L!
  LOOP
 THEN V2-VRAM-WORK VRAM 131072 MOVE ;
: ACTIVE-LINES ( -- n ) MACHINE @ IF 9 VR@ 128 AND IF 212 EXIT THEN THEN 192 ;
\ Physical frame origin precedes active line 0 by 42/32 NTSC, 69/59 PAL
\ lines (R#18=0). Keep the existing active-line origin, including the hybrid
\ interval when *NT or LN changes at the next physical frame boundary.
: V2-NOMINAL ( -- lines ) V2-PAL @ IF 313 ELSE 262 THEN ;
: V2-TOP-LINES ( -- lines ) V2-PAL @ IF 69 ELSE 42 THEN 9 VR@ 128 AND IF 10 - THEN ;
: V2-Y ( line -- y ) V2-NOMINAL V2-TOTAL @ - + ;
: V2-TIMING-RESET ( -- )
 0 V2-PAL ! V2-TOP-LINES V2-TOP ! 262 V2-TOTAL ! 0 V2-EPOCH ! ;
\ FH: published Grauw timing discussion (MRC node 65656), plus R13 probes.
\ Rounded up to CPU T states: graphics 1282/6, text 1254/6; pulse ends at 202/6.
: V2-FH-RISE ( -- ticks ) V2-MODE DUP 1 = SWAP 9 = OR IF 209 ELSE 214 THEN ;
\ Default R#18=0. These vertical limits were checked against
\ openMSX with CPU reads (R13); they have not been measured on a physical chip.
: V2-FH-LINES ( -- n ) V2-PAL @ IF 256 ELSE 9 VR@ 128 AND IF 245 ELSE 235 THEN THEN ;
: V2-FH-MATCH? ( line -- flag )
 V2-Y DUP 0 V2-FH-LINES WITHIN IF 23 VR@ + 255 AND 19 VR@ = ELSE DROP FALSE THEN ;
\ VDRAW is the pixel cursor only on MSX1. MSX2 uses its existing snapshot cell:
\ bit 2 = FH model, bit 1 = raw pulse, bit 0 = this line's edge processed.
\ bit 3 = shared latch and RGB history; bit 4 = temporary legacy latch bridge.
: V2-FH-RESTORE { | pos flags -- }
 VDRAW @ 4 AND IF EXIT THEN
 CYCLES @ VSTART @ - TO pos 4 TO flags
 pos V2-FH-RISE >= IF 1 flags OR TO flags
  VLINE @ V2-FH-MATCH? IF 2 flags OR TO flags THEN
 ELSE pos 34 < IF VLINE @ 1- V2-FH-MATCH? IF 2 flags OR TO flags THEN THEN THEN
 flags VDRAW ! 0 VR@ 16 AND 0= IF 0 V2-FH ! THEN ;
: V2-IRQ { | line edge -- }
 VSTATUS @ 128 AND 0<> 1 VR@ 32 AND 0<> AND V2-FH @ 0<> 0 VR@ 16 AND 0<> AND OR
 IF CYCLES @ NEVER INT-SET EXIT THEN
 \ Schedule the CPU boundary even when no port I/O occurs at the right border.
 0 VR@ 16 AND IF
  19 VR@ 23 VR@ - 255 AND TO line
  line V2-FH-LINES < IF
   line V2-TOTAL @ V2-NOMINAL - + TO line
   VSTART @ VLINE @ LINE-TICKS * - line LINE-TICKS * + V2-FH-RISE + TO edge
   edge CYCLES @ <= line VLINE @ = VDRAW @ 1 AND 0<> AND OR
   IF V2-EPOCH @ FRAME-LINES LINE-TICKS * +
    19 VR@ 23 VR@ - 255 AND LINE-TICKS * + V2-FH-RISE + TO edge THEN
   edge NEVER INT-SET EXIT
  THEN
 THEN NEVER NEVER INT-SET ;
: V2-TIMING-LATCH ( -- )
 V2-TOTAL @ V2-TOP @ -
 9 VR@ 2 AND 0<> 1 AND V2-PAL !
 V2-TOP-LINES DUP V2-TOP ! + V2-TOTAL ! V2-IRQ ;
: V2-FH-STEP { pos -- }
 VDRAW @ 1 AND IF EXIT THEN
 pos 34 >= IF VDRAW @ 2 INVERT AND VDRAW ! THEN
 pos V2-FH-RISE >= IF
  VDRAW @ 1 OR VDRAW !
  VLINE @ V2-FH-MATCH? IF
   VDRAW @ 2 OR VDRAW !
   0 VR@ 16 AND IF 1 V2-FH ! V2-IRQ THEN
  THEN
 THEN ;
\ The address counter carries into R#14 except in TEXT1, GRAPHIC1, GRAPHIC2 and MULTICOLOR.
: V2-INC ( -- )
 V2-ADDR @ V2-MODE DUP 3 < SWAP 4 = OR IF
  DUP 1+ 16383 AND SWAP 114688 AND OR
 ELSE 1+ 131071 AND DUP 14 RSHIFT 14 VREG + C! THEN V2-ADDR ! ;
: V2-DATA@ ( -- byte )
 0 VLATCH ! VBUFFER @ V2-ADDR @ VRAM + C@ VBUFFER ! V2-INC V2-LATCH-FINISH ;
: V2-DATA! ( byte -- ) 0 VLATCH ! V2-ADDR @ VRAM + C! V2-INC V2-LATCH-FINISH ;
\ ---- Commands ----
\ V9958 R#25 CMD makes non-bitmap command coordinates identical to GRAPHIC7.
: CMD-MODE ( -- mode )
 V2-MODE DUP 12 = OVER 16 = OR OVER 20 = OR OVER 28 = OR IF EXIT THEN
 MACHINE @ 2 = 25 VR@ 64 AND 0<> AND IF DROP 28 THEN ;
: DOTS/BYTE ( -- n ) CMD-MODE CASE 12 OF 2 ENDOF 16 OF 4 ENDOF 20 OF 2 ENDOF 28 OF 1 ENDOF 0 SWAP ENDCASE ;
: LINE-BYTES ( -- n ) CMD-MODE 20 < IF 128 ELSE 256 THEN ;
: SCREEN-W ( -- dots ) CMD-MODE DUP 16 = SWAP 20 = OR IF 512 ELSE 256 THEN ;
: BADDR ( x y -- address ) 1023 AND LINE-BYTES * SWAP SCREEN-W 1- AND DOTS/BYTE / + 131071 AND ;
: R16@ ( reg -- n ) DUP VR@ SWAP 1+ VR@ 8 LSHIFT OR ;
: R16! { n reg -- } n 255 AND VREG reg + C! n 8 RSHIFT VREG reg 1+ + C! ;
: XSTEP ( -- n ) 45 VR@ 4 AND IF -1 ELSE 1 THEN ;
: DIX ( -- step ) 45 VR@ 4 AND IF DOTS/BYTE NEGATE ELSE DOTS/BYTE THEN ;
: DIY ( -- step ) 45 VR@ 8 AND IF -1 ELSE 1 THEN ;
\ Bytes per row, clipped at the screen edge in the X direction (DIX).
: ROW-BYTES { x n -- bytes }
 x 0 SCREEN-W WITHIN 0= IF 1 n MIN EXIT THEN
 45 VR@ 4 AND IF x DOTS/BYTE / 1+ ELSE SCREEN-W DOTS/BYTE / x DOTS/BYTE / - THEN n MIN ;
: NX-DOTS ( -- n ) 40 R16@ 511 AND ?DUP 0= IF 512 THEN ;
: NX-BYTES ( -- n ) 40 R16@ 511 AND DOTS/BYTE / ?DUP 0= IF 512 DOTS/BYTE / THEN ;
: NY-ROWS ( -- n ) 42 R16@ 1023 AND ?DUP 0= IF 1024 THEN ;
\ Upward commands end after row zero; downward addresses wrap but counters carry.
: ROWS-UNTIL { y rows -- n } 45 VR@ 8 AND IF y 1+ rows MIN ELSE rows THEN ;
\ Completion clears only the command nibble. LMCM can leave its final dot ready (TR=1).
: CMD-DONE ( -- ) 0 CMD ! 46 VR@ 15 AND VREG 46 + C! ;
: CMD-STOP ( -- ) CMD-DONE 0 CMD-TR ! ;
: CMD-UPDATE ( -- ) CMD @ IF CMD-END @ CYCLES @ <= IF CMD-STOP THEN THEN ;
\ Result registers follow the data book's table on printed page 85. As with VRAM,
\ non-CPU command results are computed at start; CE remains busy for the estimate.
: RECT-END { rows source dest -- }
 source IF 34 R16@ rows DIY * + 34 R16! THEN
 dest IF 38 R16@ rows DIY * + 38 R16! THEN
 NY-ROWS rows - 42 R16! ;
\ Command duration estimate (decision D8): CPU clocks per byte plus per row; not measured.
: CMD-BUSY ( bytes rows per-byte -- ) ROT * SWAP 32 * + CYCLES @ + CMD-END ! ;
: HMMV ( -- ) { | dx dy n rows -- }
 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 dx NX-BYTES ROW-BYTES TO n dy NY-ROWS ROWS-UNTIL TO rows
 rows 0 ?DO n 0 ?DO 44 VR@ dx DIX I * + dy BADDR VRAM + C! LOOP dy DIY + 1023 AND TO dy LOOP
 12 CMD ! n rows * rows 8 CMD-BUSY rows FALSE TRUE RECT-END ;
: HMMM ( -- ) { | sx sy dx dy n rows -- }
 32 R16@ 511 AND TO sx 34 R16@ 1023 AND TO sy 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 sx NX-BYTES ROW-BYTES dx SWAP ROW-BYTES TO n sy NY-ROWS ROWS-UNTIL dy SWAP ROWS-UNTIL TO rows
 rows 0 ?DO
  n 0 ?DO sx DIX I * + sy BADDR VRAM + C@ dx DIX I * + dy BADDR VRAM + C! LOOP
  sy DIY + 1023 AND TO sy dy DIY + 1023 AND TO dy
 LOOP 13 CMD ! n rows * rows 16 CMD-BUSY rows TRUE TRUE RECT-END ;
: YMMM ( -- ) { | sy dx dy n rows -- }
 34 R16@ 1023 AND TO sy 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 dx 1024 ROW-BYTES TO n sy NY-ROWS ROWS-UNTIL dy SWAP ROWS-UNTIL TO rows
 rows 0 ?DO
  n 0 ?DO dx DIX I * + sy BADDR VRAM + C@ dx DIX I * + dy BADDR VRAM + C! LOOP
  sy DIY + 1023 AND TO sy dy DIY + 1023 AND TO dy
 LOOP 14 CMD ! n rows * rows 16 CMD-BUSY rows TRUE TRUE RECT-END ;
\ Logical operations work on one packed dot, preserving the other dots in its byte.
: DOT-MASK ( -- n ) CMD-MODE CASE 16 OF 3 ENDOF 28 OF 255 ENDOF 15 SWAP ENDCASE ;
: DOT-SHIFT ( x -- n ) DOTS/BYTE MOD DOTS/BYTE 1- SWAP - 8 DOTS/BYTE / * ;
: DOT@ { x y -- color } x y BADDR VRAM + C@ x DOT-SHIFT RSHIFT DOT-MASK AND ;
: LOGIC { src dst | op -- color }
 src DOT-MASK AND TO src 46 VR@ 15 AND TO op
 op 8 AND src 0= AND IF dst EXIT THEN
 op 7 AND CASE
  0 OF src ENDOF 1 OF src dst AND ENDOF 2 OF src dst OR ENDOF
  3 OF src dst XOR ENDOF 4 OF src INVERT ENDOF dst SWAP
 ENDCASE DOT-MASK AND ;
: DOT! { color x y | address shift mask -- }
 x y BADDR VRAM + TO address x DOT-SHIFT TO shift DOT-MASK shift LSHIFT TO mask
 color x y DOT@ LOGIC shift LSHIFT address C@ mask INVERT AND OR address C! ;
: ROW-DOTS { x n -- dots }
 x 0 SCREEN-W WITHIN 0= IF 1 n MIN EXIT THEN
 45 VR@ 4 AND IF x 1+ ELSE SCREEN-W x - THEN n MIN ;
: LMMV ( -- ) { | dx dy n rows -- }
 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 dx NX-DOTS ROW-DOTS TO n dy NY-ROWS ROWS-UNTIL TO rows
 rows 0 ?DO n 0 ?DO 44 VR@ dx XSTEP I * + dy DOT! LOOP dy DIY + 1023 AND TO dy LOOP
 8 CMD ! n rows * rows 16 CMD-BUSY rows FALSE TRUE RECT-END ;
: LMMM ( -- ) { | sx sy dx dy n rows -- }
 32 R16@ 511 AND TO sx 34 R16@ 1023 AND TO sy
 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 sx NX-DOTS ROW-DOTS dx SWAP ROW-DOTS TO n sy NY-ROWS ROWS-UNTIL dy SWAP ROWS-UNTIL TO rows
 rows 0 ?DO
  n 0 ?DO sx XSTEP I * + sy DOT@ dx XSTEP I * + dy DOT! LOOP
  sy DIY + 1023 AND TO sy dy DIY + 1023 AND TO dy
 LOOP 9 CMD ! n rows * rows 24 CMD-BUSY rows TRUE TRUE RECT-END ;
\ CPU transfers retain their row position, width and remaining rows in snapshot fields.
: STREAM-ADVANCE ( -- )
 CMD-X @ CMD @ 15 = IF DIX ELSE XSTEP THEN + CMD-X ! -1 CMD-LEFT +!
 CMD-LEFT @ 0> IF EXIT THEN
 -1 CMD-ROWS +! CMD-ROWS @ 42 R16!
 \ Retain the full result coordinate in SY/DY; CMD-Y is the wrapped VRAM row.
 CMD @ 10 = IF 34 ELSE 38 THEN { reg -- }
 reg R16@ DIY + 65535 AND DUP reg R16! DUP 1023 AND CMD-Y !
 65535 = DIY 0< AND IF CMD-DONE EXIT THEN
 CMD-ROWS @ 0> IF
  CMD @ 10 = IF 32 ELSE 36 THEN R16@ 511 AND CMD-X ! CMD-NXB @ CMD-LEFT !
 ELSE CMD-DONE THEN ;
: STREAM-PUT { color -- }
 CMD @ 15 = IF color CMD-X @ CMD-Y @ BADDR VRAM + C!
 ELSE color CMD-X @ CMD-Y @ DOT! THEN
 STREAM-ADVANCE ;
: LMCM-NEXT ( -- )
 CMD-X @ CMD-Y @ DOT@ DUP V2-S7 ! VREG 44 + C!
 STREAM-ADVANCE 1 CMD-TR ! ;
: COLOR@ ( -- color )
 44 VR@ 0 CMD-TR ! CMD @ 10 = IF LMCM-NEXT THEN ;
: STREAM-START ( -- )
 CMD @ 10 = IF 32 ELSE 36 THEN DUP R16@ 511 AND CMD-X ! 2 + R16@ 1023 AND CMD-Y !
 CMD-X @ CMD @ 15 = IF NX-BYTES ROW-BYTES ELSE NX-DOTS ROW-DOTS THEN
 DUP CMD-NXB ! CMD-LEFT ! NY-ROWS CMD-ROWS !
 CMD-NXB @ 0= IF CMD-STOP EXIT THEN
 NEVER CMD-END ! 1 CMD-TR ! CMD @ 10 = IF LMCM-NEXT ELSE 44 VR@ STREAM-PUT THEN ;
: POINT-CMD ( -- )
 32 R16@ 511 AND 34 R16@ 1023 AND DOT@ DUP V2-S7 ! VREG 44 + C!
 1 1 16 CMD-BUSY ;
: PSET-CMD ( -- )
 44 VR@ 36 R16@ 511 AND 38 R16@ 1023 AND DOT! 1 1 16 CMD-BUSY ;
\ The English data book reverses EQ. The MSX2 Technical Handbook and MSX Wiki
\ specify EQ=0 for equality, EQ=1 for inequality; use that interpretation.
: SRCH-CMD ( -- ) { | x y count found -- }
 0 V2-BD ! 32 R16@ 511 AND TO x 34 R16@ 1023 AND TO y
 BEGIN
  1 +TO count x y DOT@ 44 VR@ DOT-MASK AND =
  45 VR@ 2 AND 0= = TO found
  found IF 1 V2-BD ! ELSE x XSTEP + TO x THEN
  found x SCREEN-W AND OR
 UNTIL
 x 511 AND V2-BX ! count 1 16 CMD-BUSY ;
\ CPU probes: nearest lattice point, exact half-way ties toward the minor step.
: LINE-CMD ( -- ) { | x y major minor error n vertical -- }
 36 R16@ 511 AND TO x 38 R16@ 1023 AND TO y
 40 R16@ 1023 AND TO major 42 R16@ 511 AND TO minor
 major 1- 2/ TO error 45 VR@ 1 AND TO vertical
 major 1+ 0 DO
  44 VR@ x y DOT! 1 +TO n
  vertical IF y DIY + TO y y 0< IF LEAVE THEN
  ELSE x XSTEP + TO x x SCREEN-W AND IF LEAVE THEN THEN
  I major < IF
   error minor - TO error error 0< IF
    error major + TO error
    vertical IF x XSTEP + TO x ELSE y DIY + TO y THEN
   THEN
  THEN
  x SCREEN-W AND y 0< OR IF LEAVE THEN
 LOOP y 38 R16! n 1 24 CMD-BUSY ;
: CMD-START ( -- )
 46 VR@ 4 RSHIFT DUP 0= IF DROP CMD-DONE EXIT THEN
 0 CMD-TR ! DUP CMD !
 DOTS/BYTE 0= IF DROP CMD-STOP EXIT THEN
 CASE
  4 OF POINT-CMD ENDOF 5 OF PSET-CMD ENDOF 6 OF SRCH-CMD ENDOF 7 OF LINE-CMD ENDOF
  8 OF LMMV ENDOF 9 OF LMMM ENDOF 10 OF STREAM-START ENDOF 11 OF STREAM-START ENDOF
  12 OF HMMV ENDOF 13 OF HMMM ENDOF 14 OF YMMM ENDOF 15 OF STREAM-START ENDOF
  CMD-STOP
 ENDCASE ;
\ ---- Registers and ports ----
\ R#25 WTE is retained, but the standard MSX2+ profile has no VDP-to-CPU WAIT
\ connection (MSX-Datapack 8.2.2); it adds no CPU wait states.
: V2-REG! { value reg | old-view -- }
 CMD-UPDATE reg 47 >= IF EXIT THEN
 reg 2 < IF V2-INTERLEAVED? TO old-view THEN
 reg 2 < reg 9 = OR reg 25 = OR IF
  value reg VR@ <> IF RC-FLUSH THEN
 THEN
 value reg VREG + C!
 reg 2 < IF V2-INTERLEAVED? DUP old-view XOR IF V2-VRAM-VIEW ELSE DROP THEN THEN
 V2-LEGACY-LATCH? 0= IF value VFIRST ! THEN
 reg CASE
  0 OF value 16 AND 0= IF 0 V2-FH ! THEN ENDOF
  13 OF VDRAW @ 32 OR VDRAW ! 0 BLINK-COUNT ! value 240 AND 0<> 1 AND BLINK-ON ! ENDOF
  14 OF V2-ADDR @ 16383 AND value 7 AND 14 LSHIFT OR V2-ADDR ! ENDOF
  16 OF V2-LEGACY-LATCH? IF 0 V2-PALLATCH ! THEN ENDOF
  44 OF CMD @ DUP 15 = SWAP 11 = OR IF value STREAM-PUT THEN ENDOF
  46 OF CMD-START ENDOF
 ENDCASE V2-LATCH-FINISH V2-IRQ ;
: V2-CONTROL! { value -- }
 VLATCH @ 0= IF value VFIRST ! 1 VLATCH ! EXIT THEN
 0 VLATCH ! value 128 AND IF VFIRST @ value 63 AND V2-REG! EXIT THEN
 value 63 AND 8 LSHIFT VFIRST @ OR 14 VR@ 7 AND 14 LSHIFT OR V2-ADDR !
 value 64 AND 0= IF V2-ADDR @ VRAM + C@ VBUFFER ! V2-INC THEN V2-LATCH-FINISH ;
: V2-PALETTE! { value | i -- }
 V2-PALLATCH @ 0= IF value V2-PALFIRST !
  V2-LEGACY-LATCH? 0= IF value VFIRST ! THEN 1 V2-PALLATCH ! EXIT THEN
 0 V2-PALLATCH ! 16 VR@ 15 AND TO i
 V2-LEGACY-LATCH? IF V2-PALFIRST @ ELSE VFIRST @ THEN
 PALREG i 2* + C! value PALREG i 2* + 1+ C! i PAL-RGB!
 i 1+ 15 AND 16 VREG + C! V2-LATCH-FINISH ;
: V2-INDIRECT! { value | r -- }
 17 VR@ 63 AND TO r r 17 <> IF value r V2-REG! THEN
 17 VR@ 128 AND 0= IF 17 VR@ 1+ 63 AND 17 VREG + C! THEN ;
\ R14 CPU-read probes, R#18=0: HR/VR transitions rounded to CPU T states.
\ The status window includes border timing and is not the renderer's dot range.
: V2-HR? ( -- flag )
 CYCLES @ VSTART @ - V2-MODE DUP 1 = SWAP 9 = OR
 IF 49 209 ELSE 38 214 THEN WITHIN 0= ;
: V2-VR? ( -- flag )
 VLINE @ FRAME-LINES 1- = IF CYCLES @ VSTART @ - 34 < EXIT THEN
 VLINE @ ACTIVE-LINES < IF FALSE EXIT THEN
 VLINE @ ACTIVE-LINES = IF CYCLES @ VSTART @ - 34 >= EXIT THEN TRUE ;
: V2-EO ( -- bits )
 VFRAMES @ VLINE @ V2-TOTAL @ V2-TOP @ - >= 1 AND + 1 AND 1 LSHIFT ;
: V2-STATUS@ ( -- byte )
 0 VLATCH ! V2-LATCH-FINISH CMD-UPDATE
 15 VR@ 15 AND CASE
  0 OF VSTATUS @ V2-MODE 8 >= IF DUP 31 AND ELSE 31 THEN VSTATUS ! V2-IRQ ENDOF
  1 OF 0 VR@ 16 AND IF V2-FH @ 0<> 1 AND 0 V2-FH ! V2-IRQ
   ELSE VDRAW @ 2 AND 0<> 1 AND THEN MACHINE @ 2 = IF 4 OR THEN ENDOF
  2 OF CMD-TR @ IF 128 ELSE 0 THEN V2-EO OR V2-VR? IF 64 OR THEN
   V2-HR? IF 32 OR THEN V2-BD @ IF 16 OR THEN 12 OR CMD @ 0<> 1 AND OR ENDOF
  3 OF S2-X @ 255 AND ENDOF 4 OF S2-X @ 8 RSHIFT 1 AND 254 OR ENDOF
  5 OF S2-Y @ 255 AND 0 S2-X ! 0 S2-Y ! 0 S2-HIT ! ENDOF 6 OF S2-Y @ 8 RSHIFT 3 AND 252 OR ENDOF
  7 OF COLOR@ ENDOF 8 OF V2-BX @ 255 AND ENDOF 9 OF V2-BX @ 8 RSHIFT 1 AND 254 OR ENDOF
  0 SWAP
 ENDCASE ;
\ ---- Rendering ----
CREATE MASKD 16 CELLS ALLOT
: MASKD-INIT ( -- )
 16 0 DO 0 4 0 DO J 8 I RSHIFT AND IF $FFFF I 16 * LSHIFT OR THEN LOOP MASKD I CELLS + ! LOOP ;
MASKD-INIT
VARIABLE B-BACK VARIABLE B-TP CREATE G4T 256 CELLS ALLOT VARIABLE G4T-KEY -1 G4T-KEY !
: OPQ2 ( color -- color ) DUP 0= B-TP @ 0= AND IF DROP B-BACK @ THEN ;
\ G4T: one byte to four doubled GRAPHIC4 dots. G6T: one byte to two GRAPHIC6 dots.
CREATE G6T 256 CELLS ALLOT
: G4T-BUILD ( -- )
 B-BACK @ B-TP @ IF 16 OR THEN DUP G4T-KEY @ = IF DROP EXIT THEN G4T-KEY !
 256 0 DO I 4 RSHIFT OPQ2 $0101 * I 15 AND OPQ2 $0101 * 16 LSHIFT OR G4T I CELLS + !
  I 4 RSHIFT OPQ2 I 15 AND OPQ2 8 LSHIFT OR G6T I CELLS + ! LOOP ;
\ GRAPHIC5: four 2-bit dots per byte; colour 0 shows the even (R#7 bits 3-2) or odd
\ (bits 1-0) backdrop for its dot position (hardware tiling).
CREATE G5T 256 CELLS ALLOT VARIABLE G5T-KEY -1 G5T-KEY !
: G5-BACK ( odd -- color ) IF 7 VR@ 3 AND ELSE 7 VR@ 2 RSHIFT 3 AND THEN ;
: OPQ5 ( color odd -- color ) OVER 0= B-TP @ 0= AND IF NIP G5-BACK ELSE DROP THEN ;
: G5T-BUILD ( -- )
 7 VR@ 15 AND B-TP @ IF 16 OR THEN DUP G5T-KEY @ = IF DROP EXIT THEN G5T-KEY !
 256 0 DO 0 4 0 DO J 6 I 2* - RSHIFT 3 AND I 1 AND OPQ5 I 8 * LSHIFT OR LOOP G5T I CELLS + ! LOOP ;
\ GRAPHIC7: every byte is an opaque colour, including black 0 (R17 TP/R#7 probe).
CREATE G7T 256 CELLS ALLOT VARIABLE G7T-KEY -1 G7T-KEY !
: G7T-BUILD ( -- )
 G7T-KEY @ 0= IF EXIT THEN 0 G7T-KEY !
 256 0 DO I $0101 * G7T I CELLS + ! LOOP ;
: V2-OFFSET ( -- rows ) 9 VR@ 128 AND IF 0 ELSE 10 THEN ;
: FILL-CELL ( row x -- ) SWAP 64 0 DO 2DUP I CELLS + ! LOOP 2DROP ;
: FILL-ROW ( row color -- ) ONES * FILL-CELL ;
\ Backdrop as eight 512-wide dots: 8-bit in GRAPHIC7, even/odd tiled in GRAPHIC5.
: BACK-CELL ( -- x )
 V2-MODE CASE
  28 OF 7 VR@ ONES * ENDOF
  16 OF 7 VR@ 2 RSHIFT 3 AND 7 VR@ 3 AND 8 LSHIFT OR $0001000100010001 * ENDOF
  7 VR@ 15 AND ONES * SWAP
 ENDCASE ;
: CHAR-CELLS { vy row mode | name pat col pm ph cm ch cell offset bits pair fg bg -- }
 2 VR@ 127 AND 10 LSHIFT TO name
 4 VR@ 63 AND 11 LSHIFT TO pat 10 VR@ 7 AND 14 LSHIFT 3 VR@ 6 LSHIFT OR TO col
 4 VR@ 3 AND 11 LSHIFT 2047 OR TO pm 4 VR@ 60 AND 11 LSHIFT TO ph
 3 VR@ 127 AND 6 LSHIFT 63 OR TO cm 10 VR@ 7 AND 14 LSHIFT 3 VR@ 128 AND 6 LSHIFT OR TO ch
 32 0 DO
  name vy 3 RSHIFT 5 LSHIFT + I + 131071 AND VRAM + C@ TO cell
  mode 2 = IF
   240 TO bits pat cell 3 LSHIFT + vy 2 RSHIFT 7 AND + VRAM + C@ TO pair
  ELSE mode 0= IF
   pat cell 3 LSHIFT + vy 7 AND + VRAM + C@ TO bits col cell 3 RSHIFT + VRAM + C@ TO pair
  ELSE
   vy 6 RSHIFT 11 LSHIFT cell 3 LSHIFT + vy 7 AND + TO offset
   offset pm AND ph OR VRAM + C@ TO bits offset cm AND ch OR VRAM + C@ TO pair
  THEN THEN
  pair 4 RSHIFT OPQ2 TO fg pair 15 AND OPQ2 TO bg
  bg ONES * fg bg XOR ONES * MASKD bits 4 RSHIFT CELLS + @ AND XOR row I 16 * + !
  bg ONES * fg bg XOR ONES * MASKD bits 15 AND CELLS + @ AND XOR row I 16 * + 8 + !
 LOOP ;
: SPRITES1 { vy row -- }
 8 VR@ 2 AND IF EXIT THEN vy SPRITE-LINE
 32 0 DO SPR-OCCUPIED I 8 * + @ IF
  8 0 DO J 8 * I + { x -- } SPR-OCCUPIED x + C@ ?DUP IF
   2 = IF VSTATUS @ 32 OR VSTATUS ! THEN
   SPR-COLOR x + C@ $0101 * row x 2* + W!
  THEN LOOP
 THEN LOOP ;
: TEXT1-ROW { vy row | name pat fg bg bits -- }
 2 VR@ 127 AND 10 LSHIFT TO name 4 VR@ 63 AND 11 LSHIFT TO pat
 B-BACK @ TO bg 7 VR@ 4 RSHIFT OPQ2 TO fg
 row bg FILL-ROW
 40 0 DO
  name vy 3 RSHIFT 40 * + I + 131071 AND VRAM + C@ 3 LSHIFT pat + vy 7 AND + VRAM + C@ TO bits
  6 0 DO bits 128 I RSHIFT AND IF fg $0101 * row J 6 * I + 9 + 2* + W! THEN LOOP
 LOOP ;
: TEXT2-ROW { vy row | name pat col fg bg bfg bbg bits n f b -- }
 2 VR@ 124 AND 10 LSHIFT TO name 4 VR@ 63 AND 11 LSHIFT TO pat
 10 VR@ 7 AND 14 LSHIFT 3 VR@ 248 AND 6 LSHIFT OR TO col
 7 VR@ 4 RSHIFT OPQ2 TO fg B-BACK @ TO bg 12 VR@ 4 RSHIFT OPQ2 TO bfg 12 VR@ 15 AND OPQ2 TO bbg
 row bg FILL-ROW
 80 0 DO
  vy 3 RSHIFT 80 * I + TO n fg TO f bg TO b
  BLINK-ON @ IF col n 3 RSHIFT + 131071 AND VRAM + C@ 128 n 7 AND RSHIFT AND IF bfg TO f bbg TO b THEN THEN
  name n + 131071 AND VRAM + C@ 3 LSHIFT pat + vy 7 AND + 131071 AND VRAM + C@ TO bits
  6 0 DO bits 128 I RSHIFT AND IF f ELSE b THEN row J 6 * I + 18 + + C! LOOP
 LOOP ;
\ Blink period R#13 counts 10 frames per step (data book TEXT2 table). A zero on-time keeps
\ R#7 colours and a zero off-time keeps R#12 colours. R#13 writes restart on-time.
: BLINK-STEP ( -- )
 13 VR@ 240 AND 0= IF 0 BLINK-ON ! 0 BLINK-COUNT ! EXIT THEN
 13 VR@ 15 AND 0= IF 1 BLINK-ON ! 0 BLINK-COUNT ! EXIT THEN
 1 BLINK-COUNT +!
 BLINK-ON @ IF 13 VR@ 4 RSHIFT ELSE 13 VR@ 15 AND THEN 10 *
 BLINK-COUNT @ <= IF BLINK-ON @ 0= 1 AND BLINK-ON ! 0 BLINK-COUNT ! THEN ;
\ Alternate pages (data book, Special Functions 1): R#2 names the odd page; the even page is
\ shown in the R#13 on-time, or on even frames when R#9 EO is set (frame parity: A14).
: SHOW-EVEN? ( -- flag ) 9 VR@ 4 AND IF VFRAMES @ 1 AND 0= ELSE BLINK-ON @ 0<> THEN ;
: PAGE4 ( -- address ) 2 VR@ 5 RSHIFT 3 AND SHOW-EVEN? IF 2 AND THEN 15 LSHIFT ;
: PAGE6 ( -- address ) 2 VR@ 5 RSHIFT 1 AND SHOW-EVEN? IF DROP 0 THEN 16 LSHIFT ;
: G4-ROW { vy row | address -- }
 G4T-BUILD PAGE4 vy 7 LSHIFT + TO address
 64 0 DO
  address I 2* + VRAM + C@ CELLS G4T + @ address I 2* + 1+ VRAM + C@ CELLS G4T + @ 32 LSHIFT OR
  row I CELLS + !
 LOOP ;
: G5-ROW { vy row | address -- }
 G5T-BUILD PAGE4 vy 7 LSHIFT + TO address
 64 0 DO
  address I 2* + VRAM + C@ CELLS G5T + @ address I 2* + 1+ VRAM + C@ CELLS G5T + @ 32 LSHIFT OR
  row I CELLS + !
 LOOP ;
\ GRAPHIC6/7: 256 bytes per line; R#2 bit 5 is A16 (the page).
: G67-ROW { vy row table | address -- }
 PAGE6 vy 8 LSHIFT + VRAM + TO address
 64 0 DO
  address I 4 * + DUP C@ CELLS table + @ OVER 1+ C@ CELLS table + @ 16 LSHIFT OR
  OVER 2 + C@ CELLS table + @ 32 LSHIFT OR SWAP 3 + C@ CELLS table + @ 48 LSHIFT OR
  row I CELLS + !
 LOOP ;
\ ---- Sprite mode 2 (GRAPHIC3-7) ----
\ SPR2 per dot: 0 empty, else 16 + colour, plus 32 for a dot that takes part in collisions.
\ CC=1 lines show only after a CC=0 sprite on the same line and OR their colour into the
\ dots below; IC=1 dots never collide; EC shifts 32 dots left (data book SPRITE MODE 2).
CREATE SPR2 256 ALLOT
\ Winning colour group is independent of collision occupancy. A hidden non-CC
\ sprite can still collide, while a CC dot must not recolour an earlier group.
CREATE SPR2-GROUP 256 ALLOT
: SPR2-ATTR ( -- address ) 11 VR@ 3 AND 15 LSHIFT 5 VR@ 252 AND 7 LSHIFT OR ;
: SPR2-HIT ( x y -- )
 VSTATUS @ 32 OR VSTATUS !
 S2-HIT @ 8 VR@ 192 AND OR IF 2DROP EXIT THEN 7 + S2-Y ! 12 + S2-X ! 1 S2-HIT ! ;
: SPR2-DOT { px y c cc ic group | e -- }
 SPR2 px + C@ TO e
 cc IF
  e IF SPR2-GROUP px + C@ group = IF e 15 AND c OR e 240 AND OR SPR2 px + C! THEN
  ELSE c 16 OR SPR2 px + C! group SPR2-GROUP px + C! THEN EXIT
 THEN
 e IF ic 0= IF e 32 AND IF px y SPR2-HIT THEN e 32 OR SPR2 px + C! THEN EXIT THEN
 c 16 OR ic 0= IF 32 OR THEN SPR2 px + C! group SPR2-GROUP px + C! ;
VARIABLE SPR2-ANY
: SPRITE-LINE2 { y | count height mag size attr list row sx pat cbyte c cc ic shown px py bits last -- }
 SPR2 256 ERASE 0 SPR2-ANY !
 1 VR@ 2 AND IF 16 ELSE 8 THEN TO height 1 VR@ 1 AND 1+ TO mag height mag * TO size
 \ The attribute list is 512-byte aligned, so its 128 bytes never wrap in VRAM.
 SPR2-ATTR TO attr VRAM attr + TO list 31 TO last
 32 0 DO
  list I 4 * + C@ DUP 216 = IF DROP I TO last LEAVE THEN
  y SWAP - 1- 255 AND DUP size < IF
   \ The ninth sprite sets the overflow flag and ends the search.
   count 8 = IF DROP I 64 OR TO last LEAVE THEN
   count 1+ TO count mag / TO row
   list I 4 * + DUP 1+ C@ TO sx 2 + C@ TO pat
   attr 512 - I 16 * + row + SV@ TO cbyte
   cbyte 15 AND TO c cbyte 64 AND TO cc cbyte 32 AND TO ic
   cbyte 128 AND IF sx 32 - TO sx THEN
   height 16 = IF pat 252 AND TO pat THEN
   cc 0= shown OR IF
    cc 0= IF I 1+ TO shown THEN
    c B-TP @ OR IF
     1 SPR2-ANY !
     y 23 VR@ - 255 AND TO py
     height 8 / 0 DO
      pat 8 * row + I 16 * + SPR-PAT-BASE + SV@ TO bits
      bits IF 8 0 DO
       bits 128 I RSHIFT AND IF
        mag 0 DO sx K 8 * J + mag * + I + TO px
         px 0 256 WITHIN IF px py c cc ic shown SPR2-DOT THEN
        LOOP
       THEN
      LOOP THEN
     LOOP
    THEN
   THEN
  ELSE DROP THEN
 LOOP
 \ Nothing reads the searched sprite number before the line ends; write it once.
 VSTATUS @ 160 AND last OR VSTATUS ! ;
\ GRAPHIC5 sprite dots: colour bits 3-2 on the even dot and 1-0 on the odd dot (tiling).
: SPR2-PUT { row mode | c -- }
 SPR2-ANY @ 0= IF EXIT THEN
 32 0 DO SPR2 I 8 * + @ IF
  I 8 * DUP 8 + SWAP DO SPR2 I + C@ ?DUP IF 15 AND TO c
   mode 16 = IF c 2 RSHIFT row I 2* + C! c 3 AND row I 2* + 1+ C!
   ELSE mode 28 = IF G7-SPR c + C@ ELSE c THEN $0101 * row I 2* + W! THEN
  THEN LOOP
 THEN LOOP ;
: SPRITES2 ( vy row mode -- )
 8 VR@ 2 AND IF DROP 2DROP EXIT THEN ROT SPRITE-LINE2 SPR2-PUT ;
: V2-LINE { y | row vy -- }
 PICTURE y V2-OFFSET + 512 * + TO row y 23 VR@ + 255 AND TO vy
 7 VR@ 15 AND B-BACK ! 8 VR@ 32 AND B-TP !
 1 VR@ 64 AND 0= IF row BACK-CELL FILL-CELL EXIT THEN
 V2-MODE CASE
  0 OF vy row 0 CHAR-CELLS vy row SPRITES1 ENDOF
  2 OF vy row 2 CHAR-CELLS vy row SPRITES1 ENDOF
  4 OF vy row 4 CHAR-CELLS vy row SPRITES1 ENDOF
  8 OF vy row 8 CHAR-CELLS vy row 8 SPRITES2 ENDOF
  1 OF vy row TEXT1-ROW ENDOF
  9 OF vy row TEXT2-ROW ENDOF
  12 OF vy row G4-ROW vy row 12 SPRITES2 ENDOF
  16 OF vy row G5-ROW vy row 16 SPRITES2 ENDOF
  20 OF G4T-BUILD vy row G6T G67-ROW vy row 20 SPRITES2 ENDOF
  28 OF G7T-BUILD vy row G7T G67-ROW vy row 28 SPRITES2 ENDOF
  row BACK-CELL FILL-CELL
 ENDCASE ;
: V2-BORDERS ( -- )
 V2-OFFSET 0= IF EXIT THEN BACK-CELL
 10 0 DO PICTURE I 512 * + OVER FILL-CELL PICTURE I 202 + 512 * + OVER FILL-CELL LOOP DROP ;
INCLUDE src/v9958.fs
: V2-RGB-LINE { y -- }
 y V2-LINE
 PICTURE y V2-OFFSET + 512 * + RGB-PICTURE y V2-OFFSET + 2048 * +
 V2-MODE 28 = IF G7-RGB ELSE V2-RGB THEN RC-INDEX ;
: V2-TO { tick | edge line -- }
 BEGIN VSTART @ LINE-TICKS + TO edge tick edge >= WHILE
  LINE-TICKS V2-FH-STEP
  VLINE @ TO line
  line ACTIVE-LINES < IF line MACHINE @ 2 = IF V3-LINE ELSE V2-RGB-LINE THEN THEN
  edge VSTART !
  VDRAW @ 62 AND VDRAW !
  line 1+ VLINE !
  VLINE @ V2-TOTAL @ V2-TOP @ - = IF V2-TIMING-LATCH VDRAW @ 32 AND IF BLINK-STEP THEN THEN
  VLINE @ FRAME-LINES = IF
   0 VLINE ! 1 VFRAMES +! edge V2-EPOCH !
   V2-NOMINAL V2-TOTAL ! V2-IRQ
  THEN
  VLINE @
  ACTIVE-LINES = IF
   VSTATUS @ 128 OR VSTATUS ! V2-BORDERS RGB-BORDERS
   V2-MODE 28 = 1 AND SHOW-G7 ! VDRAW @ 32 AND 0= IF BLINK-STEP THEN V2-IRQ
  THEN
 REPEAT tick VSTART @ - V2-FH-STEP CMD-UPDATE ;
: V2-RESET ( -- ) RC-CLEAR
 V-RESET V2-TIMING-RESET 44 VDRAW ! 0 V2-ADDR ! 0 V2-FH ! 0 V2-PALLATCH ! 0 V2-PALFIRST ! 0 V2-S7 !
 0 CMD ! 0 CMD-TR ! 0 CMD-END ! -1 G4T-KEY ! -1 G5T-KEY ! -1 G7T-KEY ! PAL-RESET
 0 CMD-X ! 0 CMD-Y ! 0 CMD-LEFT ! 0 CMD-ROWS ! 0 CMD-NXB ! 0 V2-BD ! 0 V2-BX !
 RGB-PICTURE RGB-PICTURE# ERASE
 0 BLINK-ON ! 0 BLINK-COUNT ! 0 SHOW-G7 ! 0 S2-X ! 0 S2-Y ! 0 S2-HIT ! ;

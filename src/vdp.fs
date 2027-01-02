\ Beam-relative NTSC timing: one scanline is 228 CPU T states / 342 VDP dots.
\ MSX1 uses the first 16 KiB of VRAM, R#0-R#7 and a 256x192 picture; the larger
\ sizes serve the V9938/V9958 (128 KiB, R#0-R#46, 512x212). Snapshots keep MSX1 sizes.
CREATE VRAM 131072 ALLOT CREATE VREG 64 ALLOT CREATE PICTURE 108544 ALLOT
VARIABLE VADDR VARIABLE VBUFFER VARIABLE VLATCH VARIABLE VFIRST VARIABLE VSTATUS
VARIABLE VLINE VARIABLE VSTART VARIABLE VDRAW VARIABLE VFRAMES
CREATE SPR-COLOR 256 ALLOT CREATE SPR-OCCUPIED 256 ALLOT
: V@ ( address -- byte ) 16383 AND VRAM + C@ ;
: VR@ ( reg -- byte ) VREG + C@ ;
: BACKDROP ( -- color ) 7 VR@ 15 AND ;
: OPAQUE ( color -- color ) DUP 0= IF DROP BACKDROP THEN ;
: V-MODE ( -- mode )
 1 VR@ 16 AND IF 0 EXIT THEN
 0 VR@ 2 AND IF 2 EXIT THEN 1 VR@ 8 AND IF 3 ELSE 1 THEN ;
: V-IRQ ( -- )
 VSTATUS @ 128 AND 0<> 1 VR@ 32 AND 0<> AND IF CYCLES @ NEVER INT-SET ELSE NEVER NEVER INT-SET THEN ;
: V-REG! ( value reg -- ) VREG + C! V-IRQ ;
: V-DATA@ ( -- byte )
 0 VLATCH ! VBUFFER @ VADDR @ V@ VBUFFER ! VADDR @ 1+ 16383 AND VADDR ! ;
: V-DATA! ( byte -- )
 0 VLATCH ! VADDR @ VRAM + C! VADDR @ 1+ 16383 AND VADDR ! ;
: V-CONTROL! { value -- }
 VLATCH @ 0= IF value VFIRST ! 1 VLATCH ! EXIT THEN
 0 VLATCH ! value 128 AND IF VFIRST @ value 7 AND V-REG! EXIT THEN
 value 63 AND 8 LSHIFT VFIRST @ OR VADDR !
 value 64 AND 0= IF VADDR @ V@ VBUFFER ! VADDR @ 1+ 16383 AND VADDR ! THEN ;
: V-STATUS@ ( -- byte ) VSTATUS @ 31 VSTATUS ! 0 VLATCH ! V-IRQ ;
: BG-PIXEL { x y | cell pattern color row base -- color }
 BACKDROP 1 VR@ 64 AND 0= IF EXIT THEN DROP
 2 VR@ 15 AND 1024 * TO base y 7 AND TO row
 V-MODE 0= IF
  x 8 < x 248 >= OR IF BACKDROP EXIT THEN
  base y 8 / 40 * + x 8 - 6 / + V@ 8 * row + 4 VR@ 7 AND 2048 * + V@
  128 x 8 - 6 MOD RSHIFT AND IF 7 VR@ 4 RSHIFT ELSE BACKDROP THEN EXIT
 THEN
 base y 8 / 32 * + x 8 / + V@ TO cell
 V-MODE 3 = IF
  4 VR@ 7 AND 2048 * cell 8 * + y 28 AND 4 / + V@
  x 4 AND IF 15 AND ELSE 4 RSHIFT THEN OPAQUE EXIT
 THEN
 V-MODE 2 = IF
  y 64 / 256 * cell + 8 * row + TO pattern
  pattern 4 VR@ 3 AND 2048 * 2047 OR AND 4 VR@ 4 AND 2048 * OR V@ TO pattern
  y 64 / 256 * cell + 8 * row +
  3 VR@ 127 AND 64 * 63 OR AND 3 VR@ 128 AND 64 * OR V@ TO color
 ELSE
  4 VR@ 7 AND 2048 * cell 8 * + row + V@ TO pattern
  3 VR@ 64 * cell 8 / + V@ TO color
 THEN
 pattern 128 x 7 AND RSHIFT AND IF color 4 RSHIFT ELSE color 15 AND THEN OPAQUE ;
: SV@ ( address -- byte ) MACHINE @ IF 131071 ELSE 16383 THEN AND VRAM + C@ ;
\ Sprite mode 1 tables: TMS9918A R#5/R#6, or V9938 R#5 A14-A7 with R#11 A16-A15.
: SPR-ATTR-BASE ( -- address )
 MACHINE @ IF 11 VR@ 3 AND 15 LSHIFT 5 VR@ 7 LSHIFT OR ELSE 5 VR@ 127 AND 128 * THEN ;
: SPR-PAT-BASE ( -- address ) 6 VR@ MACHINE @ IF 63 ELSE 7 THEN AND 2048 * ;
: SPRITE-LINE { y | count sy sx pat attr height mag row bits col px address -- }
 SPR-COLOR 256 ERASE SPR-OCCUPIED 256 ERASE
 V-MODE 0= 1 VR@ 64 AND 0= OR IF EXIT THEN
 1 VR@ 2 AND IF 16 ELSE 8 THEN TO height
 1 VR@ 1 AND 1+ TO mag
 32 0 DO
  SPR-ATTR-BASE I 4 * + TO address address SV@ TO sy
  sy 208 = IF LEAVE THEN
  sy 1+ 255 AND DUP 224 > IF 256 - THEN TO sy
  y sy - DUP 0>= SWAP height mag * < AND IF
   count 4 = IF VSTATUS @ 64 AND 0= IF VSTATUS @ 224 AND 64 OR I OR VSTATUS ! THEN LEAVE THEN
   count 1+ TO count
   address 1+ SV@ TO sx address 2 + SV@ TO pat address 3 + SV@ TO attr
   attr 128 AND IF sx 32 - TO sx THEN
   y sy - mag / TO row height 16 = IF pat 252 AND TO pat THEN
   height 0 DO
    pat 8 * row + I 8 / 16 * + SPR-PAT-BASE + SV@ TO bits
    bits 128 I 7 AND RSHIFT AND IF
     mag 0 DO
      sx J mag * + I + TO px
      px 0 256 WITHIN IF
       attr 15 AND TO col
       col IF SPR-OCCUPIED px + C@ IF 2 SPR-OCCUPIED px + C! ELSE 1 SPR-OCCUPIED px + C! THEN
        SPR-COLOR px + C@ 0= IF col SPR-COLOR px + C! THEN
       THEN
      THEN
     LOOP
    THEN
   LOOP
  THEN
 LOOP ;
: BG-DATA { x y | cell offset bits pair -- bits foreground background }
 1 VR@ 64 AND 0= IF 0 BACKDROP DUP EXIT THEN
 2 VR@ 15 AND 1024 * y 8 / 32 * + x 8 / + V@ TO cell
 V-MODE 3 = IF
  4 VR@ 7 AND 2048 * cell 8 * + y 28 AND 4 / + V@ TO pair
  240 pair 4 RSHIFT OPAQUE pair 15 AND OPAQUE EXIT
 THEN
 V-MODE 2 = IF
  y 64 / 256 * cell + 8 * y 7 AND + TO offset
  offset 4 VR@ 3 AND 2048 * 2047 OR AND 4 VR@ 4 AND 2048 * OR V@ TO bits
  offset 3 VR@ 127 AND 64 * 63 OR AND 3 VR@ 128 AND 64 * OR V@ TO pair
 ELSE
  4 VR@ 7 AND 2048 * cell 8 * + y 7 AND + V@ TO bits
  3 VR@ 64 * cell 8 / + V@ TO pair
 THEN bits pair 4 RSHIFT OPAQUE pair 15 AND OPAQUE ;
: PUT-PIXEL { color x -- }
 SPR-COLOR x + C@ ?DUP IF TO color THEN
 SPR-OCCUPIED x + C@ 2 = IF VSTATUS @ 32 OR VSTATUS ! THEN
 color PICTURE VLINE @ 256 * + x + C! ;
\ Eight-pixel rendering: registers are fixed during one DRAW-TO-X call, so the
\ table addresses are computed once per call and a cell becomes one 64-bit store.
$0101010101010101 CONSTANT ONES
CREATE MASK8 256 CELLS ALLOT
: MASK8-INIT ( -- )
 256 0 DO 0 8 0 DO J 128 I RSHIFT AND IF 255 I 8 * LSHIFT OR THEN LOOP MASK8 I CELLS + ! LOOP ;
MASK8-INIT
\ Colour pairs for every backdrop: cell 0 = background bytes, cell 1 = foreground XOR
\ background. Colour 0 shows the backdrop. Constant after loading, never invalidated.
CREATE PAIR-CELLS 65536 ALLOT
: PAIR-CELLS-INIT ( -- )
 16 0 DO 256 0 DO
  I 15 AND ?DUP 0= IF J THEN I 4 RSHIFT ?DUP 0= IF J THEN { back fore -- }
  PAIR-CELLS J 12 LSHIFT + I 4 LSHIFT + back ONES * OVER ! fore back XOR ONES * SWAP CELL+ !
 LOOP LOOP ;
PAIR-CELLS-INIT
\ Each row word draws the whole cells covering [from, until) from the current VRAM.
: ROW-G1 { name pats cols pairs -- } ( end out -- )
 DO
  name C@ DUP 3 RSHIFT cols + C@ 4 LSHIFT pairs +
  SWAP 3 LSHIFT pats + C@ CELLS MASK8 + @ OVER CELL+ @ AND SWAP @ XOR I !
  1 +TO name
 8 +LOOP ;
: ROW-G2 { name pats cols cmask pairs -- } ( end out -- )
 DO
  name C@ 3 LSHIFT DUP cmask AND cols + C@ 4 LSHIFT pairs +
  SWAP pats + C@ CELLS MASK8 + @ OVER CELL+ @ AND SWAP @ XOR I !
  1 +TO name
 8 +LOOP ;
: ROW-MC { name pats pairs -- } ( end out -- )
 DO
  name C@ 3 LSHIFT pats + C@ 4 LSHIFT pairs +
  DUP CELL+ @ $FFFFFFFF AND SWAP @ XOR I !
  1 +TO name
 8 +LOOP ;
: BG-CELLS { from until row mode | y name pairs offset -- }
 1 VR@ 64 AND 0= IF row from + until from - BACKDROP FILL EXIT THEN
 VLINE @ TO y BACKDROP 12 LSHIFT PAIR-CELLS + TO pairs
 2 VR@ 15 AND 10 LSHIFT y 3 RSHIFT 5 LSHIFT + VRAM + from 3 RSHIFT + TO name
 row until + row from +
 mode 2 = IF
  y 6 RSHIFT 11 LSHIFT y 7 AND + TO offset
  name
  4 VR@ DUP 3 AND 11 LSHIFT 2047 OR offset AND SWAP 4 AND 11 LSHIFT OR VRAM +
  3 VR@ DUP 127 AND 6 LSHIFT 63 OR DUP offset AND ROT 128 AND 6 LSHIFT OR VRAM + SWAP
  pairs ROW-G2 EXIT
 THEN
 name 4 VR@ 7 AND 11 LSHIFT VRAM +
 mode 3 = IF y 28 AND 2 RSHIFT + pairs ROW-MC EXIT THEN
 y 7 AND + 3 VR@ 6 LSHIFT VRAM + pairs ROW-G1 ;
: OVERLAY { from until row -- }
 until from DO SPR-OCCUPIED I + C@ ?DUP IF
  2 = IF VSTATUS @ 32 OR VSTATUS ! THEN
  SPR-COLOR I + C@ row I + C!
 THEN LOOP ;
\ Cells straddling the beam are drawn whole, then the bytes outside [x, until) put back.
: DRAW-TO-X { until | x row mode left right lp rp n -- }
 VLINE @ 192 >= IF EXIT THEN
 until 0 MAX 256 MIN TO until VDRAW @ TO x until VDRAW !
 x until >= IF EXIT THEN
 PICTURE VLINE @ 8 LSHIFT + TO row V-MODE TO mode
 mode 0= IF until x DO I VLINE @ BG-PIXEL I PUT-PIXEL LOOP EXIT THEN
 x 7 AND until 7 AND OR IF
  x 7 INVERT AND row + TO lp until 1- 7 INVERT AND row + TO rp
  lp @ TO left rp @ TO right
  x 7 INVERT AND until 7 + 7 INVERT AND row mode BG-CELLS
  x 7 AND 3 LSHIFT TO n -1 n LSHIFT lp @ left XOR AND left XOR lp !
  until 7 AND ?DUP IF 3 LSHIFT TO n -1 n LSHIFT rp @ right XOR AND rp @ XOR rp ! THEN
 ELSE x until row mode BG-CELLS THEN
 until 7 + 3 RSHIFT x 3 RSHIFT DO
  SPR-OCCUPIED I CELLS + @ IF I 3 LSHIFT x MAX I 3 LSHIFT 8 + until MIN row OVERLAY THEN
 LOOP ;

: V-TO { tick | edge -- }
 BEGIN VSTART @ LINE-TICKS + TO edge tick edge >= WHILE
  256 DRAW-TO-X edge VSTART ! 0 VDRAW !
  VLINE @ 1+ DUP FRAME-LINES = IF DROP 0 1 VFRAMES +! THEN VLINE !
  VLINE @ 192 = IF VSTATUS @ 128 OR VSTATUS ! V-IRQ THEN
  VLINE @ 192 < IF VLINE @ SPRITE-LINE THEN
 REPEAT
 tick VSTART @ - 3 * 2 / 43 - 0 MAX 256 MIN VDRAW @ MAX DRAW-TO-X ;
: V-RESET ( -- )
 VRAM 131072 ERASE VREG 64 ERASE PICTURE 108544 ERASE
 0 VADDR ! 0 VBUFFER ! 0 VLATCH ! 0 VFIRST ! 31 VSTATUS !
 0 VLINE ! 0 VSTART ! 0 VDRAW ! 0 VFRAMES ! SPR-COLOR 256 ERASE SPR-OCCUPIED 256 ERASE ;

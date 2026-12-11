\ Beam-relative NTSC timing: one scanline is 228 CPU T states / 342 VDP dots.
CREATE VRAM 16384 ALLOT CREATE VREG 8 ALLOT CREATE PICTURE 49152 ALLOT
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
: SPRITE-LINE { y | count sy sx pat attr height mag row bits col px address -- }
 SPR-COLOR 256 ERASE SPR-OCCUPIED 256 ERASE
 V-MODE 0= 1 VR@ 64 AND 0= OR IF EXIT THEN
 1 VR@ 2 AND IF 16 ELSE 8 THEN TO height
 1 VR@ 1 AND 1+ TO mag
 32 0 DO
  5 VR@ 127 AND 128 * I 4 * + TO address address V@ TO sy
  sy 208 = IF LEAVE THEN
  sy 1+ 255 AND DUP 224 > IF 256 - THEN TO sy
  y sy - DUP 0>= SWAP height mag * < AND IF
   count 4 = IF VSTATUS @ 64 AND 0= IF VSTATUS @ 224 AND 64 OR I OR VSTATUS ! THEN LEAVE THEN
   count 1+ TO count
   address 1+ V@ TO sx address 2 + V@ TO pat address 3 + V@ TO attr
   attr 128 AND IF sx 32 - TO sx THEN
   y sy - mag / TO row height 16 = IF pat 252 AND TO pat THEN
   height 0 DO
    pat 8 * row + I 8 / 16 * + 6 VR@ 7 AND 2048 * + V@ TO bits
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
: DRAW-TO-X { until | x bits foreground background -- }
 VLINE @ 192 >= IF EXIT THEN
 until 0 MAX 256 MIN TO until VDRAW @ TO x
 BEGIN x until < WHILE
  x 7 AND 0= until x - 8 >= AND V-MODE 0<> AND IF
   x VLINE @ BG-DATA TO background TO foreground TO bits
   8 0 DO bits 128 I RSHIFT AND IF foreground ELSE background THEN x I + PUT-PIXEL LOOP
   x 8 + TO x
  ELSE x VLINE @ BG-PIXEL x PUT-PIXEL x 1+ TO x THEN
 REPEAT until VDRAW ! ;
: V-TO { tick | edge -- }
 BEGIN VSTART @ LINE-TICKS + TO edge tick edge >= WHILE
  256 DRAW-TO-X edge VSTART ! 0 VDRAW !
  VLINE @ 1+ DUP FRAME-LINES = IF DROP 0 1 VFRAMES +! THEN VLINE !
  VLINE @ 192 = IF VSTATUS @ 128 OR VSTATUS ! V-IRQ THEN
  VLINE @ 192 < IF VLINE @ SPRITE-LINE THEN
 REPEAT
 tick VSTART @ - 3 * 2 / 43 - 0 MAX 256 MIN VDRAW @ MAX DRAW-TO-X ;
: V-RESET ( -- )
 VRAM 16384 ERASE VREG 8 ERASE PICTURE 49152 ERASE
 0 VADDR ! 0 VBUFFER ! 0 VLATCH ! 0 VFIRST ! 31 VSTATUS !
 0 VLINE ! 0 VSTART ! 0 VDRAW ! 0 VFRAMES ! SPR-COLOR 256 ERASE SPR-OCCUPIED 256 ERASE ;

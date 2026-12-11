\ V9938 (MSX2) and V9958 (MSX2+) VDP, MIT copyright 2026 fukuyori.
\ Register, status, palette and table layouts follow the V9938 Technical Data Book
\ (Grauw edition) and the Grauw VDP tutorial; see docs/PLAN.md for references.
\ Each scanline is drawn whole at its end, so register writes take effect per line.
\ Stage-2 scope: TEXT1, GRAPHIC1-4, MULTICOLOR, sprite mode 1, HMMC/HMMV/HMMM/YMMM.
VARIABLE V2-ADDR VARIABLE V2-FH VARIABLE V2-PALFIRST VARIABLE V2-PALLATCH VARIABLE V2-S7
VARIABLE CMD VARIABLE CMD-END VARIABLE CMD-TR
VARIABLE CMD-X VARIABLE CMD-Y VARIABLE CMD-LEFT VARIABLE CMD-ROWS VARIABLE CMD-NXB
CREATE PALREG 32 ALLOT
\ Host RGB for GFX-INDEXED: entries 0..15 follow the palette registers.
CREATE V2-RGB 256 CELLS ALLOT V2-RGB 256 CELLS ERASE
\ Reset palette as G<<8 | R<<4 | B (Grauw VDP tutorial's default palette).
CREATE PAL-DEFAULT
 $000 , $000 , $611 , $733 , $117 , $327 , $151 , $627 ,
 $171 , $373 , $661 , $664 , $411 , $265 , $555 , $777 ,
: LEVEL ( 0..7 -- 0..255 ) 255 * 7 / ;
: PAL-RGB! { i | b1 b2 -- }
 PALREG i 2* + C@ TO b1 PALREG i 2* + 1+ C@ TO b2
 b1 4 RSHIFT 7 AND LEVEL 16 LSHIFT b2 7 AND LEVEL 8 LSHIFT OR b1 7 AND LEVEL OR
 V2-RGB i CELLS + ! ;
: PAL-RESET ( -- )
 16 0 DO PAL-DEFAULT I CELLS + @ { w -- }
  w 4 RSHIFT 7 AND 4 LSHIFT w 7 AND OR PALREG I 2* + C!
  w 8 RSHIFT 7 AND PALREG I 2* + 1+ C! I PAL-RGB! LOOP ;
: PAL-ALL ( -- ) 16 0 DO I PAL-RGB! LOOP ;
\ Mode number M5 M4 M3 M2 M1: G1 0, T1 1, MC 2, G2 4, G3 8, T2 9, G4 12, G5 16, G6 20, G7 28.
: V2-MODE ( -- mode ) 1 VR@ 4 RSHIFT 1 AND 1 VR@ 2 RSHIFT 2 AND OR 0 VR@ 1 LSHIFT 28 AND OR ;
: ACTIVE-LINES ( -- n ) MACHINE @ IF 9 VR@ 128 AND IF 212 EXIT THEN THEN 192 ;
: V2-IRQ ( -- )
 VSTATUS @ 128 AND 0<> 1 VR@ 32 AND 0<> AND V2-FH @ 0<> 0 VR@ 16 AND 0<> AND OR
 IF CYCLES @ NEVER INT-SET ELSE NEVER NEVER INT-SET THEN ;
\ The address counter carries into R#14 except in TEXT1, GRAPHIC1, GRAPHIC2 and MULTICOLOR.
: V2-INC ( -- )
 V2-ADDR @ V2-MODE DUP 3 < SWAP 4 = OR IF
  DUP 1+ 16383 AND SWAP 114688 AND OR
 ELSE 1+ 131071 AND DUP 14 RSHIFT 14 VREG + C! THEN V2-ADDR ! ;
: V2-DATA@ ( -- byte )
 0 VLATCH ! VBUFFER @ V2-ADDR @ VRAM + C@ VBUFFER ! V2-INC ;
: V2-DATA! ( byte -- ) 0 VLATCH ! V2-ADDR @ VRAM + C! V2-INC ;
\ ---- Commands ----
: DOTS/BYTE ( -- n ) V2-MODE CASE 12 OF 2 ENDOF 16 OF 4 ENDOF 20 OF 2 ENDOF 28 OF 1 ENDOF 0 SWAP ENDCASE ;
: LINE-BYTES ( -- n ) V2-MODE 20 < IF 128 ELSE 256 THEN ;
: SCREEN-W ( -- dots ) V2-MODE DUP 16 = SWAP 20 = OR IF 512 ELSE 256 THEN ;
: BADDR ( x y -- address ) 1023 AND LINE-BYTES * SWAP DOTS/BYTE / + 131071 AND ;
: R16@ ( reg -- n ) DUP VR@ SWAP 1+ VR@ 8 LSHIFT OR ;
: DIX ( -- step ) 45 VR@ 4 AND IF DOTS/BYTE NEGATE ELSE DOTS/BYTE THEN ;
: DIY ( -- step ) 45 VR@ 8 AND IF -1 ELSE 1 THEN ;
\ Bytes per row, clipped at the screen edge in the X direction (DIX).
: ROW-BYTES { x n -- bytes }
 45 VR@ 4 AND IF x DOTS/BYTE / 1+ ELSE SCREEN-W x - DOTS/BYTE / THEN n MIN 0 MAX ;
: NX-BYTES ( -- n ) 40 R16@ 511 AND ?DUP 0= IF 512 THEN DOTS/BYTE / 1 MAX ;
: NY-ROWS ( -- n ) 42 R16@ 1023 AND ?DUP 0= IF 1024 THEN ;
\ Command duration estimate (decision D8): CPU clocks per byte plus per row; not measured.
: CMD-BUSY ( bytes rows per-byte -- ) ROT * SWAP 32 * + CYCLES @ + CMD-END ! ;
: HMMV ( -- ) { | dx dy n rows -- }
 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 dx NX-BYTES ROW-BYTES TO n NY-ROWS TO rows
 rows 0 ?DO n 0 ?DO 44 VR@ dx DIX I * + dy BADDR VRAM + C! LOOP dy DIY + 1023 AND TO dy LOOP
 12 CMD ! n rows * rows 8 CMD-BUSY ;
: HMMM ( -- ) { | sx sy dx dy n rows -- }
 32 R16@ 511 AND TO sx 34 R16@ 1023 AND TO sy 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 sx NX-BYTES ROW-BYTES dx SWAP ROW-BYTES TO n NY-ROWS TO rows
 rows 0 ?DO
  n 0 ?DO sx DIX I * + sy BADDR VRAM + C@ dx DIX I * + dy BADDR VRAM + C! LOOP
  sy DIY + 1023 AND TO sy dy DIY + 1023 AND TO dy
 LOOP 13 CMD ! n rows * rows 16 CMD-BUSY ;
: YMMM ( -- ) { | sy dx dy n rows -- }
 34 R16@ 1023 AND TO sy 36 R16@ 511 AND TO dx 38 R16@ 1023 AND TO dy
 dx 1024 ROW-BYTES TO n NY-ROWS TO rows
 rows 0 ?DO
  n 0 ?DO dx DIX I * + sy BADDR VRAM + C@ dx DIX I * + dy BADDR VRAM + C! LOOP
  sy DIY + 1023 AND TO sy dy DIY + 1023 AND TO dy
 LOOP 14 CMD ! n rows * rows 16 CMD-BUSY ;
\ HMMC: R#44 is written to the destination at start and on every later R#44 write.
: HMMC-PUT ( byte -- )
 CMD-X @ CMD-Y @ BADDR VRAM + C!
 CMD-X @ DIX + CMD-X ! -1 CMD-LEFT +!
 CMD-LEFT @ 0> IF EXIT THEN
 -1 CMD-ROWS +! CMD-ROWS @ 0> IF
  36 R16@ 511 AND CMD-X ! CMD-Y @ DIY + 1023 AND CMD-Y ! CMD-NXB @ CMD-LEFT !
 ELSE 0 CMD ! 0 CMD-TR ! THEN ;
: HMMC ( -- )
 36 R16@ 511 AND CMD-X ! 38 R16@ 1023 AND CMD-Y !
 CMD-X @ NX-BYTES ROW-BYTES DUP CMD-NXB ! CMD-LEFT ! NY-ROWS CMD-ROWS !
 CMD-NXB @ 0= IF 0 CMD ! EXIT THEN
 15 CMD ! NEVER CMD-END ! 1 CMD-TR ! 44 VR@ HMMC-PUT ;
: CMD-START ( -- )
 0 CMD ! 0 CMD-TR ! DOTS/BYTE 0= IF EXIT THEN
 46 VR@ 4 RSHIFT CASE
  12 OF HMMV ENDOF 13 OF HMMM ENDOF 14 OF YMMM ENDOF 15 OF HMMC ENDOF
 ENDCASE ;
: CMD-UPDATE ( -- ) CMD @ IF CMD-END @ CYCLES @ <= IF 0 CMD ! 0 CMD-TR ! THEN THEN ;
\ ---- Registers and ports ----
: V2-REG! { value reg -- }
 reg 47 >= IF EXIT THEN value reg VREG + C!
 reg CASE
  14 OF V2-ADDR @ 16383 AND value 7 AND 14 LSHIFT OR V2-ADDR ! ENDOF
  16 OF 0 V2-PALLATCH ! ENDOF
  44 OF CMD @ 15 = IF value HMMC-PUT THEN ENDOF
  46 OF CMD-START ENDOF
 ENDCASE V2-IRQ ;
: V2-CONTROL! { value -- }
 VLATCH @ 0= IF value VFIRST ! 1 VLATCH ! EXIT THEN
 0 VLATCH ! value 128 AND IF VFIRST @ value 63 AND V2-REG! EXIT THEN
 value 63 AND 8 LSHIFT VFIRST @ OR 14 VR@ 7 AND 14 LSHIFT OR V2-ADDR !
 value 64 AND 0= IF V2-ADDR @ VRAM + C@ VBUFFER ! V2-INC THEN ;
: V2-PALETTE! { value | i -- }
 V2-PALLATCH @ 0= IF value V2-PALFIRST ! 1 V2-PALLATCH ! EXIT THEN
 0 V2-PALLATCH ! 16 VR@ 15 AND TO i
 V2-PALFIRST @ PALREG i 2* + C! value PALREG i 2* + 1+ C! i PAL-RGB!
 i 1+ 15 AND 16 VREG + C! ;
: V2-INDIRECT! { value | r -- }
 17 VR@ 63 AND TO r r 17 <> IF value r V2-REG! THEN
 17 VR@ 128 AND 0= IF 17 VR@ 1+ 63 AND 17 VREG + C! THEN ;
\ HR: outside the 256 display dots, using the same beam mapping as the MSX1 renderer.
: V2-HR? ( -- flag ) CYCLES @ VSTART @ - DUP 29 < SWAP 199 >= OR ;
: V2-STATUS@ ( -- byte )
 0 VLATCH ! CMD-UPDATE
 15 VR@ 15 AND CASE
  0 OF VSTATUS @ 31 VSTATUS ! V2-IRQ ENDOF
  1 OF V2-FH @ 0<> 1 AND MACHINE @ 2 = IF 4 OR THEN 0 V2-FH ! V2-IRQ ENDOF
  2 OF CMD-TR @ IF 128 ELSE 0 THEN VLINE @ ACTIVE-LINES >= IF 64 OR THEN
   V2-HR? IF 32 OR THEN 12 OR CMD @ 0<> 1 AND OR ENDOF
  4 OF 254 ENDOF 6 OF 252 ENDOF 7 OF V2-S7 @ ENDOF 9 OF 254 ENDOF
  0 SWAP
 ENDCASE ;
\ ---- Rendering ----
CREATE MASKD 16 CELLS ALLOT
: MASKD-INIT ( -- )
 16 0 DO 0 4 0 DO J 8 I RSHIFT AND IF $FFFF I 16 * LSHIFT OR THEN LOOP MASKD I CELLS + ! LOOP ;
MASKD-INIT
VARIABLE B-BACK VARIABLE B-TP CREATE G4T 256 CELLS ALLOT VARIABLE G4T-KEY -1 G4T-KEY !
: OPQ2 ( color -- color ) DUP 0= B-TP @ 0= AND IF DROP B-BACK @ THEN ;
: G4T-BUILD ( -- )
 B-BACK @ B-TP @ IF 16 OR THEN DUP G4T-KEY @ = IF DROP EXIT THEN G4T-KEY !
 256 0 DO I 4 RSHIFT OPQ2 $0101 * I 15 AND OPQ2 $0101 * 16 LSHIFT OR G4T I CELLS + ! LOOP ;
: V2-OFFSET ( -- rows ) 9 VR@ 128 AND IF 0 ELSE 10 THEN ;
: FILL-ROW ( row color -- ) ONES * SWAP 64 0 DO 2DUP I CELLS + ! LOOP 2DROP ;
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
  6 0 DO bits 128 I RSHIFT AND IF fg $0101 * row J 6 * I + 8 + 2* + W! THEN LOOP
 LOOP ;
: G4-ROW { vy row | address -- }
 G4T-BUILD 2 VR@ 5 RSHIFT 3 AND 15 LSHIFT vy 7 LSHIFT + TO address
 64 0 DO
  address I 2* + VRAM + C@ CELLS G4T + @ address I 2* + 1+ VRAM + C@ CELLS G4T + @ 32 LSHIFT OR
  row I CELLS + !
 LOOP ;
: V2-LINE { y | row vy -- }
 PICTURE y V2-OFFSET + 512 * + TO row y 23 VR@ + 255 AND TO vy
 7 VR@ 15 AND B-BACK ! 8 VR@ 32 AND B-TP !
 1 VR@ 64 AND 0= IF row B-BACK @ FILL-ROW EXIT THEN
 V2-MODE CASE
  0 OF vy row 0 CHAR-CELLS vy row SPRITES1 ENDOF
  2 OF vy row 2 CHAR-CELLS vy row SPRITES1 ENDOF
  4 OF vy row 4 CHAR-CELLS vy row SPRITES1 ENDOF
  8 OF vy row 8 CHAR-CELLS ENDOF
  1 OF vy row TEXT1-ROW ENDOF
  12 OF vy row G4-ROW ENDOF
  row B-BACK @ FILL-ROW
 ENDCASE ;
: V2-BORDERS ( -- )
 V2-OFFSET 0= IF EXIT THEN 7 VR@ 15 AND
 10 0 DO PICTURE I 512 * + OVER FILL-ROW PICTURE I 202 + 512 * + OVER FILL-ROW LOOP DROP ;
: V2-TO { tick | edge line -- }
 BEGIN VSTART @ LINE-TICKS + TO edge tick edge >= WHILE
  VLINE @ TO line
  line ACTIVE-LINES < IF line V2-LINE THEN
  line 256 < IF line 23 VR@ + 255 AND 19 VR@ = IF 1 V2-FH ! V2-IRQ THEN THEN
  edge VSTART !
  line 1+ DUP FRAME-LINES = IF DROP 0 1 VFRAMES +! THEN DUP VLINE !
  ACTIVE-LINES = IF VSTATUS @ 128 OR VSTATUS ! V2-BORDERS V2-IRQ THEN
 REPEAT CMD-UPDATE ;
: V2-RESET ( -- )
 V-RESET 0 V2-ADDR ! 0 V2-FH ! 0 V2-PALLATCH ! 0 V2-PALFIRST ! 0 V2-S7 !
 0 CMD ! 0 CMD-TR ! 0 CMD-END ! -1 G4T-KEY ! PAL-RESET ;

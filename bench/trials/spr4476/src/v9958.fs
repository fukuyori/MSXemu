\ V9958 extensions, MIT copyright 2026 fukuyori.
\ Yamaha V9958 Technical Data Book (1988), printed pp. 5-10. See docs/PLAN.md.
\ Included after the V9938 background/sprite words and before the beam runner.
434176 CONSTANT RGB-PICTURE#
CREATE RGB-PICTURE RGB-PICTURE# ALLOT
CREATE SCROLL-ROW 1024 ALLOT CREATE RGB-SCROLL 4096 ALLOT
CREATE YJK-TABLE 524288 ALLOT
: SIGN6 ( n -- signed ) DUP 32 AND IF 64 - THEN ;
: RGB5 ( r g b -- rgb ) 0 MAX 31 MIN 255 * 31 / >R
 0 MAX 31 MIN 255 * 31 / 8 LSHIFT SWAP 0 MAX 31 MIN 255 * 31 / 16 LSHIFT OR R> OR ;
: YJK-INIT ( -- )
 64 0 DO 64 0 DO 32 0 DO
  I K SIGN6 + I J SIGN6 + I 5 * K SIGN6 2* - J SIGN6 - 2 + 4 / RGB5
  YJK-TABLE K 2048 * J 32 * + I + 4 * + L!
 LOOP LOOP LOOP ;
YJK-INIT
: YJK? ( -- flag ) MACHINE @ 2 = 25 VR@ 8 AND 0<> AND
 V2-MODE DUP 20 = SWAP 28 = OR AND ;
: RGB-FILL { address pixels color -- }
 color DUP 32 LSHIFT OR pixels 2/ 0 ?DO DUP address I CELLS + ! LOOP DROP ;
: BACK-RGB ( -- rgb )
 YJK? IF 7 VR@ 15 AND CELLS V2-RGB + @ EXIT THEN
 V2-MODE 28 = IF 7 VR@ CELLS G7-RGB + @ EXIT THEN
 V2-MODE 16 = IF 0 G5-BACK ELSE 7 VR@ 15 AND THEN CELLS V2-RGB + @ ;
: RGB-BACK { address pixels | pair -- }
 V2-MODE 16 = YJK? 0= AND IF
  0 G5-BACK CELLS V2-RGB + @ 1 G5-BACK CELLS V2-RGB + @ 32 LSHIFT OR
 ELSE BACK-RGB DUP 32 LSHIFT OR THEN TO pair
 pixels 2/ 0 DO pair address I CELLS + ! LOOP ;
: INDEX-RGB { row rgb table -- }
 256 0 DO
  row I 2* + C@ CELLS table + @ row I 2* + 1+ C@ CELLS table + @ 32 LSHIFT OR
  rgb I CELLS + ! LOOP ;

\ Provisional cost model: require one hit per eight conversions over two screens.
: RC-SAMPLE ( -- )
 1 RC-ROWS +! RC-ROWS @ 424 = IF
  RC-HITS @ 8 * 424 < IF 1696 RC-SKIP ! THEN
  0 RC-ROWS ! 0 RC-HITS !
 THEN ;
: RC-INDEX { row rgb table | tag slot old saved -- }
 RC-SKIP @ IF -1 RC-SKIP +! row rgb table INDEX-RGB EXIT THEN
 table G7-RGB = IF -1 ELSE RC-GEN @ THEN TO tag
 row PICTURE - DUP RC-PIX + TO old 512 / CELLS RC-TAGS + TO slot
 rgb RGB-PICTURE - RC-OUT + TO saved
 slot @ tag = IF row 512 old 512 COMPARE 0= IF
  saved rgb 2048 MOVE 1 RC-HITS +! RC-SAMPLE EXIT
 THEN THEN
 row rgb table INDEX-RGB
 row old 512 MOVE rgb saved 2048 MOVE tag slot ! RC-SAMPLE ;
\ Used only to migrate old files whose stored picture predates RGB output.
: RGB-RESTORE ( -- )
 212 0 DO PICTURE I 512 * + RGB-PICTURE I 2048 * +
  SHOW-G7 @ IF G7-RGB ELSE V2-RGB THEN INDEX-RGB LOOP ;
: RGB-BORDERS ( -- )
 V2-OFFSET 0= IF EXIT THEN
 10 0 DO RGB-PICTURE I 2048 * + 512 RGB-BACK
  RGB-PICTURE I 202 + 2048 * + 512 RGB-BACK LOOP ;
\ Draw backgrounds alone: the hardware scrolls the background, never the sprites.
: V3-BG { vy row -- }
 V2-MODE CASE
  0 OF vy row 0 CHAR-CELLS ENDOF 2 OF vy row 2 CHAR-CELLS ENDOF
  4 OF vy row 4 CHAR-CELLS ENDOF 8 OF vy row 8 CHAR-CELLS ENDOF
  12 OF vy row G4-ROW ENDOF 16 OF vy row G5-ROW ENDOF
  20 OF G4T-BUILD vy row G6T G67-ROW ENDOF
  28 OF G7T-BUILD vy row G7T G67-ROW ENDOF
  row BACK-CELL FILL-CELL
 ENDCASE ;
: V3-SCROLL? ( -- flag ) 25 VR@ 3 AND 26 VR@ 63 AND OR 27 VR@ 7 AND OR 0<> ;
: V3-LEFT ( -- pixels ) 27 VR@ 7 AND 2* ;
: V3-ORIGIN ( -- pixels ) 26 VR@ 25 VR@ 1 AND IF 63 ELSE 31 THEN AND 16 * ;
: V3-MASK ( -- n ) 25 VR@ 1 AND IF 1023 ELSE 511 THEN ;
: SCROLL-COPY { source dest bytes origin total | first -- }
 total origin - bytes MIN TO first source origin + dest first MOVE
 bytes first - ?DUP IF source dest first + ROT MOVE THEN ;
: SCROLL-INDEX { vy row | r2 left origin mask -- }
 2 VR@ TO r2 V3-LEFT TO left V3-ORIGIN TO origin V3-MASK TO mask
 25 VR@ 1 AND IF
  r2 32 INVERT AND VREG 2 + C! vy SCROLL-ROW V3-BG
  r2 32 OR VREG 2 + C! vy SCROLL-ROW 512 + V3-BG
  r2 VREG 2 + C!
 ELSE vy SCROLL-ROW V3-BG THEN
 row BACK-CELL FILL-CELL
 SCROLL-ROW row left + 512 left - origin mask 1+ SCROLL-COPY ;
: V3-SPRITES { vy row -- }
 V2-MODE CASE
  0 OF vy row SPRITES1 ENDOF 2 OF vy row SPRITES1 ENDOF 4 OF vy row SPRITES1 ENDOF
  8 OF vy row 8 SPRITES2 ENDOF 12 OF vy row 12 SPRITES2 ENDOF
  16 OF vy row 16 SPRITES2 ENDOF 20 OF vy row 20 SPRITES2 ENDOF
  28 OF vy row 28 SPRITES2 ENDOF
 ENDCASE ;
\ One source line of YJK, decoded before horizontal scrolling so that each four-byte
\ chroma group remains tied to its VRAM position (including YAE palette pixels).
: YJK-ROW { vy rgb | source jk byte color attribute -- }
 PAGE6 vy 256 * + VRAM + TO source
 25 VR@ 16 AND 0<> TO attribute
 64 0 DO
  source I 4 * + TO byte
  byte C@ 7 AND byte 1+ C@ 7 AND 3 LSHIFT OR 32 *
  byte 2 + C@ 7 AND byte 3 + C@ 7 AND 3 LSHIFT OR 2048 * + TO jk
  4 0 DO
   byte I + C@ TO color
   attribute color 8 AND 0<> AND IF color 4 RSHIFT CELLS V2-RGB + @
   ELSE YJK-TABLE jk color 3 RSHIFT + 4 * + L@ THEN
   DUP 32 LSHIFT OR rgb J 4 * I + 8 * + !
  LOOP
 LOOP ;
: YJK-SCROLL { vy rgb | r2 left origin mask -- }
 2 VR@ TO r2 V3-LEFT TO left V3-ORIGIN TO origin V3-MASK TO mask
 25 VR@ 1 AND IF
  r2 32 INVERT AND VREG 2 + C! vy RGB-SCROLL YJK-ROW
  r2 32 OR VREG 2 + C! vy RGB-SCROLL 2048 + YJK-ROW r2 VREG 2 + C!
 ELSE vy RGB-SCROLL YJK-ROW THEN
 rgb left BACK-RGB RGB-FILL
 RGB-SCROLL rgb left 4 * + 512 left - 4 * origin 4 * mask 1+ 4 * SCROLL-COPY ;
: YJK-SPRITES { vy rgb -- }
 8 VR@ 2 AND IF EXIT THEN vy SPRITE-LINE2
 SPR2-ANY @ 0= IF EXIT THEN
 32 0 DO SPR2 I 8 * + @ IF
  I 8 * DUP 8 + SWAP DO SPR2 I + C@ ?DUP IF 15 AND CELLS V2-RGB + @
   DUP 32 LSHIFT OR rgb I 8 * + ! THEN LOOP
 THEN LOOP ;
: V3-LINE { y | row rgb vy mode -- }
 PICTURE y V2-OFFSET + 512 * + TO row
 RGB-PICTURE y V2-OFFSET + 2048 * + TO rgb
 y 23 VR@ + 255 AND TO vy V2-MODE TO mode
 7 VR@ 15 AND B-BACK ! 8 VR@ 32 AND B-TP !
 YJK? IF
  \ PICTURE remains an indexed diagnostic view; RGB-PICTURE is the displayed image.
  row 7 VR@ FILL-ROW
  1 VR@ 64 AND IF
   vy rgb YJK-SCROLL vy rgb YJK-SPRITES
  ELSE rgb 512 BACK-RGB RGB-FILL THEN
 ELSE
  mode 1 = mode 9 = OR IF y V2-LINE
  ELSE 1 VR@ 64 AND V3-SCROLL? AND IF
   vy row SCROLL-INDEX vy row V3-SPRITES
  ELSE y V2-LINE THEN THEN
  row rgb mode 28 = IF G7-RGB ELSE V2-RGB THEN RC-INDEX
 THEN
 \ MSK is an output mask, so it also hides sprite dots at the left edge.
 mode 1 <> mode 9 <> AND 25 VR@ 2 AND AND IF
  rgb 16 RGB-BACK BACK-CELL DUP row ! row 8 + !
 THEN ;

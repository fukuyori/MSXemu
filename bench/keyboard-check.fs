\ MIT copyright 2026 fukuyori. Physical keys -> stock C-BIOS character buffer.
\ Self-authored idle cartridge; no game ROM or previous state required.
INCLUDE src/player.fs
ALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX
CREATE K-ROM 32768 ALLOT
CREATE K-CODE
 $F3 C, $31 C, $00 C, $F0 C, \ DI / LD SP,F000
 $3E C, $A5 C, $32 C, $00 C, $C1 C, \ ready marker
 $FB C, $76 C, $C3 C, $1A C, $40 C, \ EI / HALT / JP HALT
CREATE K-BLACK 921600 ALLOT
CREATE K-PREV 256 ALLOT
CREATE K-FAKE 256 ALLOT
CREATE K-CHAR 1 ALLOT
CREATE K-HISTORY 12 CELLS ALLOT
VARIABLE K-LAST-SCAN VARIABLE K-COUNT VARIABLE K-TEST VARIABLE K-CHECKS
: K-G16@ DUP READ SWAP 1+ READ 8 LSHIFT OR ;
: K-G16! { value address -- }
 value 255 AND address WRITE value 8 RSHIFT address 1+ WRITE ;
: K-EMPTY 62456 K-G16@ 62458 K-G16! ;
: K-INIT
 K-BLACK 921600 ERASE
 K-ROM 32768 ERASE 65 K-ROM C! 66 K-ROM 1+ C!
 16 K-ROM 2 + C! 64 K-ROM 3 + C! K-CODE K-ROM 16 + 14 MOVE
 FALSE MAPPER-AUTO ! 0 MAPPER ! K-ROM 32768 CART!
 LOAD-CBIOS MSX-RESET 600 0 DO RUN-FRAME LOOP
 49408 READ 165 <> IF ." Keyboard cartridge did not start" CR -1 THROW THEN
 K-EMPTY 0 K-COUNT ! 0 K-LAST-SCAN ! K-PREV 256 ERASE
 K-HISTORY 12 CELLS ERASE ;
: K-NUMBER ( n -- a n ) 0 <# #S #> ;
: K-HEX ( n -- a n ) BASE @ >R HEX 0 <# # # #> R> BASE ! ;
: K-RECORD { byte -- }
 K-HISTORY CELL+ K-HISTORY 11 CELLS MOVE byte K-HISTORY 11 CELLS + !
 1 K-COUNT +! ." BIOS byte=0x" byte K-HEX TYPE
 byte 32 127 WITHIN IF ."  char=" byte EMIT THEN CR ;
: K-COLLECT { | get put byte -- }
 62458 K-G16@ TO get 62456 K-G16@ TO put
 get put <> IF
  \ One test key at a time. Consume the first byte, then empty the BIOS queue.
  \ Report a burst explicitly rather than silently claiming all bytes were read.
  get READ TO byte byte K-RECORD
  get 1+ put <> IF ." BIOS burst: extra bytes discarded; repeat one key at a time" CR THEN
  K-EMPTY
 THEN ;
: K-SCANS
 256 0 DO HOST-FOCUS IF I HOST-SCAN ELSE FALSE THEN
  DUP IF K-PREV I + C@ 0= IF I K-LAST-SCAN ! ." PC scan=" I . CR THEN THEN
  K-PREV I + C!
 LOOP ;
: K-DRAW
 K-BLACK 640 360 0 0 0 -1 GFX-RGB 255 255 255 COLOR
 S" Physical keyboard / stock C-BIOS" 12 10 TEXT
 REGION @ IF S" Region: jp" ELSE S" Region: international" THEN 12 34 TEXT
 S" PC last pressed scan (USB HID):" 12 62 TEXT
 K-LAST-SCAN @ K-NUMBER 360 62 TEXT
 S" BIOS output: hex code and printable ASCII (old -> new)" 12 92 TEXT
 12 0 DO
 K-HISTORY I CELLS + @ K-HEX I 50 * 12 + 122 TEXT
 K-HISTORY I CELLS + @ DUP 32 127 WITHIN IF K-CHAR C! K-CHAR 1
 ELSE DROP S" ." THEN I 50 * 12 + 145 TEXT
 LOOP
 S" Test one key at a time: A, [, =, `, Shift+2, Shift+=" 12 190 TEXT
 S" US expected: a [ = ` @ +" 12 218 TEXT
 S" JP expected: a @ ^ ] double-quote ~" 12 242 TEXT
 S" Scroll Lock sends KANA; C-BIOS does not translate kana." 12 278 TEXT
 S" Close the window to finish. Console prints the input log." 12 310 TEXT SHOW ;
: K-LOOP
 SCREEN DRAW-TO 640 360 GFX-INIT 1024 576 WINDOW-SIZE
 FIT-ASPECT WINDOW-FIT TRUE WINDOW-KEEP-OPEN TRUE HOST-OPENED !
 WINDOW-CLOSES CLOSE-COUNT ! REBASE
 0 PLAYER-FRAMES !
 BEGIN WINDOW-CLOSES CLOSE-COUNT @ =
 LIMIT-FRAMES @ IF PLAYER-FRAMES @ LIMIT-FRAMES @ < AND THEN WHILE
 BEGIN INKEY -1 <> WHILE REPEAT
 K-SCANS HOST-FOCUS IF KEYS-READ ELSE KEYROWS 16 255 FILL THEN
 RUN-FRAME K-COLLECT K-DRAW PACE 1 PLAYER-FRAMES +!
 REPEAT ;
: K-ASSERT 1 K-CHECKS +! 0= IF ." FAIL keyboard check " K-CHECKS @ . CR -1 THROW THEN ;
: K-FAKE-SCAN K-FAKE + C@ 0<> ;
: K-FRAMES 0 DO KEYS-READ RUN-FRAME LOOP ;
: K-TYPED { scan shifted expected -- }
 K-FAKE 256 ERASE 12 K-FRAMES K-EMPTY
 1 K-FAKE scan + C! shifted IF 1 K-FAKE 225 + C! THEN
 12 K-FRAMES
 62458 K-G16@ 62456 K-G16@ <> K-ASSERT
 62458 K-G16@ READ expected = K-ASSERT
 K-COLLECT K-HISTORY 11 CELLS + @ expected = K-ASSERT ;
: K-SELF-TEST
 ['] K-FAKE-SCAN IS HOST-SCAN
 3 0 DO I MACHINE ! 2 0 DO I REGION ! K-FAKE 256 ERASE K-INIT
 4 FALSE 97 K-TYPED
 47 FALSE REGION @ IF 64 ELSE 91 THEN K-TYPED
 46 FALSE REGION @ IF 94 ELSE 61 THEN K-TYPED
 53 FALSE REGION @ IF 93 ELSE 96 THEN K-TYPED
 31 TRUE REGION @ IF 34 ELSE 64 THEN K-TYPED
 46 TRUE REGION @ IF 126 ELSE 43 THEN K-TYPED
 K-COUNT @ 6 = K-ASSERT
 LOOP LOOP
 ." Keyboard checks: " K-CHECKS @ . ." PASS" CR ;
: K-HELP
 ." Usage: sigma bench/keyboard-check.fs [--region international|jp] [--machine msx1|msx2|msx2+]" CR
 ."        sigma bench/keyboard-check.fs --self-test" CR
 ." Optional --frames N: close after N displayed frames (UI smoke check)." CR
 ." Default: MSX2, international. No ROM/state arguments needed. Close window to quit." CR
 ." Shows physical USB HID scan and actual BIOS character bytes; console logs both." CR ;
: K-OPTION
 2DUP S" --frames" COMPARE 0= IF 2DROP ARG-NUMBER LIMIT-FRAMES ! EXIT THEN
 2DUP S" --region" COMPARE 0= IF 2DROP ARG-REGION EXIT THEN
 2DUP S" --machine" COMPARE 0= IF 2DROP ARG-MACHINE EXIT THEN
 2DUP S" --self-test" COMPARE 0= IF 2DROP TRUE K-TEST ! EXIT THEN
 S" --help" COMPARE 0= IF TRUE HELP-ONLY ! ELSE BAD-OPTION THROW THEN ;
: K-MAIN
 1 MACHINE ! BEGIN NEXT-ARG DUP WHILE K-OPTION REPEAT 2DROP
 HELP-ONLY @ IF K-HELP EXIT THEN
 K-TEST @ IF K-SELF-TEST EXIT THEN
 K-INIT ." Keyboard check region=" REGION @ . ." machine=" MACHINE @ . CR
 ['] K-LOOP CATCH >R CLEANUP R> THROW
 ." BIOS characters observed: " K-COUNT @ . CR ;
K-MAIN .S BYE

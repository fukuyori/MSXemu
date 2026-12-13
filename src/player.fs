INCLUDE src/msx.fs
REQUIRE-GRAPHICS REQUIRE-AUDIO REQUIRE-EXTENSION
ALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
BASE @ DECIMAL
TRUE MAPPER-AUTO !
INCLUDE src/input.fs
CREATE PALETTE
 $000000 , $000000 , $21C842 , $5EDC78 , $5455ED , $7D76FC , $D4524D , $42EBF5 ,
 $FC5554 , $FF7978 , $D4C154 , $E6CE80 , $21B03B , $C95BBA , $CCCCCC , $FFFFFF ,
\ GFX-INDEXED reads all 256 palette cells, even when pixels use only 0..15.
240 CELLS ALLOT PALETTE 16 CELLS + 240 CELLS ERASE
VARIABLE HEADLESS VARIABLE MUTED VARIABLE LIMIT-FRAMES VARIABLE BASIC-ONLY VARIABLE HELP-ONLY
VARIABLE STOPPED VARIABLE HOST-OPENED VARIABLE CLOSE-COUNT VARIABLE START-US VARIABLE START-CYCLE
VARIABLE PCM-HANDLE VARIABLE AUDIO-GAPS VARIABLE AUDIO-LOST VARIABLE LAST-QUEUED
VARIABLE AUDIO-MIN VARIABLE AUDIO-MAX VARIABLE PAINT-FAILED
VARIABLE PLAYER-FRAMES VARIABLE LATE-FRAMES VARIABLE SAVE-ON-EXIT
CREATE SAVE-EXIT-PATH 1024 ALLOT VARIABLE SAVE-EXIT-PATH#
CREATE SILENCE 9600 ALLOT SILENCE 9600 ERASE
: NOTICE { a n -- } ." MSX: " a n TYPE CR UTIME DROP 2000000 + NOTICE-UNTIL ! ;
\ MSX2/MSX2+: the 512x212 picture is shown line-doubled in a 4:3 576x432 canvas,
\ centred on the backdrop colour (GFX-INDEXED does not scale).
CREATE SHOWBUF 248832 ALLOT
CREATE SHOWRGB 995328 ALLOT
: COMPOSE2 ( -- )
 BACK-CELL SHOWBUF 31104 0 DO 2DUP I CELLS + ! LOOP 2DROP
 212 0 DO PICTURE I 512 * + SHOWBUF I 2* 4 + 576 * + 32 + 2DUP 512 MOVE 576 + 512 MOVE LOOP ;
: COMPOSE3 ( -- )
 SHOWRGB 248832 RGB-BACK
 212 0 DO RGB-PICTURE I 2048 * + SHOWRGB I 2* 4 + 2304 * + 128 +
  2DUP 2048 MOVE 2304 + 2048 MOVE LOOP ;
: HOST-SHOW ( -- )
 MACHINE @ IF COMPOSE3 SHOWRGB 576 432 0 0 0 -1 GFX-RGB
 ELSE PICTURE 256 192 PALETTE 0 0 -1 GFX-INDEXED THEN
 UTIME DROP NOTICE-UNTIL @ < IF
  255 255 255 COLOR
  BUTTONS-SWAPPED @ IF S" Buttons: 1 <-> 2" ELSE S" Buttons: 1 -> 1, 2 -> 2" THEN 4 4 TEXT
 THEN SHOW ;
: HOST-OPEN ( -- )
 SCREEN DRAW-TO MACHINE @ IF 576 432 ELSE 256 192 THEN GFX-INIT 1024 768 WINDOW-SIZE
 FIT-ASPECT WINDOW-FIT FALSE WINDOW-SMOOTH TRUE WINDOW-KEEP-OPEN
 TRUE HOST-OPENED ! HOST-SHOW WINDOW-CLOSES CLOSE-COUNT ! ;
: SOUND-CLOSE ( -- ) PCM-HANDLE @ ?DUP IF PCM-CLOSE DROP 0 PCM-HANDLE ! THEN ;
DEFER HOST-PCM-OPEN ( rate channels capacity -- handle ior )
' PCM-OPEN IS HOST-PCM-OPEN
: SOUND-RESUME ( -- )
 SOUND-CLOSE MUTED @ HEADLESS @ OR IF EXIT THEN
 48000 1 8192 HOST-PCM-OPEN THROW PCM-HANDLE !
 \ Startup/resume headroom: MSX1 50 ms, MSX2 66.7 ms, MSX2+ 100 ms.
 \ MSX2+ includes FM clocks even before the first note is written.
 SILENCE MACHINE @ 2 = IF 4800 ELSE MACHINE @ IF 3200 ELSE 2400 THEN THEN
 PCM-HANDLE @ PCM-WRITE THROW DROP ;
: SOUND-OPEN ( -- )
 SOUND-RESUME PCM-HANDLE @ IF
  0 AUDIO-GAPS ! 0 AUDIO-LOST ! 8192 AUDIO-MIN ! 0 AUDIO-MAX ! THEN ;
: REBASE ( -- ) UTIME DROP START-US ! CYCLES @ START-CYCLE ! ;
: SOUND-SEND ( -- )
 PCM-HANDLE @ 0= IF EXIT THEN
 PCM-HANDLE @ PCM-QUEUED THROW DUP LAST-QUEUED !
 DUP AUDIO-MIN @ MIN AUDIO-MIN ! DUP AUDIO-MAX @ MAX AUDIO-MAX !
 0= IF 1 AUDIO-GAPS +!
  ." AUDIO-EMPTY frame=" PLAYER-FRAMES @ . ." host-us=" UTIME DROP . CR
  SILENCE 1600 PCM-HANDLE @ PCM-WRITE THROW DROP THEN
 PCM PCM# @ PCM-HANDLE @ PCM-WRITE THROW PCM# @ SWAP - AUDIO-LOST +! ;
: PACE { | late -- }
 BEGIN UTIME DROP START-US @ - CYCLES @ START-CYCLE @ - 1000000 CPU-HZ */ - TO late
  late -1000000 < IF REBASE 0 TO late THEN
  late -1000 < WHILE 1 MS REPEAT
 late 100000 > IF 1 LATE-FRAMES +!
  ." PACE-REBASE frame=" PLAYER-FRAMES @ . ." late-us=" late . CR REBASE THEN ;
\ State I/O is synchronous: stop PCM intentionally instead of starving a live
\ stream, then resume the emulation clock after success or a caught I/O error.
DEFER PLAYER-SAVE ( a n -- ) ' MSX-SAVE IS PLAYER-SAVE
DEFER PLAYER-LOAD ( a n -- ) ' MSX-LOAD IS PLAYER-LOAD
: STATE-PAUSE { operation | code started -- code }
 SOUND-CLOSE UTIME DROP TO started
 STATE-PATH STATE-PATH# @ operation CATCH TO code code IF 2DROP THEN
 SOUND-RESUME REBASE
 ." STATE-PAUSE us=" UTIME DROP started - . ." error=" code . CR code ;
: REQUESTS { | code -- }
 REQUEST-RESET @ IF SOUND-CLOSE MSX-RESET SOUND-RESUME REBASE THEN
 REQUEST-SAVE @ IF ['] PLAYER-SAVE STATE-PAUSE TO code
  code IF ." MSX: save failed, error " code . CR ELSE ." MSX: saved " STATE-PATH STATE-PATH# @ TYPE CR THEN THEN
 REQUEST-LOAD @ IF ['] PLAYER-LOAD STATE-PAUSE TO code
  code IF ." MSX: restore failed, error " code . CR ELSE ." MSX: state restored" CR THEN THEN ;
: PLAY-LOOP ( -- )
 \ The first GAMEPAD-POLL can initialize the host backend for hundreds of ms.
 \ Finish it before opening PCM and starting the emulation's real-time clock.
 HEADLESS @ 0= IF HOST-OPEN HOST-PAD-POLL DROP SOUND-OPEN THEN REBASE
 BEGIN STOPPED @ 0= WHILE
  HEADLESS @ 0= IF
   BEGIN INKEY -1 <> WHILE REPEAT
   INPUT-POLL REQUESTS WINDOW-CLOSES CLOSE-COUNT @ <> IF TRUE STOPPED ! THEN
  THEN
  STOPPED @ 0= IF
   RUN-FRAME 1 PLAYER-FRAMES +!
   HEADLESS @ 0= IF SOUND-SEND HOST-SHOW PACE THEN
   LIMIT-FRAMES @ IF PLAYER-FRAMES @ LIMIT-FRAMES @ >= IF TRUE STOPPED ! THEN THEN
  THEN
 REPEAT
 HEADLESS @ 0= IF 2000 WINDOW-PAINT-WAIT 0= PAINT-FAILED ! THEN
 SAVE-EXIT-PATH# @ IF SAVE-EXIT-PATH SAVE-EXIT-PATH# @ MSX-SAVE THEN ;
: CLEANUP ( -- ) SOUND-CLOSE HOST-OPENED @ IF FALSE WINDOW-KEEP-OPEN WINDOW-CLOSE FALSE HOST-OPENED ! THEN ;
: USAGE ( -- )
 ." Sigma MSX1 0.2.0 - MSX1 NTSC; MSX2/MSX2+ NTSC/PAL (R#9), US PC keyboard" CR
 ." Usage: sigma play.fs [--machine TYPE] [--bios FILE] [--cart FILE] [options]" CR
 ." --machine TYPE    msx1 (default: 64 KiB RAM), msx2 or msx2+ (512 KiB mapper RAM)" CR
 ." MSX2+ audio: PSG + YM2413 MSX-MUSIC, mixed at 48 kHz mono." CR
 ." Snapshots: MSX1=SIGMSX01, MSX2=SIGMSX02, MSX2+=SIGMSX03." CR
 ." Old MSX2+ SIGMSX02 loads with FM reset; older emulators cannot read SIGMSX03." CR
 ." --region TYPE     international (default) or jp; selects bundled C-BIOS 0.33" CR
 ." --bios FILE       MSX1 only: external 32 KiB main ROM" CR
 ." --basic           start without a cartridge; original BASIC BIOS needed" CR
 ." --mapper TYPE     auto (default), normal, ascii8, ascii16, konami (no SCC)" CR
 ." ROM limits: normal 32 KiB; ascii8/konami 2 MiB; ascii16 4 MiB (power-of-two sizes)." CR
 ." Auto uses ROM instructions, including inside ZIPs; uncertain/unsupported types stop." CR
 ." --state FILE      quick save/load path (default: LOCALAPPDATA/SigmaMSX1/states)" CR
 ." --load-state FILE restore at startup; also quick path unless --state is given" CR
 ." --swap-buttons    swap both gamepads' buttons 1 and 2" CR
 ." --mute            disable audio output" CR
 ." --headless        no window or audio (requires --frames)" CR
 ." --frames N        stop after N frames; diagnostic/benchmark mode" CR
 ." --save-on-exit FILE save a snapshot after the final frame" CR
 ." --help            show this help" CR
 ." F11 save, F12 restore, Ctrl+F11 reset, Ctrl+F12 swap buttons." CR
 ." Quick save/restore pauses emulation and audio until synchronous I/O finishes." CR
 ." Left Ctrl=CTRL, right Ctrl=GRAPH, Scroll Lock=CODE/KANA, Pause=STOP, End=SELECT." CR
 ." US PC key positions stay the same in jp; punctuation follows the Japanese BIOS." CR
 ." F1-F5 go to MSX; F6-F10 produce Shift+F1-F5. Close window to quit." CR
 ." Window: 1024x768 initially, 4:3 aspect, sharp scaling and black margins." CR ;
: ARG-PATH { target count -- }
 NEXT-ARG DUP 1 1001 WITHIN 0= IF 2DROP BAD-OPTION THROW THEN DUP count ! target SWAP MOVE ;
: ARG-NUMBER ( -- n ) NEXT-ARG 0 0 2SWAP >NUMBER DUP IF 2DROP 2DROP BAD-OPTION THROW THEN
 2DROP DUP IF 2DROP BAD-OPTION THROW THEN DROP DUP 1 2147483647 WITHIN 0= IF BAD-OPTION THROW THEN ;
: ARG-MAPPER ( -- )
 NEXT-ARG 2DUP S" auto" COMPARE 0= IF 2DROP TRUE MAPPER-AUTO ! EXIT THEN
 FALSE MAPPER-AUTO !
 2DUP S" normal" COMPARE 0= IF 2DROP 0 MAPPER ! EXIT THEN
 2DUP S" ascii8" COMPARE 0= IF 2DROP 1 MAPPER ! EXIT THEN
 2DUP S" ascii16" COMPARE 0= IF 2DROP 2 MAPPER ! EXIT THEN
 S" konami" COMPARE 0= IF 3 MAPPER ! ELSE BAD-OPTION THROW THEN ;
: ARG-MACHINE ( -- )
 NEXT-ARG 2DUP S" msx1" COMPARE 0= IF 2DROP 0 MACHINE ! EXIT THEN
 2DUP S" msx2" COMPARE 0= IF 2DROP 1 MACHINE ! EXIT THEN
 S" msx2+" COMPARE 0= IF 2 MACHINE ! ELSE BAD-OPTION THROW THEN ;
: ARG-REGION ( -- )
 NEXT-ARG 2DUP S" international" COMPARE 0= IF 2DROP 0 REGION ! EXIT THEN
 S" jp" COMPARE 0= IF 1 REGION ! ELSE BAD-OPTION THROW THEN ;
: OPTION ( a n -- )
 2DUP S" --help" COMPARE 0= IF 2DROP TRUE HELP-ONLY ! EXIT THEN
 2DUP S" --bios" COMPARE 0= IF 2DROP BIOS-PATH BIOS-PATH# ARG-PATH EXIT THEN
 2DUP S" --cart" COMPARE 0= IF 2DROP CART-PATH CART-PATH# ARG-PATH EXIT THEN
 2DUP S" --state" COMPARE 0= IF 2DROP STATE-PATH STATE-PATH# ARG-PATH TRUE STATE-EXPLICIT ! EXIT THEN
 2DUP S" --load-state" COMPARE 0= IF 2DROP LOAD-PATH LOAD-PATH# ARG-PATH EXIT THEN
 2DUP S" --save-on-exit" COMPARE 0= IF 2DROP SAVE-EXIT-PATH SAVE-EXIT-PATH# ARG-PATH EXIT THEN
 2DUP S" --mapper" COMPARE 0= IF 2DROP ARG-MAPPER EXIT THEN
 2DUP S" --machine" COMPARE 0= IF 2DROP ARG-MACHINE EXIT THEN
 2DUP S" --region" COMPARE 0= IF 2DROP ARG-REGION EXIT THEN
 2DUP S" --swap-buttons" COMPARE 0= IF 2DROP TRUE BUTTONS-SWAPPED ! EXIT THEN
 2DUP S" --basic" COMPARE 0= IF 2DROP TRUE BASIC-ONLY ! EXIT THEN
 2DUP S" --headless" COMPARE 0= IF 2DROP TRUE HEADLESS ! TRUE MUTED ! EXIT THEN
 2DUP S" --mute" COMPARE 0= IF 2DROP TRUE MUTED ! EXIT THEN
 2DUP S" --frames" COMPARE 0= IF 2DROP ARG-NUMBER LIMIT-FRAMES ! EXIT THEN
 ." Unknown option: " TYPE CR BAD-OPTION THROW ;
: CONFIGURE ( -- )
 HEADLESS @ LIMIT-FRAMES @ 0= AND IF BAD-OPTION THROW THEN
 BASIC-ONLY @ CART-PATH# @ 0<> AND IF BAD-OPTION THROW THEN
 BIOS-PATH# @ 0<> REGION @ AND IF ." --region jp selects bundled firmware and cannot be combined with --bios" CR BAD-OPTION THROW THEN
 MACHINE @ BIOS-PATH# @ 0<> AND IF ." --bios is MSX1 only; MSX2/MSX2+ use bundled C-BIOS" CR BAD-OPTION THROW THEN
 BIOS-PATH# @ IF BIOS-PATH BIOS-PATH# @ LOAD-BIOS ELSE
  BASIC-ONLY @ IF ." --basic requires --bios with an original BASIC ROM" CR BAD-OPTION THROW THEN LOAD-CBIOS THEN
 CART-PATH# @ IF CART-PATH CART-PATH# @ LOAD-CART THEN
 MSX-RESET
 LOAD-PATH# @ STATE-EXPLICIT @ 0= AND IF LOAD-PATH LOAD-PATH# @ STATE-NAME! THEN STATE-DEFAULT
 LOAD-PATH# @ IF LOAD-PATH LOAD-PATH# @ MSX-LOAD THEN ;
: MAIN { | code cleanup-code -- }
 BEGIN NEXT-ARG DUP WHILE OPTION REPEAT 2DROP
 HELP-ONLY @ IF USAGE EXIT THEN CONFIGURE
 ['] PLAY-LOOP CATCH TO code ['] CLEANUP CATCH TO cleanup-code
 code IF code THROW THEN cleanup-code THROW
 ." Frames: " PLAYER-FRAMES @ . ." CPU cycles: " CYCLES @ .
 ." Audio gaps/lost: " AUDIO-GAPS @ . AUDIO-LOST @ . ." Late frames: " LATE-FRAMES @ . CR
 ." Audio queued min/max: " AUDIO-MIN @ . AUDIO-MAX @ . ." Paint wait failed: " PAINT-FAILED @ . CR ;
: ERROR-TEXT ( code -- )
 CASE BAD-ROM OF ." Invalid or unsupported ROM/ZIP (check size and --mapper)." ENDOF
 AMBIGUOUS-MAPPER OF ." Mapper auto-detection is uncertain. Specify --mapper ascii8, ascii16, or konami." ENDOF
 UNSUPPORTED-MAPPER OF ." Mapper appears to be Konami SCC, which is not supported. Verify the ROM's mapper." ENDOF
 BAD-OPTION OF ." Invalid option or missing argument; use --help." ENDOF
 BAD-STATE OF ." Invalid state, different ROM/configuration, or unsafe output path." ENDOF
 DUP ." File/device error " . ENDCASE CR ;
: START ( -- ) ['] MAIN CATCH ?DUP IF DUP ERROR-TEXT THROW THEN ;
BASE ! PREVIOUS PREVIOUS PREVIOUS PREVIOUS PREVIOUS DEFINITIONS

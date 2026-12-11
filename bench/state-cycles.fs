\ Real-time quick-state stress: F11 at 30 and F12 at 60 in each 120-frame cycle.
\ MIT copyright 2026 fukuyori. Logical scans only; normal player loop and I/O.
INCLUDE src/player.fs
ALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
36001 CONSTANT CYCLE-ROWS
9 CONSTANT CYCLE-COLS
CREATE CYCLE-DATA CYCLE-ROWS CYCLE-COLS * CELLS ALLOT
VARIABLE CYCLE-COUNT VARIABLE CYCLE-LAST -1 CYCLE-LAST !
VARIABLE CYCLE-SAVES VARIABLE CYCLE-LOADS
: CYCLE-SCAN { scan | frame -- flag }
 PLAYER-FRAMES @ 120 MOD TO frame
 scan 44 = scan 68 = frame 30 = AND OR scan 69 = frame 60 = AND OR ;
: CYCLE-SAVE MSX-SAVE 1 CYCLE-SAVES +! ;
: CYCLE-LOAD MSX-LOAD 1 CYCLE-LOADS +! ;
: CYCLE-CAPTURE { | entry queued -- }
 PLAYER-FRAMES @ CYCLE-LAST @ = IF EXIT THEN
 CYCLE-COUNT @ CYCLE-ROWS >= IF -1 THROW THEN
 PLAYER-FRAMES @ CYCLE-LAST !
 CYCLE-DATA CYCLE-COUNT @ CYCLE-COLS * CELLS + TO entry
 PCM-HANDLE @ IF PCM-HANDLE @ PCM-QUEUED THROW ELSE -1 THEN TO queued
 PLAYER-FRAMES @ entry ! VFRAMES @ entry CELL+ ! CYCLES @ entry 2 CELLS + !
 AUDIO-GAPS @ entry 3 CELLS + ! AUDIO-LOST @ entry 4 CELLS + !
 LATE-FRAMES @ entry 5 CELLS + ! LAST-QUEUED @ entry 6 CELLS + !
 queued entry 7 CELLS + ! UTIME DROP entry 8 CELLS + ! 1 CYCLE-COUNT +! ;
: CYCLE-FOCUS CYCLE-CAPTURE TRUE ;
: CYCLE-NO-PADS 0 ;
: CYCLE-DUMP
 ." frame guest-frame cycles gaps lost late prior-queued queued host-us" CR
 CYCLE-COUNT @ 0 DO CYCLE-DATA I CYCLE-COLS * CELLS +
  CYCLE-COLS 0 DO DUP I CELLS + @ . LOOP DROP CR LOOP ;
: CYCLE-MAIN { | code cleanup-code -- }
 3600 LIMIT-FRAMES !
 BEGIN NEXT-ARG DUP WHILE OPTION REPEAT 2DROP
 HELP-ONLY @ IF
  ." State cycles: logical Space held; F11/F12 at frames 30/60 in every 120 frames." CR
  ." --state FILE and --save-on-exit FILE required. Normal player options apply." CR
  ." --frames defaults to 3600; must be a multiple of 120, from 120 to 36000." CR
  ." --headless runs the same logical input/requests without window/audio/pacing." CR
  ." Native runs require audio; --mute is rejected without --headless." CR
  USAGE EXIT THEN
 LIMIT-FRAMES @ DUP 120 < SWAP 36000 > OR LIMIT-FRAMES @ 120 MOD OR
 MUTED @ HEADLESS @ 0= AND OR STATE-EXPLICIT @ 0= OR SAVE-EXIT-PATH# @ 0= OR IF BAD-OPTION THROW THEN
 CONFIGURE
 ['] CYCLE-SCAN IS HOST-SCAN ['] CYCLE-FOCUS IS HOST-FOCUS
 ['] CYCLE-NO-PADS IS HOST-PAD-POLL
 ['] CYCLE-SAVE IS PLAYER-SAVE ['] CYCLE-LOAD IS PLAYER-LOAD
 HEADLESS @ IF
  LIMIT-FRAMES @ 0 DO INPUT-POLL REQUESTS RUN-FRAME 1 PLAYER-FRAMES +! LOOP
  SAVE-EXIT-PATH SAVE-EXIT-PATH# @ MSX-SAVE
 ELSE
  ['] PLAY-LOOP CATCH TO code
 THEN
 CYCLE-CAPTURE
 ['] CLEANUP CATCH TO cleanup-code CYCLE-DUMP
 ." State cycles frames=" PLAYER-FRAMES @ . ." saves=" CYCLE-SAVES @ .
 ." loads=" CYCLE-LOADS @ . ." gaps=" AUDIO-GAPS @ . ." lost=" AUDIO-LOST @ .
 ." late=" LATE-FRAMES @ . ." paint=" PAINT-FAILED @ . CR
 code THROW cleanup-code THROW ;
CYCLE-MAIN .S BYE

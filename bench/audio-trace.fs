\ Trace the production PLAY-LOOP without changing PCM generation or pacing.
\ MIT copyright 2026 fukuyori. Output is whitespace-separated, after playback.
INCLUDE src/player.fs
ALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
18001 CONSTANT TRACE-ROWS
14 CONSTANT TRACE-COLS
CREATE TRACE-DATA TRACE-ROWS TRACE-COLS * CELLS ALLOT
VARIABLE TRACE-COUNT VARIABLE TRACE-TOTAL VARIABLE TRACE-LAST -1 TRACE-LAST !
VARIABLE TRACE-CLOCK VARIABLE CLOCK-READY
CREATE CLOCK-ZEROES 48 ALLOT CLOCK-ZEROES 48 ERASE
: START-CLOCK
 TRACE-CLOCK @ CLOCK-READY @ 0= AND IF
  CLOCK-ZEROES 48 48000 63 SAMPLE 0 48 63 LOOP-SAMPLE 63 SFX
  TRUE CLOCK-READY !
 THEN ;
: TRACE-CAPTURE { | entry queued -- }
 PLAYER-FRAMES @ TRACE-LAST @ = IF EXIT THEN
 TRACE-COUNT @ TRACE-ROWS >= IF EXIT THEN
 PLAYER-FRAMES @ TRACE-LAST !
 TRACE-DATA TRACE-COUNT @ TRACE-COLS * CELLS + TO entry
 PCM-HANDLE @ IF PCM-HANDLE @ PCM-QUEUED THROW ELSE 0 THEN TO queued
 PCM# @ TRACE-TOTAL +!
 PLAYER-FRAMES @ entry ! UTIME DROP entry CELL+ !
 CYCLES @ entry 2 CELLS + ! SAMPLE-AT @ entry 3 CELLS + !
 PCM# @ entry 4 CELLS + ! TRACE-TOTAL @ entry 5 CELLS + !
 AUDIO-LOST @ entry 6 CELLS + ! AUDIO-GAPS @ entry 7 CELLS + !
 queued entry 8 CELLS + ! LAST-QUEUED @ entry 9 CELLS + !
 LATE-FRAMES @ entry 10 CELLS + ! CPUTIME D+ DROP entry 11 CELLS + !
 AUDIO? entry 12 CELLS + !
 TRACE-CLOCK @ IF 9 VOICE-ENDS ELSE -1 THEN entry 13 CELLS + !
 1 TRACE-COUNT +! ;
: TRACE-FOCUS START-CLOCK WINDOW-FOCUSED? >R TRACE-CAPTURE R> ;
: TRACE-DUMP
 ." frame host-us cycles sample-at pcm total-pcm lost gaps queued prior-queued late cpu-us device engine-ms" CR
 TRACE-COUNT @ 0 DO TRACE-DATA I TRACE-COLS * CELLS +
  TRACE-COLS 0 DO DUP I CELLS + @ . LOOP DROP CR LOOP ;
: TRACE-MAIN { | code cleanup-code -- }
 600 LIMIT-FRAMES !
 BEGIN NEXT-ARG DUP WHILE
  2DUP S" --engine-clock" COMPARE 0= IF 2DROP TRUE TRACE-CLOCK ! ELSE OPTION THEN
 REPEAT 2DROP
 HELP-ONLY @ IF
  ." Audio trace: normal player options; native audio required (no --headless/--mute)." CR
  ." Default 600 frames; maximum 18000. Writes data to stdout after playback." CR
  ." --engine-clock adds an all-zero sample loop on host voice 9 to measure engine progress." CR
  USAGE EXIT THEN
 HEADLESS @ MUTED @ OR LIMIT-FRAMES @ 18000 > OR IF BAD-OPTION THROW THEN
 CONFIGURE ['] TRACE-FOCUS IS HOST-FOCUS
 ['] PLAY-LOOP CATCH TO code TRACE-CAPTURE
 TRACE-CLOCK @ IF 0 0 0 9 VOICE-HOLD THEN
 ['] CLEANUP CATCH TO cleanup-code TRACE-DUMP
 ." Trace frames=" PLAYER-FRAMES @ . ." total-pcm=" TRACE-TOTAL @ .
 ." gaps=" AUDIO-GAPS @ . ." lost=" AUDIO-LOST @ . ." late=" LATE-FRAMES @ .
 ." paint=" PAINT-FAILED @ . CR
 code IF code THROW THEN cleanup-code THROW ;
TRACE-MAIN .S BYE

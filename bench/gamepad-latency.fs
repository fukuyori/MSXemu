\ Isolate installed Sigma GAMEPAD-POLL latency; no MSX CPU, video or audio.
\ MIT copyright 2026 fukuyori. Run: sigma bench/gamepad-latency.fs
REQUIRE-GRAPHICS REQUIRE-EXTENSION
ALSO GRAPHICS ALSO EXTENSION
: CPU-US ( -- n ) CPUTIME D+ DROP ;
: PROBE { | wall cpu elapsed count first later slow -- }
 1000 0 DO
  UTIME DROP TO wall CPU-US TO cpu GAMEPAD-POLL TO count
  UTIME DROP wall - TO elapsed
  elapsed 20000 > IF
   ." GAMEPAD-POLL sample=" I . ." pads=" count .
   ." wall-us=" elapsed . ." cpu-us=" CPU-US cpu - . CR
  THEN
  I 0= IF elapsed TO first ELSE elapsed later MAX TO later THEN
  elapsed 100000 > IF slow 1+ TO slow THEN
  1 MS
 LOOP ." Samples: 1000 First-us: " first . ." Later-max-us: " later .
 ." Polls-over-100ms: " slow . CR ;
PROBE .S BYE

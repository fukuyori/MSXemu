\ Controlled zero-PCM saturation; no MSX or graphics.
\ MIT copyright 2026 fukuyori. Not a reproduction of the historical loss.
REQUIRE-AUDIO ALSO AUDIO DEFINITIONS
6000 CONSTANT BP-ROWS
CREATE BP-ZERO 16384 ALLOT BP-ZERO 16384 ERASE
CREATE BP-DATA BP-ROWS 8 * CELLS ALLOT
VARIABLE BP-HANDLE VARIABLE BP-COUNT VARIABLE BP-START
VARIABLE BP-ACCEPTED VARIABLE BP-UNIQUE VARIABLE BP-PEAK
: BP-ASSERT 0= IF -1 THROW THEN ;
: BP-WRITE { address count mode remaining | before written after row -- written }
 BP-HANDLE @ PCM-QUEUED THROW TO before
 address count BP-HANDLE @ PCM-WRITE THROW TO written
 BP-HANDLE @ PCM-QUEUED THROW TO after
 written 0>= written count <= AND BP-ASSERT
 before 0>= before 8192 <= AND after 0>= AND after 8192 <= AND BP-ASSERT
 before after MAX BP-PEAK @ MAX BP-PEAK !
 BP-COUNT @ BP-ROWS < BP-ASSERT
 BP-DATA BP-COUNT @ 8 * CELLS + TO row
 mode row ! count row CELL+ ! written row 2 CELLS + !
 before row 3 CELLS + ! after row 4 CELLS + !
 UTIME DROP BP-START @ - row 5 CELLS + !
 remaining row 6 CELLS + ! BP-COUNT @ row 7 CELLS + !
 1 BP-COUNT +! written BP-ACCEPTED +! written ;
: BP-PHASE { mode | remaining offset elapsed -- }
 48000 1 8192 PCM-OPEN THROW BP-HANDLE !
 BP-ZERO 2400 BP-HANDLE @ PCM-WRITE THROW 2400 = BP-ASSERT
 0 BP-COUNT ! 0 BP-ACCEPTED ! 0 BP-UNIQUE ! 0 BP-PEAK !
 UTIME DROP BP-START !
 100 0 DO
  801 BP-UNIQUE +!
  mode IF
   801 TO remaining 0 TO offset
   BEGIN remaining WHILE
    UTIME DROP BP-START @ - 5000000 < BP-ASSERT
    BP-ZERO offset 2* + remaining mode remaining BP-WRITE
    DUP offset + TO offset remaining SWAP - TO remaining
    remaining IF 1 MS THEN
   REPEAT
  ELSE BP-ZERO 801 mode 801 BP-WRITE DROP THEN
 LOOP
 UTIME DROP BP-START @ - TO elapsed
 BP-HANDLE @ 0 BP-HANDLE ! PCM-CLOSE THROW
 ." MODE=" mode . ." unique=" BP-UNIQUE @ . ." accepted=" BP-ACCEPTED @ .
 ." unwritten=" BP-UNIQUE @ BP-ACCEPTED @ - .
 ." attempts=" BP-COUNT @ . ." peak=" BP-PEAK @ . ." elapsed-us=" elapsed . CR
 ." mode requested accepted queue-before queue-after elapsed-us remaining attempt" CR
 BP-COUNT @ 0 DO BP-DATA I 8 * CELLS +
  8 0 DO DUP I CELLS + @ . LOOP DROP CR LOOP ;
: BP-MAIN
 ." Controlled PCM saturation only; not the historical Relics reproduction." CR
 0 BP-PHASE 1 BP-PHASE ;
: BP-RUN
 ['] BP-MAIN CATCH DUP IF BP-HANDLE @ ?DUP IF
  0 BP-HANDLE ! PCM-CLOSE DROP THEN THEN THROW ;
BP-RUN
.S BYE

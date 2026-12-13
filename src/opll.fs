\ YM2413 synthesis core; not connected to guest I/O until R24.
\ Adapted from emu2413 cfcf0386c8bc1eba283cd032c5e27e75ee10d94d.
\ Copyright 2001-2019, 2026 Mitsutaka Okazaki, MIT (licenses/emu2413.txt).
\ Forth adaptation Copyright 2026 fukuyori, MIT. No host C runtime dependency.
INCLUDE src/opll-tables.fs
1024 CELLS CONSTANT OPLL-STATE#
CREATE OPLL-STATE OPLL-STATE# ALLOT
OPLL-STATE CONSTANT OPLL-EG-COUNT
OPLL-STATE CELL+ CONSTANT OPLL-PM-PHASE
OPLL-STATE 2 CELLS + CONSTANT OPLL-AM-PHASE
OPLL-STATE 3 CELLS + CONSTANT OPLL-NOISE
OPLL-STATE 4 CELLS + CONSTANT OPLL-SHORT
OPLL-STATE 5 CELLS + CONSTANT OPLL-RHYTHM
OPLL-STATE 6 CELLS + CONSTANT OPLL-TEST
OPLL-STATE 7 CELLS + CONSTANT OPLL-AM
OPLL-STATE 16 CELLS + CONSTANT OPLL-REGS
OPLL-STATE 32 CELLS + CONSTANT OPLL-OUT
\ Slot fields 0..19: phase, phase out, EG, state, rate hi/lo, shift,
\ TLL, RKS, key, sustain, type, keep phase, output 0/1, dirty, Fnum,
\ block, volume, patch number. Fields 20..32: AM PM EG KR ML KL TL FB WS AR DR SL RR.
: OSLOT ( n -- addr ) 48 * 128 + CELLS OPLL-STATE + ;
\ Compile private field accesses into callers; no runtime helper-call chain.
: OS@ POSTPONE CELLS POSTPONE + POSTPONE @ ; IMMEDIATE COMPILE-ONLY
: OS! POSTPONE CELLS POSTPONE + POSTPONE ! ; IMMEDIATE COMPILE-ONLY
: OP@ 20 POSTPONE LITERAL POSTPONE + POSTPONE OS@ ; IMMEDIATE COMPILE-ONLY
: OP! 20 POSTPONE LITERAL POSTPONE + POSTPONE OS! ; IMMEDIATE COMPILE-ONLY
: OPLL-R@ ( reg -- byte ) OPLL-REGS + C@ ;
: OPLL-PATCH { s p carrier | b -- }
 p carrier + C@ TO b
 b 7 RSHIFT s 0 OP! b 6 RSHIFT 1 AND s 1 OP!
 b 5 RSHIFT 1 AND s 2 OP! b 4 RSHIFT 1 AND s 3 OP! b 15 AND s 4 OP!
 p carrier 2 + + C@ 6 RSHIFT s 5 OP!
 carrier IF 0 ELSE p 2 + C@ 63 AND THEN s 6 OP!
 carrier IF 0 ELSE p 3 + C@ 7 AND THEN s 7 OP!
 p 3 + C@ carrier 3 + RSHIFT 1 AND s 8 OP!
 p 4 + carrier + C@ DUP 4 RSHIFT s 9 OP! 15 AND s 10 OP!
 p 6 + carrier + C@ DUP 4 RSHIFT s 11 OP! 15 AND s 12 OP! ;
: OPLL-CONFIG-SLOT { n | s ch carrier type patch fn blk volume -- }
 n OSLOT TO s n 2/ TO ch n 1 AND TO carrier carrier TO type
 OPLL-RHYTHM @ n 14 >= AND IF 3 TO type THEN
 type s 11 OS! n 14 = n 17 = OR OPLL-RHYTHM @ AND 0<> ABS s 12 OS!
 ch 48 + OPLL-R@ 4 RSHIFT TO patch
 OPLL-RHYTHM @ ch 6 >= AND IF ch 10 + TO patch THEN patch s 19 OS!
 s patch IF OPLL-PRESETS patch 8 * + ELSE OPLL-REGS THEN carrier OPLL-PATCH
 ch 16 + OPLL-R@ ch 32 + OPLL-R@ 1 AND 8 LSHIFT OR TO fn
 ch 32 + OPLL-R@ 1 RSHIFT 7 AND TO blk
 fn s 16 OS! blk s 17 OS!
 ch 48 + OPLL-R@ 15 AND 4 * TO volume
 OPLL-RHYTHM @ n 14 = n 16 = OR AND IF ch 48 + OPLL-R@ 4 RSHIFT 4 * TO volume THEN
 volume s 18 OS! ch 32 + OPLL-R@ 5 RSHIFT 1 AND s 10 OS!
 type 1 AND IF volume ELSE s 6 OP@ THEN 2 *
 blk 16 * fn 5 RSHIFT + 4 * s 5 OP@ + CELLS OPLL-KSL + @ + s 7 OS!
 s 3 OP@ IF blk 2* fn 8 RSHIFT + ELSE blk 1 RSHIFT THEN s 8 OS!
 1 s 15 OS! ;
: OPLL-CONFIG 18 0 DO I OPLL-CONFIG-SLOT LOOP ;
: OPLL-KEYS { | mask s key -- }
 0 TO mask 9 0 DO I 32 + OPLL-R@ 16 AND IF mask 3 I 2* LSHIFT OR TO mask THEN LOOP
 OPLL-RHYTHM @ IF
  14 OPLL-R@ DUP 16 AND IF mask 12288 OR TO mask THEN
  DUP 1 AND IF mask 16384 OR TO mask THEN DUP 8 AND IF mask 32768 OR TO mask THEN
  DUP 4 AND IF mask 65536 OR TO mask THEN 2 AND IF mask 131072 OR TO mask THEN
 THEN
 18 0 DO I OSLOT TO s mask I RSHIFT 1 AND TO key
  key s 9 OS@ <> IF key s 9 OS!
   key IF 4 s 3 OS! 1 s 15 OS! ELSE
    s 11 OS@ 1 AND IF 3 s 3 OS! 1 s 15 OS! THEN
   THEN
  THEN
 LOOP ;
\ Derived host-side memo only; reset after writes and snapshot application.
\ 0: recompute after the next normal tick, 1: exact reset slots, -1: other.
VARIABLE OPLL-ZERO-CACHE
: OPLL-WRITE { value reg -- }
 reg 0 64 WITHIN 0= IF EXIT THEN
 0 OPLL-ZERO-CACHE !
 reg 25 32 WITHIN reg 41 48 WITHIN OR reg 57 64 WITHIN OR IF reg 9 - TO reg THEN
 value 255 AND OPLL-REGS reg + C!
 14 OPLL-R@ 5 RSHIFT 1 AND OPLL-RHYTHM ! 15 OPLL-R@ OPLL-TEST !
 OPLL-CONFIG OPLL-KEYS ;
: OPLL-RESET
 0 OPLL-ZERO-CACHE !
 OPLL-STATE OPLL-STATE# ERASE 1 OPLL-NOISE !
 18 0 DO 127 I OSLOT 2 OS! 3 I OSLOT 3 OS! LOOP OPLL-CONFIG ;
: OPLL-EG-IDLE { s | state -- flag }
 s 3 OS@ TO state
 state 2 = state 3 = OR IF s 2 OS@ 127 >= s 4 OS@ 0= OR EXIT THEN
 state 1 = IF s 4 OS@ 0= s 2 OS@ 3 RSHIFT s 11 OP@ <> AND ELSE FALSE THEN ;
: OPLL-RATE { s | rate hi -- }
 s 11 OS@ 1 AND 0= s 9 OS@ 0= AND IF 0 ELSE
  s 3 OS@ CASE
   0 OF s 9 OP@ ENDOF 1 OF s 10 OP@ ENDOF
   2 OF s 2 OP@ IF 0 ELSE s 12 OP@ THEN ENDOF
   3 OF s 10 OS@ IF 5 ELSE s 2 OP@ IF s 12 OP@ ELSE 7 THEN THEN ENDOF
   4 OF 12 ENDOF 0 SWAP
  ENDCASE
 THEN TO rate
 rate IF rate s 8 OS@ 2 RSHIFT + 15 MIN TO hi
  hi s 4 OS! s 8 OS@ 3 AND s 5 OS!
  s 3 OS@ 0= IF hi 0> hi 12 < AND ELSE hi 13 < THEN
  IF 13 hi - ELSE 0 THEN s 6 OS!
 ELSE 0 s 4 OS! 0 s 5 OS! 0 s 6 OS! THEN
 s OPLL-EG-IDLE s 33 OS! 0 s 15 OS! ;
: OPLL-EG-STEP { s attack | hi count index -- step }
 s 4 OS@ TO hi OPLL-EG-COUNT @ TO count
 attack IF
  hi 0= hi 15 = OR IF 0 EXIT THEN
  hi 12 >= IF count 12 AND 1 RSHIFT ELSE count s 6 OS@ RSHIFT 7 AND THEN TO index
  OPLL-EG-TABLE s 5 OS@ 8 * index + CELLS + @
  hi 12 >= IF 16 hi - SWAP - ELSE IF 4 ELSE 0 THEN THEN
 ELSE
  hi 0= IF 0 EXIT THEN hi 15 = IF 2 EXIT THEN
  hi 13 = IF count 12 AND 1 RSHIFT count 1 AND OR ELSE
   hi 14 = IF count 12 AND 1 RSHIFT ELSE count s 6 OS@ RSHIFT 7 AND THEN
  THEN TO index
  OPLL-EG-TABLE s 5 OS@ 8 * index + CELLS + @ hi 14 = IF 1+ THEN
 THEN ;
: OPLL-EG { s n | env state mask step -- }
 s 2 OS@ TO env s 3 OS@ TO state
 \ Field 33 caches the unchanged-envelope condition until the next update.
 OPLL-TEST @ 1 AND 0= s 33 OS@ AND IF EXIT THEN
 1 s 6 OS@ LSHIFT 1- TO mask
 state 0= IF
  env 0> s 4 OS@ 0> AND OPLL-EG-COUNT @ mask AND -4 AND 0= AND IF
   s TRUE OPLL-EG-STEP TO step step IF env env step RSHIFT - 1- 0 MAX TO env THEN
  THEN
 ELSE
  state 1 <> env 3 RSHIFT s 11 OP@ <> OR
  s 4 OS@ 0> AND OPLL-EG-COUNT @ mask AND 0= AND IF
   env s FALSE OPLL-EG-STEP + 127 MIN TO env
  THEN
 THEN
 state CASE
  4 OF env 123 >= OPLL-EG-COUNT @ mask AND 0= AND IF
   s 9 OP@ s 8 OS@ 2 RSHIFT + 15 MIN 15 = IF 1 s 3 OS! 0 TO env ELSE 0 s 3 OS! THEN
   1 s 15 OS!
   s 11 OS@ 1 AND IF
    s 12 OS@ 0= IF 0 s 0 OS! THEN
    s 11 OS@ 1 = IF n 1 XOR OSLOT DUP 12 OS@ 0= IF 0 SWAP 0 OS! ELSE DROP THEN THEN
   THEN
  THEN ENDOF
  0 OF env 0= IF 1 s 3 OS! 1 s 15 OS! THEN ENDOF
  1 OF env 3 RSHIFT s 11 OP@ = IF 2 s 3 OS! 1 s 15 OS! THEN ENDOF
 ENDCASE
 OPLL-TEST @ 1 AND IF 0 TO env THEN env s 2 OS!
 env 127 >= IF s 3 OS@ 2 = s 3 OS@ 3 = OR IF TRUE s 33 OS! THEN THEN ;
: OPLL-PHASE { s | pm -- }
 s 1 OP@ IF s 16 OS@ 6 RSHIFT 7 AND 8 * OPLL-PM-PHASE @ 10 RSHIFT 7 AND +
 CELLS OPLL-PM-TABLE + @ ELSE 0 THEN TO pm
 OPLL-TEST @ 4 AND IF 0 ELSE s 0 OS@ THEN
 s 16 OS@ 2* pm + s 4 OP@ CELLS OPLL-ML + @ * s 17 OS@ LSHIFT 2 RSHIFT +
 524287 AND DUP s 0 OS! 9 RSHIFT s 1 OS! ;
: OPLL-LINEAR { s phase am | h att sample -- out }
 s 2 OS@ 123 > IF 0 EXIT THEN
 phase 1023 AND TO phase
 s 8 OP@ phase 512 >= AND IF 4095 ELSE phase CELLS OPLL-SIN + @ THEN TO h
 s 2 OS@ s 7 OS@ + am + 127 MIN 4 LSHIFT h + 65535 AND TO att
 att 255 AND 255 XOR CELLS OPLL-EXP + @ 1024 + att 32512 AND 8 RSHIFT RSHIFT TO sample
 att 32768 AND IF sample INVERT ELSE sample THEN 2* ;
: OPLL-MOD { ch | s fm -- sample }
 ch 2* OSLOT TO s
 s 7 OP@ IF s 13 OS@ s 14 OS@ + 9 s 7 OP@ - ARSHIFT ELSE 0 THEN TO fm
 s 13 OS@ s 14 OS!
 s s 1 OS@ fm + s 0 OP@ IF OPLL-AM @ ELSE 0 THEN OPLL-LINEAR
 DUP s 13 OS! ;
: OPLL-CAR { ch fm | s -- sample }
 ch 2* 1+ OSLOT TO s s 13 OS@ s 14 OS!
 s s 1 OS@ fm 1 ARSHIFT 2* + s 0 OP@ IF OPLL-AM @ ELSE 0 THEN OPLL-LINEAR
 DUP s 13 OS! ;
: OPLL-NOISE-STEP DUP 1 AND IF 8389120 XOR THEN 1 RSHIFT ;
\ Linear LFSR: three byte lookup tables advance exactly 14 noise clocks.
\ This immutable acceleration table is regenerated at load, outside saved state.
CREATE OPLL-NOISE14 768 CELLS ALLOT
: OPLL-NOISE14-INIT { | value -- }
 768 0 DO I 255 AND I 8 RSHIFT 8 * LSHIFT TO value
  14 0 DO value OPLL-NOISE-STEP TO value LOOP
  value OPLL-NOISE14 I CELLS + ! LOOP ; OPLL-NOISE14-INIT
: OPLL-NOISE-N { n | noise -- }
 n 14 = IF OPLL-NOISE @ TO noise
  OPLL-NOISE14 noise 255 AND CELLS + @
  OPLL-NOISE14 noise 8 RSHIFT 255 AND 256 + CELLS + @ XOR
  OPLL-NOISE14 noise 16 RSHIFT 255 AND 512 + CELLS + @ XOR OPLL-NOISE !
 ELSE n 0 DO OPLL-NOISE @ OPLL-NOISE-STEP OPLL-NOISE ! LOOP THEN ;
: OPLL-SHORT-NOISE { | h c -- }
 14 OSLOT 1 OS@ TO h 17 OSLOT 1 OS@ TO c
 h 2 RSHIFT h 7 RSHIFT XOR h 3 RSHIFT c 5 RSHIFT XOR OR
 c 3 RSHIFT c 5 RSHIFT XOR OR 1 AND OPLL-SHORT ! ;
: OPLL-DRUM { n | s phase -- sample }
 n OSLOT TO s
 n CASE
  14 OF OPLL-SHORT @ IF OPLL-NOISE @ 1 AND IF 720 ELSE 564 THEN ELSE
   OPLL-NOISE @ 1 AND IF 52 ELSE 208 THEN THEN ENDOF
  15 OF s 1 OS@ 256 AND IF OPLL-NOISE @ 1 AND IF 768 ELSE 512 THEN ELSE
   OPLL-NOISE @ 1 AND IF 0 ELSE 256 THEN THEN ENDOF
  16 OF s 1 OS@ ENDOF 17 OF OPLL-SHORT @ IF 768 ELSE 256 THEN ENDOF
  0 SWAP
 ENDCASE TO phase s phase 0 OPLL-LINEAR ;
\ Exact post-reset slot image. COMPARE runs over the complete slot state;
\ this shortcut changes neither the hidden phases nor the envelope history.
CREATE OPLL-ZERO-SLOTS 864 CELLS ALLOT OPLL-ZERO-SLOTS 864 CELLS ERASE
: OPLL-TICK { | total -- sample }
 OPLL-TEST @ 2 AND IF 0 OPLL-PM-PHASE ! 0 OPLL-AM-PHASE ! ELSE
  OPLL-TEST @ 8 AND IF 1024 ELSE 1 THEN OPLL-PM-PHASE +!
  OPLL-TEST @ 8 AND IF 64 ELSE 1 THEN OPLL-AM-PHASE +!
 THEN
 OPLL-PM-PHASE @ 4294967295 AND OPLL-PM-PHASE !
 OPLL-AM-PHASE @ 4294967295 AND DUP OPLL-AM-PHASE ! 6 RSHIFT 210 MOD CELLS OPLL-AM-TABLE + @ OPLL-AM !
 OPLL-SHORT-NOISE OPLL-EG-COUNT @ 1+ 65535 AND OPLL-EG-COUNT !
 OPLL-ZERO-CACHE @ 1 = IF
  14 OPLL-NOISE-N 2 OPLL-NOISE-N 2 OPLL-NOISE-N 0 EXIT
 THEN
 18 0 DO I OSLOT DUP 15 OS@ IF DUP OPLL-RATE THEN DUP I OPLL-EG OPLL-PHASE LOOP
 0 TO total
 6 0 DO I I OPLL-MOD OPLL-CAR NEGATE 1 ARSHIFT total + TO total LOOP
 6 6 OPLL-MOD OPLL-CAR OPLL-RHYTHM @ 0= IF NEGATE 1 ARSHIFT THEN total + TO total
 14 OPLL-NOISE-N
 OPLL-RHYTHM @ IF 14 OPLL-DRUM 15 OPLL-DRUM + ELSE 7 7 OPLL-MOD OPLL-CAR NEGATE 1 ARSHIFT THEN total + TO total
 2 OPLL-NOISE-N
 OPLL-RHYTHM @ IF 16 OPLL-DRUM 17 OPLL-DRUM + ELSE 8 8 OPLL-MOD OPLL-CAR NEGATE 1 ARSHIFT THEN total + TO total
 2 OPLL-NOISE-N total 65535 AND DUP 32767 > IF 65536 - THEN
 OPLL-ZERO-CACHE @ 0= IF
  OPLL-TEST @ 0= OPLL-RHYTHM @ 0= AND
  0 OSLOT 864 CELLS OPLL-ZERO-SLOTS 864 CELLS COMPARE 0= AND
  IF 1 ELSE -1 THEN OPLL-ZERO-CACHE !
 THEN ;
OPLL-RESET OPLL-TICK DROP
0 OSLOT OPLL-ZERO-SLOTS 864 CELLS MOVE
OPLL-RESET

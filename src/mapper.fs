\ Conservative static instruction heuristic. This is not an executed-code proof.
\ Machine MAPPER remains the resolved type (0..3); the host auto policy is separate.
-4703 CONSTANT AMBIGUOUS-MAPPER -4704 CONSTANT UNSUPPORTED-MAPPER
VARIABLE MAPPER-AUTO
4194304 CONSTANT MAX-CART
\ Eight-bit bank selectors: ASCII8/Konami 256*8 KiB, ASCII16 256*16 KiB.
\ This is the generic ROM-only profile, not every SRAM/board-specific variant.
: MAPPER-LIMIT ( kind -- bytes ) CASE 0 OF 32768 ENDOF 2 OF MAX-CART ENDOF 2097152 SWAP ENDCASE ;
CREATE MAP-ADDRESSES $6000 , $6800 , $7000 , $7800 , $8000 , $A000 , $5000 , $9000 , $B000 ,
CREATE MAP-HITS 9 CELLS ALLOT
CREATE MAP-SCORES 4 CELLS ALLOT CREATE MAP-READY 4 ALLOT
: MAPPER-NAME ( kind -- a n )
 CASE 0 OF S" normal" ENDOF 1 OF S" ascii8" ENDOF 2 OF S" ascii16" ENDOF
  3 OF S" konami" ENDOF 4 OF S" konami-scc" ENDOF S" unknown" ROT ENDCASE ;
: MAP-HIT ( index -- count ) CELLS MAP-HITS + @ ;
: MAP-OPERAND { pointer remaining | opcode -- address-or-zero }
 pointer C@ TO opcode
 opcode $32 = opcode $22 = OR IF pointer 1+ EXIT THEN
 remaining 3 > opcode $ED = AND IF
  pointer 1+ C@ DUP $43 = OVER $53 = OR OVER $63 = OR SWAP $73 = OR
  IF pointer 2 + EXIT THEN
 THEN 0 ;
: MAP-SCAN { bytes size -- }
 MAP-HITS 9 CELLS ERASE
 size 2 - 0 ?DO bytes I + size I - MAP-OPERAND ?DUP IF W@
  9 0 DO DUP MAP-ADDRESSES I CELLS + @ = IF 1 MAP-HITS I CELLS + +! THEN LOOP DROP
 THEN LOOP ;
: MAP-EVIDENCE ( -- )
 \ Shared selectors alone are weak. Distinct 8 KiB/Konami/SCC selectors weigh more.
 0 MAP-HIT 2 MAP-HIT + 1 MAP-HIT 3 MAP-HIT + 4 * + MAP-SCORES !
 0 MAP-HIT 2 MAP-HIT + 3 * MAP-SCORES CELL+ !
 0 MAP-HIT 4 MAP-HIT 5 MAP-HIT + 4 * + MAP-SCORES 2 CELLS + !
 2 MAP-HIT 6 MAP-HIT 7 MAP-HIT + 8 MAP-HIT + 4 * + MAP-SCORES 3 CELLS + !
 1 MAP-HIT 0> 3 MAP-HIT 0> AND 1 AND MAP-READY C!
 0 MAP-HIT 2 >= 2 MAP-HIT 2 >= AND 1 AND MAP-READY 1+ C!
 4 MAP-HIT 0> 5 MAP-HIT 0> AND 1 AND MAP-READY 2 + C!
 6 MAP-HIT 0> 7 MAP-HIT 0> AND 8 MAP-HIT 0> AND 1 AND MAP-READY 3 + C! ;
: MAP-SCORES. ( -- )
 ." Mapper evidence: " 4 0 DO I 1+ MAPPER-NAME TYPE [CHAR] = EMIT MAP-SCORES I CELLS + @ . LOOP CR ;
: DETECT-MAPPER { bytes size | winner best runner score -- kind }
 size 32768 <= IF 0 EXIT THEN
 bytes size MAP-SCAN MAP-EVIDENCE
 4 0 DO MAP-SCORES I CELLS + @ TO score
  score best > IF best TO runner score TO best I TO winner
  ELSE score runner MAX TO runner THEN LOOP
 best 8 >= best runner 2* >= AND MAP-READY winner + C@ 0<> AND IF
  winner 3 = IF MAP-SCORES. UNSUPPORTED-MAPPER THROW THEN winner 1+ EXIT
 THEN
 MAP-SCORES. ." Cannot choose confidently; candidates: ascii8, ascii16, konami (or an unsupported mapper)." CR
 AMBIGUOUS-MAPPER THROW ;

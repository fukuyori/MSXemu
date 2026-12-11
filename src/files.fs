REQUIRE-EXTENSION
ALSO EXTENSION
CREATE BIOS-PATH 1024 ALLOT VARIABLE BIOS-PATH#
CREATE CART-PATH 1024 ALLOT VARIABLE CART-PATH#
VARIABLE FILE-BUFFER VARIABLE FILE-BYTES
INCLUDE src/mapper.fs
: READ-BOUNDED { a n limit | file low high code -- }
 0 FILE-BUFFER ! 0 FILE-BYTES ! a n R/O BIN OPEN-FILE THROW TO file
 file FILE-SIZE TO code TO high TO low
 code high OR low 0<= OR low limit > OR IF file CLOSE-FILE DROP BAD-ROM THROW THEN
 low ALLOCATE TO code FILE-BUFFER ! code IF file CLOSE-FILE DROP code THROW THEN
 FILE-BUFFER @ low file READ-FILE TO code low <> IF BAD-ROM TO code THEN
 file CLOSE-FILE code IF DROP FILE-BUFFER @ FREE DROP 0 FILE-BUFFER ! code THROW ELSE THROW THEN
 low FILE-BYTES ! ;
: LOAD-BIOS { a n -- }
 a n 32768 READ-BOUNDED FILE-BYTES @ 32768 <> IF FILE-BUFFER @ FREE DROP BAD-ROM THROW THEN
 FILE-BUFFER @ BIOS 32768 MOVE FILE-BUFFER @ FREE THROW 32768 BIOS# !
 a BIOS-PATH n MOVE n BIOS-PATH# ! ;
: ROM16! { a n target -- }
 a n 16384 READ-BOUNDED
 FILE-BYTES @ 16384 <> IF FILE-BUFFER @ FREE DROP BAD-ROM THROW THEN
 FILE-BUFFER @ target 16384 MOVE FILE-BUFFER @ FREE THROW ;
\ Bundled C-BIOS 0.33, international or Japanese, 60 Hz.
: CBIOS-MAIN ( -- a n ) MACHINE @ CASE
 0 OF REGION @ IF S" firmware/cbios/cbios_main_msx1_jp.rom" ELSE S" firmware/cbios/cbios_main_msx1.rom" THEN ENDOF
 1 OF REGION @ IF S" firmware/cbios/cbios_main_msx2_jp.rom" ELSE S" firmware/cbios/cbios_main_msx2.rom" THEN ENDOF
 2 OF REGION @ IF S" firmware/cbios/cbios_main_msx2+_jp.rom" ELSE S" firmware/cbios/cbios_main_msx2+.rom" THEN ENDOF
 >R S" firmware/cbios/cbios_main_msx1.rom" R> ENDCASE ;
: CBIOS-LOGO ( -- a n ) MACHINE @ CASE
 1 OF S" firmware/cbios/cbios_logo_msx2.rom" ENDOF
 2 OF S" firmware/cbios/cbios_logo_msx2+.rom" ENDOF
 >R S" firmware/cbios/cbios_logo_msx1.rom" R> ENDCASE ;
: LOAD-CBIOS ( -- )
 CBIOS-MAIN LOAD-BIOS CBIOS-LOGO BIOS 32768 + ROM16! 49152 BIOS# !
 MACHINE @ IF S" firmware/cbios/cbios_sub.rom" SUBROM ROM16! THEN
 MACHINE @ 2 = IF S" firmware/cbios/cbios_music.rom" MUSICROM ROM16! THEN ;
: CART! { bytes size | kind target -- }
 size 8192 < size MAX-CART > OR size 1- size AND 0<> OR IF BAD-ROM THROW THEN
 MAPPER-AUTO @ IF bytes size DETECT-MAPPER ELSE MAPPER @ THEN TO kind
 size kind MAPPER-LIMIT > IF BAD-ROM THROW THEN
 size ALLOCATE THROW TO target bytes target size MOVE
 CART @ ?DUP IF FREE DROP THEN target CART ! size CART# ! kind MAPPER !
 MAPPER-AUTO @ IF ." Mapper auto: " kind MAPPER-NAME TYPE ."  (heuristic; --mapper overrides)" CR THEN ;
: ROM-NAME? { a n -- flag }
 n 4 < IF FALSE EXIT THEN
 a n + 4 - 4 PAD SWAP MOVE 4 0 DO PAD I + DUP C@ 32 OR SWAP C! LOOP
 PAD 4 S" .rom" COMPARE 0= PAD 4 S" .mx1" COMPARE 0= OR ;
: ZIP-CART { zip | count index bytes size code -- }
 zip ZIP-COUNT 0 ?DO I zip ZIP-NAME ROM-NAME? IF count 1+ TO count I TO index THEN LOOP
 count 1 <> IF BAD-ROM THROW THEN
 index zip ZIP-SIZE TO size size MAX-CART > size 8192 < OR IF BAD-ROM THROW THEN
 size ALLOCATE THROW TO bytes
 bytes size index zip ZIP-READ TO code
 code 0= IF size <> IF BAD-ROM TO code ELSE bytes size ['] CART! CATCH TO code code IF 2DROP THEN THEN ELSE DROP THEN
 bytes FREE DROP code THROW ;
: LOAD-CART { a n | zip code -- }
 a n R/O BIN OPEN-FILE THROW >R PAD 4 R@ READ-FILE R> CLOSE-FILE DROP THROW
 4 = PAD 4 S\" PK\x03\x04" COMPARE 0= AND IF
  a n ZIP-OPEN THROW TO zip zip ['] ZIP-CART CATCH TO code code IF DROP THEN zip ZIP-CLOSE DROP code THROW
 ELSE
  a n MAX-CART READ-BOUNDED FILE-BUFFER @ FILE-BYTES @ ['] CART! CATCH TO code code IF 2DROP THEN
  FILE-BUFFER @ FREE DROP code THROW
 THEN
 a CART-PATH n MOVE n CART-PATH# ! ;
PREVIOUS

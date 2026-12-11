\ Exercise US PC positions through the actual Japanese/international C-BIOS ISR.
INCLUDE src/player.fs
ALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX
CREATE TEST-SCANS 256 ALLOT VARIABLE CHECKS
: TEST-SCAN TEST-SCANS + C@ 0<> ; ' TEST-SCAN IS HOST-SCAN
: ASSERT 1 CHECKS +! 0= IF ." FAIL region input " CHECKS @ . CR -1 THROW THEN ;
: FRAMES 0 ?DO RUN-FRAME LOOP ;
: G16@ DUP READ SWAP 1+ READ 8 LSHIFT OR ;
: G16! { value address -- } value 255 AND address WRITE value 8 RSHIFT address 1+ WRITE ;
: EMPTY-KEYS 62456 G16@ 62458 G16! ;
: RELEASE TEST-SCANS 256 ERASE KEYS-READ 10 FRAMES ;
: TYPED { scan shifted | address byte -- }
 RELEASE EMPTY-KEYS 1 TEST-SCANS scan + C!
 shifted IF 1 TEST-SCANS 225 + C! THEN KEYS-READ 12 FRAMES
 62458 G16@ TO address address 62456 G16@ <> ASSERT
 address READ TO byte RELEASE byte ;
: KANA-PULSE
 RELEASE EMPTY-KEYS 1 TEST-SCANS 71 + C! KEYS-READ
 KEYROWS 6 + C@ 16 AND 0= ASSERT 12 FRAMES RELEASE ;
: LOAD-CASE { model region-id a n -- }
 model MACHINE ! region-id REGION ! LOAD-CBIOS
 S" build/validation/region-probe.rom" LOAD-CART MSX-RESET a n MSX-LOAD ;
: JP-KEYS
 4 FALSE TYPED 97 = ASSERT
 47 FALSE TYPED 64 = ASSERT
 46 FALSE TYPED 94 = ASSERT
 46 TRUE TYPED 126 = ASSERT
 53 FALSE TYPED 93 = ASSERT
 \ Stock C-BIOS 0.33 scans only plain/SHIFT tables; CODE/KANA is not translated.
 KANA-PULSE 4 FALSE TYPED 97 = ASSERT ;
: TEST-REGIONS
 0 1 S" build/validation/region-msx1-jp.mss" LOAD-CASE JP-KEYS
 1 1 S" build/validation/region-msx2-jp.mss" LOAD-CASE JP-KEYS
 2 1 S" build/validation/region-msx2+-jp.mss" LOAD-CASE JP-KEYS
 1 0 S" build/validation/region-msx2-international.mss" LOAD-CASE
 47 FALSE TYPED 91 = ASSERT 46 TRUE TYPED 43 = ASSERT 53 FALSE TYPED 96 = ASSERT
 ." Region input checks: " CHECKS @ . CR ;
TEST-REGIONS ." PASS" CR .S BYE

# Sigma MSX1 0.1.0

MSX1 emulator in Forth. Requires a separately installed FORTH Sigma, tested
with 0.15.0 on Windows. NTSC, 64 KiB RAM, 16 KiB VRAM, international matrix
mapped from a US PC keyboard. Sigma is not bundled.

Run from the project root:

```powershell
sigma play.fs --cart D:\games\game.rom
sigma play.fs --cart D:\games\game.zip --mapper ascii8
sigma play.fs --help
```

C-BIOS 0.33 international ROMs (MSX1/MSX2/MSX2+ main and logo, Sub, MSX-MUSIC)
are bundled. Games are not.

MSX2/MSX2+ are in development: `--machine msx2` or `--machine msx2+`. Working now:
C-BIOS boot, SCREEN 0 (40 columns) to 5, sprite mode 1, the HMMC/HMMV/HMMM/YMMM
VDP commands, 512 KiB memory mapper, RTC and `SIGMSX02` quick states. Not yet:
SCREEN 6-8 and 10-12, 80 columns, sprite mode 2, logical VDP commands,
horizontal scroll and MSX-MUSIC sound. `--bios` is MSX1 only. See the plan.
Plain ROMs: 8/16/32 KiB. MegaROMs: 64/128/256/512 KiB. ZIP: exactly one `.rom`/`.mx1`.
`--mapper auto` is the default, for both raw ROMs and ZIP members. Small ROMs
are treated as plain; larger ROMs use a static instruction heuristic for ASCII8,
ASCII16 or Konami without SCC. The chosen type is printed at startup.
Explicit `--mapper normal|ascii8|ascii16|konami` overrides detection.

Detection is an estimate, not a proof: data can resemble instructions. Weak or
conflicting evidence prints scores/candidates and stops. Strong SCC evidence also
stops because SCC is unsupported. Small bank-switched ROMs require an explicit
mapper. Use `run.ps1 -Mapper auto` (the wrapper's default) or select a type manually.
Use `run.ps1 -Cart FILE` from another directory; its paths are resolved at the
caller. Use `-Sigma PATH` if Sigma is not on PATH.

## Controls

| Action | PC input |
|---|---|
| MSX letters, symbols, arrows | US keyboard equivalents |
| CTRL / GRAPH | Left Ctrl / right Ctrl |
| CODE / STOP / SELECT | Scroll Lock / Pause / End |
| HOME / INS / DEL | Home / Insert / Delete |
| F1-F5 | F1-F5 |
| Shift+F1-F5 | Same chord, or PC F6-F10 |
| Save / restore | F11 / F12 |
| Cold reset, including RAM | Left Ctrl+F11 |
| Swap both pads' triggers | Left Ctrl+F12, or initially `--swap-buttons` |
| Exit | Close window; Esc goes to the MSX |

Alt is not used. Focus loss releases input. Two gamepads connect to ports 1/2;
mapped/raw buttons, POV, digital directions and analog sticks are supported.
Raw button layouts need physical verification. Button-order changes show a
two-second notice. The initial 1024x768 window retains 4:3 with black margins
and nearest-neighbour scaling.

## States and firmware

F11 overwrites one state per BIOS/cartridge/mapper combination under
`%LOCALAPPDATA%\SigmaMSX1\states\`. `--state FILE` overrides the path.
`--load-state FILE` restores at startup and selects that path for F11/F12 unless
`--state` is also specified. Supply the same BIOS, game and mapper. ROM data is
not embedded. Host button-swap preferences are not saved.

Snapshots contain CPU, memory, VDP, PSG phases, PPI, slots, mapper, input pins
and interrupt schedules without host pointers. Corrupt, mismatched and invalid
files are rejected before application. Format `SIGMSX01` does not promise
compatibility with future versions. Saves use a temporary file and rename.

`--bios FILE --basic` accepts an external 32 KiB Main ROM. Original BASIC
and other regional/machine profiles are unverified. MSX2+, PAL, disks, tapes,
SCC, FM-PAC, cartridge SRAM and manufacturer-specific extensions are excluded.

## Validation and distribution

```powershell
python tests/generate_fixtures.py
sigma play.fs --cart build/fixtures/demo.rom
python tests/validate.py
sigma tests/native.fs
python bench/soak.py --seconds 600
```

The self-authored demo shows stripes, generates a PSG tone and polls the
keyboard matrix. This is diagnostic evidence, not commercial-game testing.
Python is only needed for fixture generation and testing.

`--headless --frames N` runs without a window/audio. `--mute` disables audio.
`--save-on-exit FILE` writes a diagnostic state at normal exit.

`scripts/build-release.ps1` assembles sources, firmware and launch scripts.
`scripts/build-installer.ps1 -Sign` builds Inno Setup and signs installer and
uninstaller using the subject in `CODESIGN_CERT`. The installer asks for an
installed `sigma.exe`. There is no separate application EXE or bundled Sigma.

See [validation](VALIDATION.md), [plan](PLAN.md) and
[third-party notices](../THIRD_PARTY_NOTICES.md).

Own code is MIT. The C-BIOS ROMs in `firmware/cbios/` are BSD-2-Clause; their
notices are in [licenses/C-BIOS.txt](../licenses/C-BIOS.txt).

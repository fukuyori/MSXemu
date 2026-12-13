# Sigma MSX1 0.2.0

MSX1 and experimental MSX2/MSX2+ emulator in Forth. Tested with FORTH Sigma
0.15.2 on Windows. Running the sources requires a separately installed Sigma.
The executable made with `SAVESYS` contains the runtime and does not require
a Sigma installation. MSX1 uses NTSC,
64 KiB RAM and 16 KiB VRAM. MSX2/MSX2+ support NTSC/PAL. Physical PC key
positions use the US layout.

For the standalone distribution, keep the whole `standalone` directory,
including `SDL3.dll` for gamepads, licenses and manuals. C-BIOS is embedded
in `sigma-msx1.exe`. The executable accepts the same application arguments:

```powershell
.\dist\standalone\sigma-msx1.exe --cart D:\games\game.rom
.\dist\standalone\sigma-msx1.exe --help
```

Run from the project root:

```powershell
sigma play.fs --cart D:\games\game.rom
sigma play.fs --cart D:\games\game.zip --mapper ascii8
sigma play.fs --help
```

C-BIOS 0.33 international and Japanese Main ROMs for all three machines,
and the shared Logo, Sub and MSX-MUSIC ROMs are bundled. Games are not.
Select `--region international` (default) or `--region jp`:

```powershell
sigma play.fs --machine msx2 --region jp --cart D:\games\metal-gear.rom --mapper konami
.\run.ps1 -Machine msx2 -Region jp -Cart D:\games\metal-gear.rom -Mapper konami
```

`--region jp` cannot be combined with external `--bios`. US PC key positions
are retained; Japanese BIOS punctuation differs (`[` produces `@`, `=` produces
`^`). Scroll Lock sends KANA, but stock C-BIOS 0.33 does not translate kana
input. See [Japanese profiles](japanese-profile.md) for the mapping and limits.

MSX2/MSX2+ use 66.7 ms of audio prefill at startup and restore; MSX1 retains
50 ms. This adds about 16.7 ms of audio output latency on MSX2 profiles.
See the [approved policy and validation](palette-r12.md).

Experimental MSX2/MSX2+ profiles: `--machine msx2` or `--machine msx2+`. Working now:
C-BIOS boot, SCREEN 0 to 8 (80 columns included), sprite modes 1 and 2, the
12 VDP commands with ten logical operations, 512 KiB memory mapper, RTC and quick states (`SIGMSX02` for MSX2, `SIGMSX03` for MSX2+). MSX2+ also supports YJK/YAE (SCREEN 10-12), horizontal scrolling in
graphics modes and commands in non-bitmap modes. Both MSX2 and MSX2+ retain
per-line palette and mode colors in RGB output. G6/G7 transitions account for
the alternating 64 KiB VRAM banks while preserving the logical address view in
legacy states. See [CPU-visible VR/HR boundaries and scanline limits](vdp-r14.md).
Command pixel rounding, coordinate boundaries, CPU transfers and STOP are
covered by [R15 checks](commands-r15.md); timing and eager non-CPU updates retain
the documented approximations.
MSX2+ MSX-MUSIC now synthesizes in Forth and mixes with PSG at 48 kHz.
See [R24 scope and limits](music-r24.md). SIGMSX03 now preserves FM history;
loading an old MSX2+ SIGMSX02 resets FM. See [migration](music-state-r25.md). Interlace, R#18 display adjustment and horizontal text-mode scrolling
are excluded. The standard MSX2+ profile retains WTE without adding CPU waits
(MSX-Datapack 8.2.2). `--bios` is MSX1 only. See the plan.

```powershell
sigma play.fs --machine msx2 --cart D:\games\game.rom
sigma play.fs --machine msx2+ --cart D:\games\game.rom --mapper ascii16
```

Command duration is an estimate. Commands other than CPU transfers update VRAM
at startup and hold CE for that estimate; partial VRAM writes are not rendered.
CPU transfer positions, SRCH results and RGB pixels are saved. Stage 3 and 4
`SIGMSX02` files are validated and upgraded with missing state; new files cannot
be read by those older runtimes. Unverified boundary behavior and color rounding
are listed in [the plan](PLAN.md). Pending palette/control writes restored from
legacy states temporarily retain their old separate latches until both writes
finish or are cancelled. The migration phase survives another save/load. See
[palette behavior and migration](palette-r12.md).
Plain ROMs: 8/16/32 KiB. MegaROMs: powers of two starting at 64 KiB, up to
2 MiB for ASCII8/Konami without SCC and 4 MiB for ASCII16. ZIP: exactly one `.rom`/`.mx1`.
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

MSX2 TEXT1/TEXT2 occupy x=18–497 in the 512-dot output. R#13 writes restart blinking; its clock advances at the physical field boundary. Old snapshots retain their saved phase and old clock until the next guest R#13 write. R15 and earlier binaries reject snapshots using the new clock. See [R16 results and limitations](display-r16.md).

MSX2 sprites combine CC colours within their group and detect collisions between hidden IC=0 sprites. Collision coordinates, status clearing, line limits, GRAPHIC5 palette-zero components and GRAPHIC7 black pixels are covered by [R17 checks and limitations](sprites-r17.md).

All YJK combinations, mixed YAE pixels and defined scroll boundaries were checked against an independent V9958 runtime. Undefined left pixels, the relative YJK output start and VR=0 DRAM folding retain the limitations documented in [R18 results](v9958-r18.md).

RTC reads/writes mask unused bits, and its RESET register can clear alarm data. Time remains fixed and no battery file is written; RTC data is included in quick states. See [initialisation, mapper readback and limits](peripherals-r19.md).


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

Quick save/restore pauses emulation and audio until synchronous state I/O
finishes, then resumes them. Storage synchronization can still take time.
On a state-file I/O or validation error, the original guest state resumes.
Audio diagnostic counters are preserved across save/restore.

Snapshots contain CPU, memory, VDP, PSG and FM phases, PPI, slots, mapper, input pins
and interrupt schedules without host pointers. Corrupt, mismatched and invalid
files are rejected before application. Current formats are SIGMSX01 (MSX1), SIGMSX02 (MSX2), and SIGMSX03 (MSX2+).
Older runtimes cannot read SIGMSX03. Saves use a temporary file and rename.

`--bios FILE --basic` accepts an external 32 KiB Main ROM. Original BASIC
and other firmware/machine profiles are unverified. MSX2/MSX2+ follow R#9 for NTSC/PAL timing, independently of BIOS region.
MSX1 remains NTSC. Pre-PAL states resume their current NTSC position before
applying R#9 at a subsequent video boundary. See [timing and migration limits](pal-r31.md). Disks, tapes,
SCC, FM-PAC, cartridge SRAM and manufacturer-specific extensions are excluded.

## Validation and distribution

```powershell
python tests/generate_fixtures.py
sigma play.fs --cart build/fixtures/demo.rom
python tests/validate.py
sigma tests/native.fs
sigma tests/v9958-native.fs
sigma tests/startup.fs
sigma tests/state-pause.fs
python bench/soak.py --seconds 600
python bench/soak.py --machine msx2 --seconds 600
python bench/soak.py --machine msx2+ --seconds 600
```

The self-authored demo shows stripes, generates a PSG tone and polls the
keyboard matrix. This is diagnostic evidence, not commercial-game testing.
Python is only needed for fixture generation and testing.

Use `sigma bench/state-cycles.fs --help` for repeated quick-save/restore
diagnostics. These inject logical scans rather than physical keyboard or
gamepad input; see the [test conditions and results](state-pause-fix.md).

The soak chooses a generated diagnostic ROM for the selected machine:
512x212 GRAPHIC6 on MSX2, or YJK/YAE with two-page scrolling on MSX2+,
both with three AY voices. Use `--output DIR` to preserve separate runs.
The result includes frame counts, audio gaps/loss, lateness over 100 ms,
paint-wait failures and source/ROM hashes. An incomplete run, unhealthy
counters or changed inputs produce a failing exit code. This does not test
the sound by listening.

`--headless --frames N` runs without a window/audio. `--mute` disables audio.
`--save-on-exit FILE` writes a diagnostic state at normal exit.

`scripts/build-release.ps1` assembles the source distribution: sources,
firmware and launch scripts.
`scripts/build-installer.ps1 -Sign` builds Inno Setup and signs installer and
uninstaller using the subject in `CODESIGN_CERT`. The installer asks for an
installed `sigma.exe`. This source distribution contains no application EXE
or Sigma runtime.

`scripts/build-executable.ps1` uses `SAVESYS` to create the application EXE.
Building requires the full Sigma runtime and `SDL3.dll` beside it. `-Sigma`
selects the runtime executable. `-Sign` signs the generated application EXE
using the certificate subject in `CODESIGN_CERT`:

```powershell
.\scripts\build-executable.ps1 -Sigma 'C:\Program Files\FORTH Sigma\sigma.exe' -Sign -OutputRoot .\build\executable-0.2.0-signed
```

The output is the `standalone` directory below `-OutputRoot`, which defaults
to `dist`. A nonempty output directory is rejected. It contains
`sigma-msx1.exe`, `SDL3.dll`, licenses, Japanese and English manuals,
`firmware-manifest.json` for the embedded C-BIOS ROMs, and `SHA256SUMS.txt`.
It contains no separate C-BIOS ROM files or games. The existing release and
installer scripts continue to generate the source distribution. The command
above is an example procedure, not a record of signing or publication.

For a normal signed build, use a new output root. This is an example procedure,
not a record of signing or publication:

```powershell
.\scripts\build-installer.ps1 -Sign -OutputRoot .\build\release-0.2.0-signed -Compiler 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
```

For the source distribution alone, use `build-release.ps1 -Sign -OutputRoot
.\build\release-0.2.0-sources`. `-OutputRoot` defaults to `dist`; a nonempty
`release` directory below that root is rejected rather than overwritten.
The installer script also assembles the source distribution, so use a fresh
output root instead of reusing a completed release directory. `-Compiler`
accepts a command on PATH or a full executable path.

Script verification uses a separate new output root without `-Sign`; those
unsigned test artifacts are distinct from a normal signed distribution.
See the [R29 packaging record](packaging-r29.md) for the earlier source
distribution checks.

See [validation](VALIDATION.md), [plan](PLAN.md) and
[third-party notices](../THIRD_PARTY_NOTICES.md).

Own code is MIT. The C-BIOS ROMs in `firmware/cbios/` are BSD-2-Clause; their
notices are in [licenses/C-BIOS.txt](../licenses/C-BIOS.txt).

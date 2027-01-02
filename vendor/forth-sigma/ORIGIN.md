# FORTH Sigma sources

Source: https://github.com/fukuyori/ForthSigma
Commit: 5bb81144f57bb46308b95a58703f07b7a648aabd
License: MIT, copyright 2026 fukuyori (see LICENSE).

- cpu.fs: emu/z80/cpu.fs. Added default-zero M1-WAIT to opcode fetch, HALT fetches and maskable interrupt acknowledge.
- bus.fs: emu/6502/bus.fs, unchanged.
- ay.fs: include/zx-spectrum-audio.fs. Changed its levels include path. MSX adapter uses CPU/16 steps, equivalent to AY input clock CPU/2 divided by 8.
- zx-ay-levels.fs: include/zx-ay-levels.fs, unchanged. Ideal 3 dB level model, not measured DAC data.

Host/input/snapshot design references: emu/nes/play.fs, sound.fs and state.fs at the same commit. Their MIT copyright notice is retained here.

tests/z80-regression.fs originates from emu/z80/tests/run.fs at the same commit.
Only its loader and provenance comment changed; its 61 default-wait assertions are retained.
The MSX adapter selects the noise divider's reset half-phase so its first noise
counter advance occurs after 32 CPU clocks. R14/R15 are handled by the adapter,
since the ZX source's public register API excludes R15.

MSXemu #4470: ay.fs batches period-one tone transitions within the existing noise, envelope and caller limits.

MSXemu #4471: ay.fs caches tone periods on reset and writes. state.fs rebuilds them after restore.

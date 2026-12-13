/* Test-only native-rate driver. Copyright 2026 fukuyori, MIT.
 * Compile with the pinned emu2413 source available on the include path.
 * Never part of the Forth playback runtime. */
#include "emu2413.c"
int main(int argc, char **argv) {
  if (argc != 3 && argc != 4) return 2;
  FILE *events = fopen(argv[1], "rb"), *pcm = fopen(argv[2], "wb");
  if (!events || !pcm) return 3;
  OPLL *opll = OPLL_new(3579545, 49716);
  if (!opll) return 4;
  int32_t row[3];
  while (fread(row, sizeof(row), 1, events) == 1) {
    if (row[0] < 0 || row[0] > 25000) return 5;
    if (row[1] == -2) OPLL_reset(opll);
    else if (row[1] >= 0) {
      int old_mode = opll->rhythm_mode;
      OPLL_writeReg(opll, row[1], row[2]);
      if (argc == 4 && old_mode != opll->rhythm_mode)
        memset(opll->ch_out, 0, sizeof(opll->ch_out));
    }
    for (int i = 0; i < row[0]; i++) {
      update_output(opll); mix_output(opll);
      uint16_t v = (uint16_t)opll->mix_out[0];
      unsigned char bytes[2] = {(unsigned char)v, (unsigned char)(v >> 8)};
      if (fwrite(bytes, 2, 1, pcm) != 1) return 6;
    }
  }
  int failed = ferror(events) || ferror(pcm);
  fclose(events); fclose(pcm); OPLL_delete(opll);
  return failed ? 7 : 0;
}

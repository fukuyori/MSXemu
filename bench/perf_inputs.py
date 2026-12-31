"""Reproducible MSX workloads for timing and differential tests. MIT 2026 fukuyori."""

_MACHINES = ("msx1", "msx2", "msx2+")
_CARTS = ("demo", "msx2-demo", "msx2plus-demo")


def _metadata(index, workload):
    change = workload == "change"
    demo = workload == "demo"
    return {
        "machine": _MACHINES[index],
        "rom": f"build/fixtures/{_CARTS[index]}.rom",
        "video": "pal" if index and change else "ntsc",
        "lines": 212 if index and (change or demo) else 192,
        "screen": workload if workload != "zero" else "static",
        "psg": {"demo": "guest", "static": "sustain", "zero": "period-zero",
                "change": "rewrite"}[workload],
        "fm": index == 2 and change,
    }


CASES = {f"{machine}-{kind}": _metadata(i, kind)
         for i, machine in enumerate(("msx1", "msx2", "msx2plus"))
         for kind in ("demo", "static", "zero", "change")}


def setup(case: str) -> str:
    """Source for a fresh Sigma process. Call PERF-FRAME once per frame."""
    spec = CASES[case]
    machine = _MACHINES.index(spec["machine"])
    source = f'''INCLUDE src/msx.fs
ALSO Z80 ALSO MSX DEFINITIONS DECIMAL
{machine} MACHINE ! LOAD-CBIOS 0 MAPPER ! FALSE MAPPER-AUTO !
S" {spec['rom']}" LOAD-CART MSX-RESET
'''
    if spec["screen"] == "demo":
        return source + ": PERF-FRAME ( -- ) RUN-FRAME ;\n"

    # Synthetic cases use the same machine and ROM identity for state reloads.
    # Keep channels A/B audible. Channel C is muted, only its period changes.
    period_c = 0 if spec["psg"] == "period-zero" else 96
    source += f'''180 0 PSG-STORE 127 2 PSG-STORE {period_c} 4 PSG-STORE
31 6 PSG-STORE 188 7 PSG-STORE 10 8 PSG-STORE 8 9 PSG-STORE
'''
    if machine:
        # GRAPHIC 4, no sprites. PAL latches at vertical sync on the first frame.
        r9 = 130 if spec["video"] == "pal" else 0
        source += f'''6 0 V2-REG! 64 1 V2-REG! 2 8 V2-REG!
{r9} 9 V2-REG! V2-TIMING-RESET VRAM 27136 100 FILL
'''
        change = """VFRAMES @ 1 AND IF 70 ELSE 100 THEN VRAM 27136 ROT FILL
  6 16 V2-REG! VFRAMES @ 7 AND 16 * V2-PALETTE! 3 V2-PALETTE!"""
    else:
        # GRAPHIC 1, repeated tile 0, color table at 2000h, sprites terminated.
        source += """64 1 V-REG! 6 2 V-REG! 128 3 V-REG! 54 5 V-REG!
208 VRAM 6912 + C! 100 VRAM 8192 + C! VRAM 8 170 FILL
"""
        change = "VRAM 8 VFRAMES @ 1 AND IF 85 ELSE 170 THEN FILL"

    if spec["screen"] == "change":
        # Z80 in RAM at C000h. R0 is selected at reset. INC A / OUT (A1h),A /
        # JP C000h produces repeated, cycle-timed PSG writes throughout each line.
        source += """192 SLOT-A ! MACHINE @ [IF] 128 SUBSLOTS 3 + C! [THEN] REMAP
CREATE PERF-CODE $3C C, $D3 C, $A1 C, $C3 C, 0 C, $C0 C,
PERF-CODE MACHINE @ [IF] MAPRAM [ELSE] RAM $C000 + [THEN] 6 MOVE
$C000 R.PC !
"""
        if spec["fm"]:
            source += """$F1 0 OPLL-WRITE $F1 1 OPLL-WRITE $10 2 OPLL-WRITE 7 3 OPLL-WRITE
$F0 4 OPLL-WRITE $F0 5 OPLL-WRITE $55 6 OPLL-WRITE $55 7 OPLL-WRITE
128 16 OPLL-WRITE 24 32 OPLL-WRITE
"""
        return source + f": PERF-FRAME ( -- )\n  {change}\n  RUN-FRAME ;\n"
    return source + "1 HALTED !\n: PERF-FRAME ( -- ) RUN-FRAME ;\n"

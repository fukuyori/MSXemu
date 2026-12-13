"""R22 Forth workload budget. No YM2413 sound-accuracy claim. MIT 2026 fukuyori."""
import hashlib
import argparse
import json
import math
from pathlib import Path
import platform
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/r22'
SIGMA = r'C:\Program Files\FORTH Sigma\sigma.exe'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tables():
    OUT.mkdir(parents=True, exist_ok=True)
    text = ''
    for name, values in [('FM-SINE', [round(32767*math.sin(2*math.pi*i/1024)) for i in range(1024)]),
                         ('FM-GAIN', [round(32767*10**(-0.375*i/20)) for i in range(256)])]:
        text += 'CREATE '+name+'\n'
        text += '\n'.join(' '.join(str(v)+' ,' for v in values[j:j+16]) for j in range(0, len(values), 16))+'\n'
    (OUT/'tables.fs').write_text(text, encoding='utf-8')


def execute(name, source):
    script = OUT/(name+'.fs')
    if script.exists():
        raise FileExistsError(script)
    script.write_text(source, encoding='utf-8')
    result = subprocess.run([SIGMA, str(script)], cwd=ROOT, capture_output=True, timeout=180)
    (OUT/(name+'.log')).write_bytes(result.stdout+result.stderr)
    text = result.stdout.decode('utf-8', errors='replace')
    if result.returncode or '<0>' not in text:
        raise RuntimeError(name+': '+text)
    print(name+': '+text.strip(), flush=True)
    return text


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUT)
    OUT = parser.parse_args().output.resolve()
    tables()
    sources = [*sorted((ROOT/'src').glob('*.fs')), *sorted((ROOT/'vendor/forth-sigma').glob('*.fs')),
               ROOT/'bench/fm-budget.fs', ROOT/'bench/fm_budget.py', OUT/'tables.fs']
    before = {p.relative_to(ROOT).as_posix(): sha(p) for p in sources}
    records = {'platform': platform.platform(), 'processor': platform.processor(),
               'base_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
               'sources': before, 'standalone': [], 'games': []}
    common = f'INCLUDE {OUT.as_posix()}/tables.fs\nINCLUDE bench/fm-budget.fs\n'
    for trial in range(3):
        code = 'INCLUDE src/msx.fs\nALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS\n'+common+'''
VARIABLE T0
: MEASURE { mode voices -- }
 mode FM-MODE ! voices FM-VOICES ! FM-RESET 4800 FM-BLOCK
 UTIME DROP T0 ! 480000 FM-BLOCK
 ." RESULT " mode . voices . UTIME DROP T0 @ - . FM-CHECKSUM @ . FM-TICKS @ . CR ;
1 1 MEASURE 1 9 MEASURE 2 9 MEASURE .S BYE
'''
        text = execute(f'standalone-trial-{trial}', code)
        for row in re.findall(r'RESULT\s+([\d -]+)', text):
            mode, voices, us, checksum, ticks = map(int, row.split())
            records['standalone'].append(dict(trial=trial, mode=mode, voices=voices, us=us, checksum=checksum, ticks_including_warmup=ticks))
    cases = [('aleste','msx2','ascii16','international','aleste-actions'),
             ('relics','msx2','ascii8','jp','relics-body-actions'),
             ('rtype','msx2+','ascii16','international','rtype-keyboard-actions')]
    for game, model, mapper, region, state_dir in cases:
        cart = ROOT/f'build/r20/roms/{game}.rom'
        state = ROOT/f'build/r20/{state_dir}/end-direct.mss'
        cart_sha, state_sha = sha(cart), sha(state)
        for native in [0,1]:
            for mode in [0,2]:
                name = f'{game}-native{native}-fm{mode}'
                end = (OUT/(name+'.mss')).as_posix()
                code = 'INCLUDE src/player.fs\nALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS\n'+common+f'''
{1 if model=='msx2' else 2} MACHINE ! {int(region=='jp')} REGION ! LOAD-CBIOS
FALSE MAPPER-AUTO !
{1 if mapper=='ascii8' else 2} MAPPER ! S" {cart.as_posix()}" LOAD-CART MSX-RESET
S" {state.as_posix()}" MSX-LOAD
60 0 DO RUN-FRAME LOOP
S" {state.as_posix()}" MSX-LOAD
{mode} FM-MODE ! 9 FM-VOICES ! FM-RESET
VARIABLE BEGIN-WALL VARIABLE BEGIN-CPU VARIABLE GAME-US VARIABLE FM-US VARIABLE SHOW-US VARIABLE N-SAMPLES
: TRIAL {{ | tick -- }}
 {native} IF HOST-OPEN SOUND-OPEN THEN REBASE
 UTIME DROP BEGIN-WALL ! CPUTIME D+ DROP BEGIN-CPU !
 300 0 DO
  UTIME DROP TO tick RUN-FRAME UTIME DROP tick - GAME-US +!
  PCM# @ N-SAMPLES +!
  UTIME DROP TO tick FM-MODE @ IF PCM# @ FM-MIX-BLOCK THEN UTIME DROP tick - FM-US +!
  1 PLAYER-FRAMES +!
  {native} IF
   PCM PCM# @ 2* ERASE
   SOUND-SEND UTIME DROP TO tick HOST-SHOW UTIME DROP tick - SHOW-US +! PACE
  THEN
 LOOP
 ." RESULT " PLAYER-FRAMES @ . UTIME DROP BEGIN-WALL @ - . CPUTIME D+ DROP BEGIN-CPU @ - .
 GAME-US @ . FM-US @ . SHOW-US @ . N-SAMPLES @ . FM-TICKS @ . FM-CHECKSUM @ .
 AUDIO-GAPS @ . AUDIO-LOST @ . LATE-FRAMES @ .
 {native} IF 2000 WINDOW-PAINT-WAIT 0= PAINT-FAILED ! THEN PAINT-FAILED @ . CR
 CLEANUP S" {end}" MSX-SAVE ;
TRIAL .S BYE
'''
                # Interpretive DO is not portable; put warmup in a word.
                code = code.replace('60 0 DO RUN-FRAME LOOP', ': WARMUP 60 0 DO RUN-FRAME LOOP ; WARMUP')
                text = execute(name, code)
                row = re.search(r'RESULT\s+([\d -]+)', text)
                keys = ['frames','wall_us','cpu_us','game_us','fm_us','show_us','samples','fm_ticks','checksum','gaps','lost','late','paint_failed']
                values = list(map(int, row[1].split()))
                if len(values) != len(keys): raise RuntimeError('Missing metrics')
                record = dict(zip(keys, values), game=game, machine=model, native=native, fm_mode=mode,
                              cart_sha256=cart_sha, start_sha256=state_sha, end_sha256=sha(Path(end)))
                if sha(cart)!=cart_sha or sha(state)!=state_sha: raise RuntimeError('Input changed')
                records['games'].append(record)
                (OUT/'results-partial.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
    records['sources_unchanged'] = before == {p.relative_to(ROOT).as_posix():sha(p) for p in sources}
    records['guest_end_states_equal'] = all(len({r['end_sha256'] for r in records['games'] if r['game']==g})==1 for g,*_ in cases)
    records['native_diagnostics_zero'] = all(not any(r[k] for k in ['gaps','lost','late','paint_failed']) for r in records['games'] if r['native'])
    (OUT/'results.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
    if not records['sources_unchanged'] or not records['guest_end_states_equal']: raise RuntimeError('Source/state mismatch')


if __name__ == '__main__':
    main()

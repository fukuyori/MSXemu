"""R24 sustained 9-voice/512x212 display load, sequential output-mode trials."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
from music_probe import generate

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--frames', type=int, default=600)
    parser.add_argument('--sigma', default=r'C:\Program Files\FORTH Sigma\sigma.exe')
    args = parser.parse_args()
    if not 1 <= args.frames <= 36000: raise ValueError('Invalid frame count')
    out = args.output.resolve()
    generate(out, sustain=True, video=True)
    prefix = (out/'probe.fs').read_text().split('S" '+out.as_posix()+'/pcm.bin"', 1)[0]
    prefix = prefix.replace('INCLUDE src/msx.fs', 'INCLUDE src/player.fs')
    prefix = prefix.replace('ALSO EXTENSION ALSO Z80 ALSO MSX', 'ALSO GRAPHICS ALSO AUDIO ALSO EXTENSION ALSO Z80 ALSO MSX')
    sources = [*sorted((ROOT/'src').glob('*.fs')), *sorted((ROOT/'vendor/forth-sigma').glob('*.fs')),
               ROOT/'bench/music_probe.py', ROOT/'bench/music_modes.py']
    before = {p.relative_to(ROOT).as_posix():sha(p) for p in sources}
    records = {'platform':platform.platform(), 'processor':platform.processor(), 'sources':before,
               'probe_sha256':sha(out/'probe.rom'), 'frames_requested':args.frames,
               'synthetic_audio_silenced_after_mixing':True, 'trials':[]}
    for mode in [0,1,2]:
        stem = (out/f'mode-{mode}').as_posix()
        code = prefix+f'''
: PREHEAT 60 0 DO RUN-FRAME LOOP ; PREHEAT
{int(mode==0)} HEADLESS ! {int(mode==1)} MUTED !
VARIABLE T0 VARIABLE CPU0 VARIABLE WORK-US VARIABLE PART
: R24-TRIAL
 {mode} IF HOST-OPEN SOUND-OPEN THEN REBASE
 UTIME DROP T0 ! CPUTIME D+ DROP CPU0 !
 {args.frames} 0 DO UTIME DROP PART ! RUN-FRAME UTIME DROP PART @ - WORK-US +!
  1 PLAYER-FRAMES +!
  {mode} IF PCM PCM# @ 2* ERASE SOUND-SEND HOST-SHOW PACE THEN
 LOOP
 ." RESULT " PLAYER-FRAMES @ . UTIME DROP T0 @ - . CPUTIME D+ DROP CPU0 @ - . WORK-US @ .
 AUDIO-GAPS @ . AUDIO-LOST @ . LATE-FRAMES @ .
 {mode} IF 2000 WINDOW-PAINT-WAIT 0= PAINT-FAILED ! THEN PAINT-FAILED @ . CR
 CLEANUP S" {stem}.mss" MSX-SAVE
 S" {stem}.fm" W/O BIN CREATE-FILE THROW FILE !
 OPLL-STATE OPLL-STATE# FILE @ WRITE-FILE THROW FILE @ CLOSE-FILE THROW ;
R24-TRIAL .S BYE
'''
        script = out/f'mode-{mode}.fs'
        script.write_text(code, encoding='utf-8')
        result = subprocess.run([args.sigma,str(script)], cwd=ROOT, capture_output=True, timeout=args.frames/10+180)
        (out/f'mode-{mode}.log').write_bytes(result.stdout+result.stderr)
        result.check_returncode()
        match = re.search(rb'RESULT\s+([\d -]+)', result.stdout)
        if not match or b'<0>' not in result.stdout: raise RuntimeError(result.stdout.decode(errors='replace'))
        values = list(map(int,match[1].split()))
        keys = ['frames','wall_us','cpu_us','work_us','gaps','lost','late','paint_failed']
        if len(values)!=len(keys): raise RuntimeError('Missing metrics')
        row = dict(zip(keys,values),mode=mode,end_guest_sha256=sha(Path(stem+'.mss')),end_fm_sha256=sha(Path(stem+'.fm')))
        records['trials'].append(row)
        (out/'results-partial.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
        print(row,flush=True)
    records['sources_unchanged'] = before == {p.relative_to(ROOT).as_posix():sha(p) for p in sources}
    records['guest_and_fm_end_states_exact'] = all(len({r[k] for r in records['trials']})==1 for k in ['end_guest_sha256','end_fm_sha256'])
    records['diagnostics_zero'] = all(not any(r[k] for k in ['gaps','lost','late','paint_failed']) for r in records['trials'])
    (out/'results.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    if not all(records[k] for k in ['sources_unchanged','guest_and_fm_end_states_exact','diagnostics_zero']):
        raise RuntimeError('Trial verification failed; see results.json')


if __name__ == '__main__':
    main()

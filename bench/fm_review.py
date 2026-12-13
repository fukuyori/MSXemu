"""R26 known-signal checks and unchanged production-DSP listening WAVs.

Python orchestrates, analyses and wraps PCM; all synthesis runs in Forth.
Requires NumPy for the test-only FFT. MIT copyright 2026 fukuyori.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RATE = 48000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sigma', default=r'C:\Program Files\FORTH Sigma\sigma.exe')
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT): raise ValueError('Use an output directory inside the checkout')
    out.mkdir(parents=True, exist_ok=False)
    sources = [*sorted((ROOT/'src').glob('*.fs')), *sorted((ROOT/'vendor/forth-sigma').glob('*.fs')), Path(__file__).resolve()]
    before = {p.relative_to(ROOT).as_posix():sha(p) for p in sources}
    code = '''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
2 MACHINE ! MSX-RESET
CREATE R26-BUFFER 400000 ALLOT VARIABLE R26-FILE
: PREP PSG-RESET MUSIC-RESET ;
: FM! { value reg -- } SAMPLE-AT @ MUSIC-TO value reg OPLL-WRITE ;
: AY! { value reg -- } SAMPLE-AT @ ZX-RAW-TO value reg PSG-STORE ;
: GEN { count -- }
 count 0 DO SAMPLE-AT @ ZX-RAW-TO MIX-SAMPLE R26-BUFFER I 2* + ZX-LE! NEXT-SAMPLE LOOP
 R26-BUFFER count 2* R26-FILE @ WRITE-FILE THROW ;
: PURE { mult -- }
 33 0 FM! 32 mult OR 1 FM! 63 2 FM! 0 3 FM!
 0 4 FM! 240 5 FM! 15 6 FM! 15 7 FM! ;
: NOTE { fn block volume -- }
 volume 48 FM! fn 255 AND 16 FM! block 2* fn 8 RSHIFT OR 16 OR 32 FM! ;
: OFF 32 OPLL-R@ 16 INVERT AND 32 FM! ;
: CLOSE R26-FILE @ CLOSE-FILE THROW ;
'''

    def open_pcm(name):
        nonlocal code
        code += f'S" {(out/(name+".pcm")).as_posix()}" W/O BIN CREATE-FILE THROW R26-FILE !\n'

    signals = []
    for block in [2,3,4,5,6]:
        for multiple, register in [(0.5,0),(1,1),(2,2)]:
            name = f'pitch-b{block}-m{register}'
            open_pcm(name)
            code += f'PREP {register} PURE 290 {block} 0 NOTE 192000 GEN OFF 14400 GEN CLOSE\n'
            signals.append(dict(name=name, block=block, multiple=multiple, register=register,
                                expected_hz=290*(2**block)*multiple*(3579545/72)/(2**19)))
    volumes = []
    for volume in [0,1,2,4,8]:
        name = f'volume-{volume}'
        open_pcm(name)
        code += f'PREP 1 PURE 290 4 {volume} NOTE 96000 GEN CLOSE\n'
        volumes.append(dict(name=name, volume=volume))
    open_pcm('reset-silence')
    code += 'PREP 4800 GEN CLOSE\n'
    open_pcm('01-fm-tones')
    for patch in range(1,16):
        code += f'PREP {patch*16} 48 FM! 34 16 FM! 25 32 FM! 28800 GEN OFF 14400 GEN {patch*16+15} 48 FM! 4800 GEN\n'
    code += 'CLOSE\n'
    open_pcm('02-rhythm-chord')
    for mask in [16,8,4,2,1,31]:
        code += f'''PREP 32 22 FM! 80 23 FM! 192 24 FM!
5 38 FM! 5 39 FM! 1 40 FM! 0 54 FM! 0 55 FM! 0 56 FM!
{32+mask} 14 FM! 24000 GEN 32 14 FM! 14400 GEN 255 54 FM! 255 55 FM! 255 56 FM! 9600 GEN
'''
    code += 'PREP\n'
    for ch in range(9):
        fn = [172,217,258][ch%3]
        block = 3+ch//3
        code += f'128 {48+ch} FM! {fn&255} {16+ch} FM! {(block*2)|(fn>>8)|16} {32+ch} FM!\n'
    code += '67200 GEN\n'
    for ch in range(9): code += f'{(3+ch//3)*2|([172,217,258][ch%3]>>8)} {32+ch} FM!\n'
    code += '19200 GEN\n'
    for ch in range(9): code += f'143 {48+ch} FM!\n'
    code += '9600 GEN CLOSE\n'
    open_pcm('03-psg-fm-balance')
    for kind in ['FM','PSG','both']:
        code += 'PREP\n'
        if kind!='PSG': code += '128 48 FM! 34 16 FM! 25 32 FM!\n'
        if kind!='FM': code += '64 0 AY! 1 1 AY! 62 7 AY! 15 8 AY!\n'
        code += '72000 GEN OFF 0 8 AY! 14400 GEN 143 48 FM! 9600 GEN\n'
    code += 'CLOSE\n.\" R26 GENERATED\" CR .S BYE\n'
    script = out/'signals.fs'
    script.write_text(code, encoding='utf-8')
    run = subprocess.run([args.sigma,str(script)], cwd=ROOT, capture_output=True, timeout=300)
    (out/'signals.log').write_bytes(run.stdout+run.stderr)
    run.check_returncode()
    if b'R26 GENERATED' not in run.stdout or b'<0>' not in run.stdout: raise RuntimeError(run.stdout.decode(errors='replace'))

    def samples(name):
        return np.frombuffer((out/(name+'.pcm')).read_bytes(),dtype='<i2').astype(np.float64)

    for row in signals:
        data = samples(row['name'])
        if len(data)!=206400: raise AssertionError((row['name'],len(data)))
        region = data[9600:192000]
        region = region-region.mean()
        spectrum = np.abs(np.fft.rfft(region*np.hanning(len(region))))
        k = int(np.argmax(spectrum[1:])+1)
        left,center,right = np.log(np.maximum(spectrum[k-1:k+2],1e-12))
        fractional = .5*(left-right)/(left-2*center+right)
        row['measured_hz'] = (k+fractional)*RATE/len(region)
        row['error_hz'] = row['measured_hz']-row['expected_hz']
        row['rms'] = float(np.sqrt(np.mean(region**2)))
        tail = data[-4800:]
        row['key_off_tail_rms'] = float(np.sqrt(np.mean(tail**2)))
        if not np.isfinite(row['measured_hz']) or abs(row['error_hz'])>.05 or row['rms']<10 or row['key_off_tail_rms']>2:
            raise AssertionError(row)
    for row in volumes:
        data = samples(row['name'])
        if len(data)!=96000: raise AssertionError((row['name'],len(data)))
        data = data[9600:]
        row['rms'] = float(np.sqrt(np.mean((data-data.mean())**2)))
        if not np.isfinite(row['rms']) or row['rms']<10: raise AssertionError(row)
    for row in volumes:
        row['ratio_to_volume_0'] = row['rms']/volumes[0]['rms']
        row['nominal_3dB_ratio'] = 10**(-3*row['volume']/20)
        if abs(row['ratio_to_volume_0']/row['nominal_3dB_ratio']-1)>.02: raise AssertionError(row)
    reset = samples('reset-silence')
    if len(reset)!=4800 or np.any(reset): raise AssertionError('Invalid reset output')
    listening = []
    for name,seconds in [('01-fm-tones',15),('02-rhythm-chord',8),('03-psg-fm-balance',6)]:
        data = (out/(name+'.pcm')).read_bytes()
        audio = np.frombuffer(data,dtype='<i2').astype(np.int32)
        if len(audio)!=seconds*RATE: raise AssertionError((name,len(audio)))
        clipped = int(np.count_nonzero((audio==32767)|(audio==-32768)))
        if clipped: raise AssertionError((name,clipped))
        path = out/(name+'.wav')
        with wave.open(str(path),'wb') as file:
            file.setnchannels(1);file.setsampwidth(2);file.setframerate(RATE);file.writeframes(data)
        listening.append(dict(name=name,seconds=len(audio)/RATE,peak=int(np.max(np.abs(audio))),clipped=clipped,sha256=sha(path)))
    if before!={p.relative_to(ROOT).as_posix():sha(p) for p in sources}: raise RuntimeError('Source changed')
    result = dict(status='numeric-passed-listening-pending',base_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                  platform=platform.platform(),numpy_version=np.__version__,sigma_version=subprocess.check_output([args.sigma,'--version'],text=True).strip(),
                  sources=before,signals=signals,volumes=volumes,listening=listening,
                  component_test_without_CPU_or_VDP=True,PCM_normalized_or_faded=False)
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(status=result['status'],pitch_cases=len(signals),maximum_pitch_error_hz=max(abs(r['error_hz']) for r in signals),listening=listening),indent=2),flush=True)


if __name__ == '__main__':
    main()

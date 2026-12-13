"""R24 independent native-rate-to-48k reference calculation. MIT 2026 fukuyori."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-exe', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    fixture = json.loads((ROOT/'tests/music-reference.json').read_text())
    address, ticks, events = 0, 0, []
    for cycle, port, value in fixture['events']:
        count = cycle//72+1-ticks
        if count: events.append((count,-1,0)); ticks += count
        if port == 124: address = value
        else: events.append((0,address,value))
    final = (((fixture['samples']-1)*3579545//48000)//72)+1
    while ticks < final:
        count = min(20000, final-ticks)
        events.append((count,-1,0)); ticks += count
    path = out/'events.bin'
    path.write_bytes(b''.join(struct.pack('<iii', *e) for e in events))
    native = out/'native.pcm'
    subprocess.run([str(args.reference_exe.resolve()), str(path), str(native), 'clear-transition'], check=True)
    data = native.read_bytes()
    assert hashlib.sha256(data).hexdigest() == fixture['native_reference_sha256']
    samples = struct.unpack('<'+'h'*ticks, data)
    expected, dc = [], None
    for i in range(fixture['samples']):
        cycle = i*3579545//48000
        index, phase = divmod(cycle,72)
        previous = samples[index-1] if index else 0
        raw = previous+(samples[index]-previous)*phase//72
        if dc is None: dc = raw*65536
        delta = raw*65536-dc
        dc += (delta*317)>>16
        expected.append(max(-32768,min(32767,(delta>>16)>>1)))
    data = struct.pack('<'+'h'*len(expected), *expected)
    assert hashlib.sha256(data).hexdigest() == fixture['pcm_sha256']
    (out/'expected.pcm').write_bytes(data)
    print('Independent 48k reference samples:', len(expected))


if __name__ == '__main__':
    main()

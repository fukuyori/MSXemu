"""Reproduce R23 reference PCM from a local, hash-pinned MIT emu2413 copy."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cc', default='clang')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    inventory = json.loads((ROOT/'docs/R21-results.json').read_text(encoding='utf-8'))['sources']
    for name in ['emu2413.c', 'emu2413.h', 'LICENSE']:
        source = args.reference_dir/name
        if not source.exists(): source = args.reference_dir/('emu2413-'+name)
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != inventory['emu2413-'+name]['sha256']:
            raise ValueError('Reference identity mismatch: '+str(source))
        (out/name).write_bytes(data)
    shutil.copyfile(ROOT/'bench/opll-reference.c', out/'driver.c')
    exe = out/'reference.exe'
    subprocess.run([args.cc, '-O2', '-D_CRT_SECURE_NO_WARNINGS', str(out/'driver.c'), '-o', str(exe)], check=True)
    fixture = json.loads((ROOT/'tests/opll-reference.json').read_text(encoding='utf-8'))
    results = []
    for case in fixture['cases']:
        events = out/(case['name']+'.events')
        events.write_bytes(b''.join(struct.pack('<iii', *e) for e in case['events']))
        actual = {}
        for control in [False, True]:
            pcm = out/(case['name']+('-control' if control else '')+'.pcm')
            subprocess.run([str(exe), str(events), str(pcm), *(['clear-transition'] if control else [])], check=True)
            digest = hashlib.sha256(pcm.read_bytes()).hexdigest()
            expected = case['expected_sha256'] if control else case['unmodified_reference_sha256']
            if digest != expected: raise AssertionError(case['name'])
            actual['control' if control else 'original'] = digest
        results.append(dict(name=case['name'], **actual))
    (out/'results.json').write_text(json.dumps(results, indent=2)+'\n', encoding='utf-8')
    print('Reference traces verified:', len(results))


if __name__ == '__main__':
    main()

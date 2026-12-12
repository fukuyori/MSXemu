"""File identity for diagnostic runs. MIT copyright 2026 fukuyori."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def identify(path):
    path = Path(path).resolve()
    data = path.read_bytes()
    return {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def capture(args, script):
    files = [ROOT / 'play.fs', *sorted((ROOT / 'src').glob('*.fs')),
             *sorted((ROOT / 'vendor/forth-sigma').glob('*.fs')),
             *sorted((ROOT / 'bench').glob('*.fs')), *sorted((ROOT / 'bench').glob('*.py')),
             ROOT / 'firmware/cbios/manifest.json', *sorted((ROOT / 'firmware/cbios').glob('*.rom'))]
    inputs = {'sigma': identify(shutil.which(args.sigma) or args.sigma), 'cart': identify(args.cart)}
    if args.load_state:
        inputs['state'] = identify(args.load_state)
    if args.sequence:
        inputs['sequence'] = identify(args.sequence)
    inputs['script'] = identify(ROOT / script)
    return {'files': {str(p.relative_to(ROOT)): identify(p) for p in files}, 'inputs': inputs}


def rom_identity(cart):
    if cart.suffix.lower() != '.zip':
        return identify(cart)
    with zipfile.ZipFile(cart) as archive:
        members = [m for m in archive.infolist() if not m.is_dir() and Path(m.filename).suffix.lower() in ('.rom', '.mx1')]
        if len(members) != 1:
            raise ValueError('expected exactly one ROM in ZIP')
        data = archive.read(members[0])
        return {'archive': str(cart.resolve()), 'member': members[0].filename,
                'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def git_state():
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT).decode('utf-8', errors='replace').strip()
    return {'head': git('rev-parse', 'HEAD'), 'status': git('status', '--short')}


def verify(result):
    errors = []
    count = 0
    for group in (result['before']['files'], result['before']['inputs'], result['artifacts']):
        for name, expected in group.items():
            count += 1
            try:
                if identify(expected['path']) != expected:
                    errors.append(name + ': file changed')
            except OSError as e:
                errors.append(name + ': ' + str(e))
    if result['before'] != result['after']:
        errors.append('run inputs/sources changed during execution')
    return count, errors


def main():
    import argparse
    p = argparse.ArgumentParser(description='Verify recorded bytes and hashes; this does not rerun a diagnostic.')
    p.add_argument('result', type=Path)
    a = p.parse_args()
    try:
        result = json.loads(a.result.read_text(encoding='utf-8-sig'))
        count, errors = verify(result)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(json.dumps({'error': str(e)}))
        return 1
    print(json.dumps({'entries': count, 'recorded_status': result['status'], 'errors': errors}, ensure_ascii=True, indent=2))
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())

"""Record benchmark inputs without storing local paths. MIT, 2026 fukuyori."""
from hashlib import sha256
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

from evidence import identify


def snapshot(root, sigma, rom, setup):
    """Include the actual workload source, including uncommitted changes."""
    root = Path(root).resolve()
    files = [root / 'firmware/cbios/manifest.json', root / rom]
    for pattern in ('src/*.fs', 'vendor/forth-sigma/*.fs', 'firmware/cbios/*.rom'):
        files.extend(sorted(root.glob(pattern)))
    return {
        'files': {p.relative_to(root).as_posix(): identify(p)['sha256'] for p in files},
        'sigma_sha256': identify(shutil.which(str(sigma)) or sigma)['sha256'],
        'input_sha256': sha256(setup.encode('utf-8')).hexdigest(),
        'harness': {p.name: identify(p)['sha256'] for p in
                    sorted(Path(__file__).parent.glob('perf*.*')) if p.suffix in ('.py', '.fs')},
    }


def environment(sigma):
    return {'os': platform.platform(), 'processor': platform.processor(),
            'python': platform.python_version(),
            'sigma': subprocess.check_output([sigma, '--version'], text=True, timeout=15).strip()}


def start_hash(root, sigma, setup, warmup):
    """Reproduce the timed starting state separately so saving cannot affect timing."""
    root = Path(root).resolve()
    if not isinstance(warmup, int) or not 0 <= warmup <= 36000:
        raise ValueError('invalid warmup')
    (root / 'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root / 'build', prefix='perf-state-') as folder:
        state = Path(folder) / 'start.mss'
        script = Path(folder) / 'init.fs'
        script.write_text(setup + '\n: PERF-PRIME ' + str(warmup) +
                          ' 0 ?DO PERF-FRAME LOOP ; PERF-PRIME\nS" ' +
                          state.relative_to(root).as_posix() + '" MSX-SAVE BYE\n',
                          encoding='utf-8')
        process = subprocess.run([sigma, script.relative_to(root).as_posix()], cwd=root,
                                 capture_output=True, timeout=180, stdin=subprocess.DEVNULL)
        if process.returncode or not state.is_file():
            raise RuntimeError('cannot capture starting MSS: ' +
                               (process.stdout + process.stderr).decode('utf-8', 'replace')[-500:])
        return identify(state)['sha256']

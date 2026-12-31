"""Compare continuous and cross-restored MSX runs, without timing them.

MIT copyright 2026 fukuyori. Compare frames as streams to bound memory use.
"""
import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import threading


ROOT = Path(__file__).resolve().parents[1]


def _program(setup, frames, checkpoint, end, split=None):
    # MSX-LOAD restores the emulated machine; the input driver uses VFRAMES.
    saved = checkpoint.as_posix()
    load = f'S" {saved}" MSX-LOAD' if split is None else ''
    save = f'I 1+ {split} = IF S" {saved}" MSX-SAVE THEN' if split is not None else ''
    return f'''REQUIRE-EXTENSION ALSO EXTENSION
TRUE DIAGNOSTICS-TO-STDERR TRUE STDOUT-BINARY THROW PREVIOUS
{setup}
{load}
: ORACLE-SEND ( a n -- ) STDOUT WRITE-FILE THROW ;
: ORACLE-RUN ( -- )
 {frames} 0 DO
  VFRAMES @ 1+ >R PERF-FRAME R> VFRAMES @ <> IF -24 THROW THEN
  DEPTH IF -4 THROW THEN
  {save}
  PCM# 8 ORACLE-SEND PCM PCM# @ 2* ORACLE-SEND
  ST-ENCODE ST-BUF @ ST-LEN @ ORACLE-SEND ST-FREE
  STDOUT FLUSH-FILE THROW
 LOOP ;
ORACLE-RUN
S" {end.as_posix()}" MSX-SAVE
BYE
'''


@contextmanager
def _stream(root, sigma, tmp, name, source, timeout):
    script = tmp / f'{name}.fs'
    script.write_text(source, encoding='utf-8')
    # Keep diagnostics out of the data stream, and drain no stderr pipe.
    with tempfile.TemporaryFile(dir=tmp) as log:
        proc = subprocess.Popen([str(sigma), str(script)], cwd=root, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=log)
        timer = threading.Timer(timeout, proc.kill)
        timer.start()
        try:
            yield proc.stdout
            if proc.stdout.read(1):
                raise ValueError(f'{name}: trailing output')
            if proc.wait():
                raise RuntimeError(f'{name}: Sigma exited with code {proc.returncode}')
        except Exception as exc:
            if proc.poll() is not None:
                log.seek(0)
                details = log.read(2048).decode('utf-8', errors='replace').strip()
                if details:
                    raise RuntimeError(f'{exc}\n{name}: {details}') from exc
            if not timer.is_alive():
                raise TimeoutError(f'{name}: exceeded {timeout} s') from exc
            raise
        finally:
            timer.cancel()
            proc.kill()
            proc.wait()
            proc.stdout.close()


def _read(stream, size, where):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError(f'{where}: truncated ({len(data)} of {size} bytes)')
    return data


def _frame(stream, where):
    samples, = struct.unpack('<Q', _read(stream, 8, where))
    if not 0 < samples <= 2048:
        raise ValueError(f'{where}: invalid PCM sample count {samples}')
    pcm = _read(stream, 2 * samples, where)
    header = _read(stream, 64, where)
    size, = struct.unpack_from('<I', header, 8)
    if header[:8] not in (b'SIGMSX01', b'SIGMSX02', b'SIGMSX03') or not 64 < size <= 2**21:
        raise ValueError(f'{where}: invalid MSS header')
    return pcm, header + _read(stream, size - 64, where)


def _same(a, b, where, *, mss=False):
    if a == b:
        return
    # Prefer the payload over its derived CRC fields when locating a change.
    start = 64 if mss and a[64:] != b[64:] else 0
    limit = min(len(a), len(b))
    index = next((i for i in range(start, limit) if a[i] != b[i]), limit)
    left = a[index:index+1].hex() or 'EOF'
    right = b[index:index+1].hex() or 'EOF'
    raise AssertionError(f'{where}: byte {index}, expected {left}, got {right}')


def compare(root_a, root_b, sigma, setup, frames=720, split=None, timeout=120):
    """Compare A, B and fresh processes A→B and B→A from a common frame."""
    split = frames // 2 if split is None else split
    if not 0 < split < frames or timeout <= 0:
        raise ValueError('require 0 < split < frames and a positive timeout')
    build = ROOT / 'build'
    build.mkdir(exist_ok=True)
    pcm_bytes = 0
    with tempfile.TemporaryDirectory(dir=build, prefix='oracle-') as directory:
        tmp = Path(directory)
        with ExitStack() as stack:
            streams = {}

            def start(name, root, origin):
                resume = name != origin
                source = _program(setup, frames - split if resume else frames,
                                  tmp / f'{origin}-mid.mss', tmp / f'{name}-end.mss',
                                  None if resume else split)
                streams[name] = stack.enter_context(_stream(root, sigma, tmp, name, source, timeout))

            start('A', root_a, 'A')
            start('B', root_b, 'B')
            for number in range(1, frames + 1):
                if number == split + 1:
                    for origin in ('A', 'B'):
                        _same(state, (tmp / f'{origin}-mid.mss').read_bytes(),
                              f'frame {split} {origin} saved MSS', mss=True)
                    start('A-to-B', root_b, 'A')
                    start('B-to-A', root_a, 'B')
                pcm, state = _frame(streams['A'], f'frame {number} A')
                pcm_bytes += len(pcm)
                for name, stream in streams.items():
                    if name == 'A':
                        continue
                    where = f'frame {number} {name}'
                    other_pcm, other_state = _frame(stream, where)
                    _same(pcm, other_pcm, where + ' PCM')
                    _same(state, other_state, where + ' MSS', mss=True)
        for name in streams:
            _same(state, (tmp / f'{name}-end.mss').read_bytes(),
                  f'frame {frames} {name} saved MSS', mss=True)
        return {'frames': frames, 'split': split, 'pcm_bytes': pcm_bytes,
                'runs': list(streams), 'end_mss_sha256': hashlib.sha256(state).hexdigest()}


def main():
    from perf_inputs import CASES, setup

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=CASES, required=True)
    parser.add_argument('--root-a', type=Path, default=ROOT)
    parser.add_argument('--root-b', type=Path, default=ROOT)
    parser.add_argument('--sigma', default='sigma')
    parser.add_argument('--frames', type=int, default=720)
    parser.add_argument('--split', type=int)
    parser.add_argument('--timeout', type=float, default=120)
    args = parser.parse_args()
    report = compare(args.root_a, args.root_b, args.sigma, setup(args.case),
                     args.frames, args.split, args.timeout)
    print(json.dumps({'case': args.case, **report}))


if __name__ == '__main__':
    main()

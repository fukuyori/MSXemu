"""Measure current PCM partial acceptance with bounded, silent producers.

No game, video, output-device settings, or production audio code changes.
MIT copyright 2026 fukuyori.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sigma', default=r'C:\Program Files\FORTH Sigma\sigma.exe')
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT):
        raise ValueError('Output must be inside the checkout')
    out.mkdir(parents=True, exist_ok=False)
    files = [ROOT/'bench/pcm-backpressure.fs', Path(__file__),
             *sorted((ROOT/'src').glob('*.fs')), Path(args.sigma)]
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    command = [args.sigma, 'bench/pcm-backpressure.fs']
    p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=20)
    text = p.stdout+p.stderr
    (out/'run.log').write_text(text, encoding='utf-8')
    pattern = r'MODE=\s*(\d+) unique=\s*(\d+) accepted=\s*(\d+) unwritten=\s*(\d+) attempts=\s*(\d+) peak=\s*(\d+) elapsed-us=\s*(\d+)'
    summaries = [dict(zip(['mode', 'unique', 'accepted', 'unwritten', 'attempts', 'peak', 'elapsed_us'],
                          map(int, m))) for m in re.findall(pattern, text)]
    rows = [list(map(int, line.split())) for line in text.splitlines()
            if re.fullmatch(r'(?:\d+\s+){7}\d+\s*', line)]
    unchanged = all(hashlib.sha256(Path(q).read_bytes()).hexdigest() == h for q, h in before.items())
    result = dict(command=command, returncode=p.returncode, summaries=summaries,
                  row_count=len(rows), sources_and_runtime_sha256=before,
                  sources_and_runtime_unchanged=unchanged,
                  scope='Controlled current API saturation, not the original Relics failure; accepted is not physical playback')
    (out/'results.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    assert p.returncode == 0 and '<0>' in text, text[-1500:]
    assert unchanged and len(summaries) == 2
    for summary in summaries:
        mode = summary['mode']
        subset = [r for r in rows if r[0] == mode]
        assert len(subset) == summary['attempts']
        assert [r[7] for r in subset] == list(range(len(subset)))
        assert sum(r[2] for r in subset) == summary['accepted']
        assert summary['unique'] == 80100
        assert summary['unwritten'] == 80100-summary['accepted']
        assert all(0 <= r[2] <= r[1] and 0 <= r[3] <= 8192 and 0 <= r[4] <= 8192 for r in subset)
    assert summaries[0]['mode'] == 0 and summaries[0]['unwritten'] > 0
    assert summaries[1]['mode'] == 1 and summaries[1]['unwritten'] == 0
    assert sum(r[1] for r in rows if r[0] == 0) == 80100
    assert any(0 < r[2] < r[1] for r in rows)
    result.update(status='passed-controlled-api-check', original_Relics_failure_reproduced=False,
                  accepted_samples_are_not_a_playback_confirmation=True)
    (out/'results.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    main()

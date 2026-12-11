"""Native display + PCM soak, with immutable source hashes and elapsed timing."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import time
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--seconds',type=int,default=600)
p.add_argument('--sigma',default=r'C:\Program Files\FORTH Sigma\sigma.exe')
a=p.parse_args()
if a.seconds<=0:raise SystemExit('seconds must be positive')
out=ROOT/'build/soak';out.mkdir(parents=True,exist_ok=True)
files=[ROOT/'play.fs',*sorted((ROOT/'src').glob('*.fs')),*sorted((ROOT/'vendor/forth-sigma').glob('*.fs'))]
def hashes():return {str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
before=hashes();frames=math.ceil(a.seconds*3579545/59736)
cmd=[a.sigma,'play.fs','--cart','build/fixtures/demo.rom','--frames',str(frames)]
print('Starting native soak:',frames,'frames,',a.seconds,'seconds',flush=True)
start=time.perf_counter()
r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=a.seconds*2+60)
elapsed=time.perf_counter()-start
text=r.stdout+r.stderr
(out/'native.log').write_text(text,encoding='utf8')
result={'command':cmd,'platform':platform.platform(),'processor':platform.processor(),'seconds_requested':a.seconds,'seconds_elapsed':elapsed,'frames':frames,'expected_seconds':frames*59736/3579545,'returncode':r.returncode,'sources_unchanged':before==hashes(),'sources_sha256':before,'fixture_sha256':hashlib.sha256((ROOT/'build/fixtures/demo.rom').read_bytes()).hexdigest(),'output':text}
(out/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(text,flush=True)
if r.returncode or not result['sources_unchanged'] or f'Frames: {frames}' not in text:raise SystemExit(1)

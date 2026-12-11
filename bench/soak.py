"""Native display + PCM soak, with immutable source hashes and elapsed timing."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import subprocess
import time
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--seconds',type=int,default=600)
p.add_argument('--sigma',default=r'C:\Program Files\FORTH Sigma\sigma.exe')
p.add_argument('--machine', choices=['msx1','msx2','msx2+'], default='msx1')
p.add_argument('--cart', help='diagnostic ROM; default selects the generated fixture for the machine')
p.add_argument('--output', type=Path, help='result directory; default is build/soak[-machine]')
a=p.parse_args()
if a.seconds<=0:raise SystemExit('seconds must be positive')
out=a.output or ROOT/('build/soak' if a.machine=='msx1' else 'build/soak-'+a.machine.replace('+','plus'))
out.mkdir(parents=True,exist_ok=True)
fixture=a.cart or {'msx1':'build/fixtures/demo.rom','msx2':'build/fixtures/msx2-demo.rom','msx2+':'build/fixtures/msx2plus-demo.rom'}[a.machine]
fixture_before=hashlib.sha256((ROOT/fixture).read_bytes()).hexdigest()
files=[ROOT/'play.fs',*sorted((ROOT/'src').glob('*.fs')),*sorted((ROOT/'vendor/forth-sigma').glob('*.fs'))]
def hashes():return {str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
before=hashes();frames=math.ceil(a.seconds*3579545/59736)
cmd=[a.sigma,'play.fs','--machine',a.machine,'--cart',fixture,'--frames',str(frames)]
print('Starting native soak:',frames,'frames,',a.seconds,'seconds',flush=True)
start=time.perf_counter()
try:
    r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=a.seconds*2+60)
except subprocess.TimeoutExpired as e:
    def decoded(value):return value.decode('utf8',errors='replace') if isinstance(value,bytes) else value or ''
    r=subprocess.CompletedProcess(cmd,124,decoded(e.stdout),decoded(e.stderr)+'\nSoak timed out; incomplete run.\n')
elapsed=time.perf_counter()-start
text=r.stdout+r.stderr
(out/'native.log').write_text(text,encoding='utf8')
metrics=re.search(r'Frames:\s*(\d+)\s+CPU cycles:\s*(\d+)\s+Audio gaps/lost:\s*(\d+)\s+(\d+)\s+Late frames:\s*(\d+)',text)
paint=re.search(r'Paint wait failed:\s*(\d+)',text)
healthy=bool(metrics and paint and int(metrics[1])==frames and all(int(metrics[i])==0 for i in [3,4,5]) and int(paint[1])==0)
result={'command':cmd,'machine':a.machine,'platform':platform.platform(),'processor':platform.processor(),'seconds_requested':a.seconds,'seconds_elapsed':elapsed,'frames':frames,'expected_seconds':frames*59736/3579545,'returncode':r.returncode,'sources_unchanged':before==hashes(),'sources_sha256':before,'fixture_sha256':fixture_before,'fixture_unchanged':fixture_before==hashlib.sha256((ROOT/fixture).read_bytes()).hexdigest(),'metrics_healthy':healthy,'output':text}
(out/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(text,flush=True)
if r.returncode or not result['sources_unchanged'] or not result['fixture_unchanged'] or not healthy:raise SystemExit(1)

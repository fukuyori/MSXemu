"""Record logical gameplay inputs, checkpoints and exact state/PCM restoration.

MIT copyright 2026 fukuyori. Sigma runs the game; Python only orchestrates and
encodes its RGB buffer as PNG. Commercial ROMs and captures stay outside Git.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
MODELS={'msx2':1,'msx2+':2}
MAPPERS={'normal':0,'ascii8':1,'ascii16':2,'konami':3}


def identity(path):
    data=path.read_bytes();return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def literal(path):
    value=path.resolve().as_posix()
    if '"' in value or any(ord(c)<32 for c in value):raise ValueError('Unsupported path')
    return value


def commands(events):
    result=[]
    for c in events:
        lines=['KEYROWS 16 255 FILL JOYS 2 255 FILL']
        for row,value in c.get('keys',{}).items():lines.append(f'{value} KEYROWS {int(row)} + C!')
        lines += [f"{c.get('joy1',255)} JOYS C! {c.get('joy2',255)} JOYS 1+ C!",f"{c['frames']} R20-FRAMES"]
        result.append('\n'.join(lines))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cart',type=Path,required=True);parser.add_argument('--machine',choices=MODELS,required=True)
    parser.add_argument('--mapper',choices=MAPPERS,required=True);parser.add_argument('--region',choices=('international','jp'),default='international')
    parser.add_argument('--load-state',type=Path);parser.add_argument('--sequence',type=Path,required=True)
    parser.add_argument('--verify',action='store_true');parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--sigma',default=r'C:\Program Files\FORTH Sigma\sigma.exe');a=parser.parse_args()
    events=json.loads(a.sequence.read_text(encoding='utf-8'))
    if not isinstance(events,list) or not events:raise ValueError('Empty input sequence')
    for c in events:
        if set(c)-{'name','frames','keys','joy1','joy2'}:raise ValueError('Unsupported event fields')
        if type(c['frames']) is not int or not 1<=c['frames']<=20000:raise ValueError('Invalid frame count')
        for row,value in c.get('keys',{}).items():
            if not str(row).isdecimal() or not 0<=int(row)<16 or type(value) is not int or not 0<=value<=255:raise ValueError('Invalid matrix row')
        if any(type(c.get(k,255)) is not int or not 0<=c.get(k,255)<=255 for k in ('joy1','joy2')):raise ValueError('Invalid joystick byte')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);prefix=literal(out)
    source={p.relative_to(ROOT).as_posix():identity(p) for p in sorted((ROOT/'src').glob('*.fs'))}
    inputs={'cart':identity(a.cart),'sequence':identity(a.sequence)}
    if a.load_state:inputs['load_state']=identity(a.load_state)
    (out/'sequence.json').write_text(json.dumps(events,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    setup=f'''INCLUDE src/msx.fs
ALSO EXTENSION ALSO Z80 ALSO MSX DEFINITIONS
{MODELS[a.machine]} MACHINE ! {int(a.region=='jp')} REGION ! LOAD-CBIOS
{MAPPERS[a.mapper]} MAPPER ! S" {literal(a.cart)}" LOAD-CART MSX-RESET
'''
    utility=f'''
VARIABLE R20-PCM
: R20-FRAMES 0 ?DO RUN-FRAME PCM PCM# @ 2* R20-PCM @ WRITE-FILE THROW LOOP ;
: R20-DUMP {{ address size name len -- }} name len W/O BIN CREATE-FILE THROW >R
 address size R@ WRITE-FILE THROW R> CLOSE-FILE THROW ;
CREATE R20-RAM 16384 ALLOT
: R20-READ-RAM 16384 0 DO 49152 I + MM-READ R20-RAM I + C! LOOP ;
'''
    def snapshot(stem):
        return f'''S" {prefix}/{stem}.mss" MSX-SAVE
RGB-PICTURE RGB-PICTURE# S" {prefix}/{stem}.rgb" R20-DUMP
PICTURE 108544 S" {prefix}/{stem}.indexed" R20-DUMP
R20-READ-RAM R20-RAM 16384 S" {prefix}/{stem}.ram" R20-DUMP
." CHECK {stem} " VFRAMES @ . CYCLES @ . R.PC @ . 2 VR@ . 9 VR@ . 23 VR@ . CR
'''
    body=setup+utility
    if a.load_state:body+=f'S" {literal(a.load_state)}" MSX-LOAD\n'
    body+='KEYROWS 16 255 FILL JOYS 2 255 FILL\n'+snapshot('start')
    body+=f'S" {prefix}/direct.pcm" W/O BIN CREATE-FILE THROW R20-PCM !\n'
    cmds=commands(events)
    for i,c in enumerate(events):body+=cmds[i]+'\n'+snapshot(f'checkpoint-{i:02d}')
    body+=f'R20-PCM @ CLOSE-FILE THROW S" {prefix}/end-direct.mss" MSX-SAVE\n'
    if a.verify:
        body+=f'S" {prefix}/start.mss" MSX-LOAD S" {prefix}/restored.pcm" W/O BIN CREATE-FILE THROW R20-PCM !\n'
        body+='\n'.join(cmds)+f'\nR20-PCM @ CLOSE-FILE THROW S" {prefix}/end-restored.mss" MSX-SAVE\n'
    body+='." R20 DONE" CR .S BYE\n'
    script=out/'run.fs';script.write_text(body,encoding='utf-8')
    def execute(file,log):
        started=time.perf_counter();p=subprocess.run([a.sigma,str(file)],cwd=ROOT,capture_output=True,timeout=600)
        log.write_bytes(p.stdout+p.stderr)
        if p.returncode or b'R20 DONE' not in p.stdout:raise RuntimeError(f'Sigma failed; see {log}')
        return time.perf_counter()-started
    result={'machine':a.machine,'mapper':a.mapper,'region':a.region,'inputs':inputs,'events':events,'source':source,'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'status':'running'}
    try:
        result['seconds']=execute(script,out/'run.log')
        if a.verify:
            assert (out/'end-direct.mss').read_bytes()==(out/'end-restored.mss').read_bytes()
            assert (out/'direct.pcm').read_bytes()==(out/'restored.pcm').read_bytes()
            other=out/'other-process.fs'
            other.write_text(setup+utility+f'S" {prefix}/start.mss" MSX-LOAD S" {prefix}/process.pcm" W/O BIN CREATE-FILE THROW R20-PCM !\n'+'\n'.join(cmds)+f'\nR20-PCM @ CLOSE-FILE THROW S" {prefix}/end-process.mss" MSX-SAVE\n." R20 DONE" CR .S BYE\n',encoding='utf-8')
            result['other_process_seconds']=execute(other,out/'process.log')
            assert (out/'end-direct.mss').read_bytes()==(out/'end-process.mss').read_bytes()
            assert (out/'direct.pcm').read_bytes()==(out/'process.pcm').read_bytes()
            result['state_and_PCM_same_and_other_process_exact']=True
        from PIL import Image
        for f in out.glob('*.rgb'):
            Image.frombytes('RGB',(512,212),f.read_bytes(),'raw','BGRX').save(f.with_suffix('.png'))
        assert source=={p.relative_to(ROOT).as_posix():identity(p) for p in sorted((ROOT/'src').glob('*.fs'))}
        assert inputs['cart']==identity(a.cart) and inputs['sequence']==identity(a.sequence)
        if a.load_state:assert inputs['load_state']==identity(a.load_state)
        result['inputs_and_product_unchanged']=True;result['status']='passed'
    except Exception as error:
        result['status']='failed';result['error']=str(error);raise
    finally:
        result['artifacts']={p.name:identity(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='result.json'}
        (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'checkpoints':len(events),'frames':sum(e['frames'] for e in events),'verify':a.verify,'seconds':result['seconds']},indent=2))


if __name__=='__main__':main()

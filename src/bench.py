"""Run one process at a time. Keep per-trial wall times, stderr and last outputs."""
import argparse
import os
import json
from pathlib import Path
import subprocess as sp
from frames import IDS, CACHE, OUT

RESUME=False

RATES = (50,100,150,200,230,250)
MODES = {'opj24':('opj',24,1), 'kdu24':('kdu',24,1), 'cpu24':('cpu',24,1),
         'cuda3':('cuda',1,3),'vk3':('vulkan',1,3),
         'cuda1':('cuda',1,1),'vk1':('vulkan',1,1),
         'opj1':('opj',1,1),'kdu1':('kdu',1,1),'cpu1':('cpu',1,1),
         'opj12':('opj',12,1), 'kdu12':('kdu',12,1), 'cpu12':('cpu',12,1),
         'cpu24x2':('cpu',24,2), 'cuda6':('cuda',1,6),'vk6':('vulkan',1,6)}
MAIN = list(MODES)[:5]
if os.environ.get('CPU_ONLY')=='1':
    MODES={m:v for m,v in MODES.items() if v[0] not in ('cuda','vulkan')}
    MAIN=[m for m in MAIN if m in MODES]
def folder(k,rate):
    return CACHE / f"{k}k/{rate}"

def job(op, mode, k, rate, *, reduce=0, style=-1, count=len(IDS), trials=3, loops=None):
    backend,threads,slots = MODES[mode]
    if loops is None:
        loops = 4 if backend in ('vulkan','cuda') else 1
    base = folder(k,rate)
    enc = op=='enc'
    src = base.parent/'ref' if enc else base/'enc-opj24'
    dest = base / f'{op}-{mode}'
    if reduce: dest = base / f'dec-{mode}-r{reduce}'
    if style>=0:
        dest = base / f'{op}-style{style}'
        if not enc: src = base/f'enc-style{style}'
    cmd = list(map(str,['.cache/worker',op,backend,threads,slots,k,rate,style,reduce,
                        trials,loops,src,dest,count]))
    if RESUME and ((dest/'timing.json').exists() or (dest/'failed.json').exists()):
        return
    for file in ('timing.json','failed.json'):
        (dest/file).unlink(missing_ok=True)
    print(dest,flush=True)
    attempts=[loops]
    if enc and backend in ('cuda','vulkan') and k==4:
        attempts+=[1]
    for loops in attempts:
        cmd[10]=str(loops)
        proc=sp.run(cmd,capture_output=True,text=True,timeout=600)
        if not proc.returncode: break
        print(proc.stderr,flush=True)
        with (OUT/'failures.jsonl').open('a') as log:
            print(json.dumps(dict(command=cmd,output=proc.stdout,error=proc.stderr)),file=log)
    else:
        if backend not in ('cuda','vulkan') or not enc:
            raise RuntimeError(f'{cmd}\n{proc.stderr}')
        dest.mkdir(exist_ok=True,parents=True)
        (dest/'failed.json').write_text(json.dumps(cmd))
        return
    times = [int(t) for t in proc.stdout.splitlines()]
    if len(times)!=trials: raise RuntimeError(proc.stdout)
    result = dict(mode=mode,k=k,mbps=rate,operation=op,style=style,reduce=reduce,
                  frames=count*loops,ns=times,command=cmd,log=proc.stderr.strip())
    (dest/'timing.json').write_text(json.dumps(result,indent=2)+'\n')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('suite',choices=['main','secondary','styles','all'],default='all',nargs='?')
    parser.add_argument('--modes',choices=MODES,nargs='+',default=list(MODES))
    global RESUME
    parser.add_argument('--resume',action='store_true',help='Reuse completed jobs in this corpus')
    args=parser.parse_args()
    RESUME=args.resume
    if args.suite in ('main','all'):
        for k in (2,4):
            for rate in RATES:
                for mode in args.modes:
                    if mode not in MAIN and rate!=230: continue
                    job('enc',mode,k,rate)
                    job('dec',mode,k,rate)
    if args.suite in ('secondary','all'):
        for k in (2,4):
            for r in (1,2):
                for mode in MAIN: job('dec',mode,k,230,reduce=r)
    if args.suite in ('styles','all'):
        for style in range(65):
            rate=150 if style!=64 else 0
            for op in ('enc','dec'):
                job(op,'opj24',2,rate,style=style,count=1)
if __name__=='__main__': main()

"""Verify saved streams and score new Flat encodes, with optional waiting for encoder jobs."""
import argparse, csv, json, os, sys,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import mean
from encode import RATES,MODES,GROUPS,source,key,sha
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'flat')]
os.environ['J2K_FLAT']='1'
from score import score_one,component_sizes,SIZES,LIMIT
from raster import inspect_siz
CACHE=Path('.cache/quality-rates')
OUT=Path('rates/results')
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def write(p,rows):
    with open(p,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def entries():
    for k in (2,4):
        for rate in RATES:
            for mode in MODES:
                for group in GROUPS:
                    yield group,k,rate,mode
def samples(args):
    group,k,rate,mode=args
    origin=source(k,rate,mode)
    name=key(*args)
    if origin=='Flat':
        base=Path('flat/.cache')/('camera' if group=='camera' else '')/f'{k}k'/str(rate)/f'enc-{mode}'
        old={int(r['frame']):r for r in read(f'flat/results/{group}/quality.csv') if r['k']==str(k) and r['mode']==mode and r['mbps']==str(rate) and r['style']=='-1'}
    elif origin=='GPU retest':
        host='rtx' if mode=='cuda3' else 'amd'
        job=f'{group}-{k}-{rate}-3-enc'
        base=Path('.cache/gpu-fix')/('rtx' if host=='rtx' else 'i7/amd')/job
        old={int(r['frame']):r for r in read(f'gpu_fix/results/{host}-encodes.csv') if r['name']==job}
    else:
        base=CACHE/name
        info=json.loads((base/'done.json').read_text())
        assert info['args'][1]==MODES[mode] and info['args'][4:6]==[str(k),str(rate)]
        assert 'fallback' not in info['device'].lower()
    frames=[r for r in json.loads(Path(f'flat/results/{group}/inputs.json').read_text()) if r['profile']==k]
    assert len(frames)==6
    for frame in frames:
        i=frame['index']
        path=base/f'{i}.j2c'
        check=old[frame['frame']] if origin!='new' else None
        digest=check['sha256'] if check else info['sha256'][i]
        assert sha(path)==digest,path
        yield (args,frame,path,check,digest)
def measure(task):
    args,frame,path,check,digest=task
    group,k,rate,mode=args
    buf=path.read_bytes()
    inspect_siz(buf,SIZES[k],True)
    comp,full=component_sizes(buf,k)
    ref=CACHE/'input'/group/str(k)/f"{frame['index']}.xyz"
    if not check:
        save=CACHE/(digest+'.json')
        if save.exists():
            check=json.loads(save.read_text())
        else:
            check=score_one((path,ref,None,k,-1))
            save.write_text(json.dumps(check))
    return dict(group=group,scene=frame['scene'],frame=frame['frame'],k=k,mbps=rate,mode=mode,
        origin=source(k,rate,mode),bytes=len(buf),sha256=digest,base_peak=comp,full_peak=full,
        valid=str(check['jpylyzer'])=='True',cinema_check=str(check['cinema_check'])=='True',
        errors=check['errors'],psnr_db=float(check['psnr_db']),ssim_y=float(check['ssim_y']))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--wait',action='store_true')
    parser.add_argument('--workers',type=int,default=5)
    args=parser.parse_args()
    for group in GROUPS:
        for frame in json.loads(Path(f'flat/results/{group}/inputs.json').read_text()):
            k=frame['profile']
            assert sha(CACHE/'input'/group/str(k)/f"{frame['index']}.xyz")==frame['xyz_sha256']
    pending=list(entries())
    rows=[]
    with ProcessPoolExecutor(args.workers) as pool:
        started=time.monotonic()
        while pending:
            ready=[t for t in pending if source(*t[1:])!='new' or (CACHE/key(*t)/'done.json').exists()]
            if not ready:
                if not args.wait or time.monotonic()-started>1800:raise RuntimeError(pending)
                time.sleep(3)
                continue
            for job in ready:
                items=list(pool.map(measure,samples(job)))
                rows.extend(items)
                pending.remove(job)
                print(len(rows),key(*job),round(mean(t['psnr_db'] for t in items),3),flush=True)
            write(CACHE/'progress.csv',rows)
    rows.sort(key=lambda r:(r['k'],r['mbps'],r['mode'],r['group'],r['frame']))
    assert len(rows)==1080
    write(OUT/'per-frame.csv',rows)
    assert all(r['valid'] and r['bytes']<=LIMIT and r['base_peak']<=1041666 and r['psnr_db']>0 and 0<=r['ssim_y']<=1 for r in rows)
    summary=[]
    for k in (2,4):
        for rate in RATES:
            for mode in MODES:
                group=[r for r in rows if (r['mode'],r['k'],r['mbps'])==(mode,k,rate)]
                assert len({t['scene'] for t in group})==len(group)==12
                summary.append(dict(k=k,mbps=rate,mode=mode,origin=group[0]['origin'],n=12,
                    actual_mbps=round(mean(r['bytes'] for r in group)*192/1e6,5),
                    psnr_db=round(mean(r['psnr_db'] for r in group),7),ssim_y=round(mean(r['ssim_y'] for r in group),9),
                    flags=sum(not r['cinema_check'] for r in group)))
    write(OUT/'summary.csv',summary)
    print('Finished',len(rows),'streams,',sum(r['origin']=='new' for r in rows),'new,',sum(t['flags'] for t in summary),'flags.')
if __name__=='__main__':main()

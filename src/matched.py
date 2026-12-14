"""Directly compare Kakadu to each other saved output at nearly identical size."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
from pathlib import Path
import subprocess as sp
from compare import Comparison, MAIN, save
from score import score_one
import os

BASE=Path('.cache/matched')

def trial(group,k,i,target):
    root=Path('.cache/camera' if group=='camera' else '.cache')
    ref=root/f'{k}k/ref/{i}.xyz'
    dest=BASE/group/str(k)/str(i)/str(target)
    dest.mkdir(parents=True,exist_ok=True)
    link=dest/'0.xyz'
    if not link.exists():link.symlink_to(ref.resolve())
    budget=target
    attempts=[]
    for j in range(3):
        cmd=[os.environ.get('J2K_WORKER','.cache/worker'),'enc','kdu','24','1',str(k),'230',
             '-1','0','1','1',str(dest),str(dest/str(j)),'1','--bytes',str(budget)]
        path=dest/str(j)/'0.j2c'
        sp.run(cmd,capture_output=True,check=True)
        error=path.stat().st_size-target
        attempts.append((abs(error),j,budget,path))
        if abs(error)<=8: break
        budget-=error
    # Use only absolute byte error, before seeing any quality scores.
    _,_,budget,path=min(attempts)
    if os.environ.get('J2K_FLAT')=='1':
        from frames import SIZES
        from raster import inspect_siz
        with path.open('rb') as f: inspect_siz(f.read(51),SIZES[k],True)
    return budget,path,ref

def main():
    a=Comparison()
    output=[]
    jobs={}
    for r in a.inputs:
        group,i,k,number=r['corpus'],r['index'],r['profile'],r['frame']
        for mode in MAIN:
            if mode=='kdu24':continue
            if (group,number,k,230,mode) not in a.samples:continue
            base=a.samples[group,number,k,230,mode]
            n=int(base['bytes'])
            key=(group,k,i,n)
            if key not in jobs: jobs[key]=trial(*key)
            budget,path,ref=jobs[key]
            output.append((key,dict(corpus=group,frame=number,scene=a.source[group,number],k=k,mode=mode,
                bytes=n,target_bytes=budget,kakadu_bytes=path.stat().st_size,
                byte_delta=path.stat().st_size-n,sha256=base['sha256'],
                kakadu_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                psnr_db=float(base['psnr_db']),ssim_y=float(base['ssim_y']))))
    print('Scoring',len(jobs),'matched re-encodes',flush=True)
    tasks=[(path,ref,None,key[1],-1) for key,(_,path,ref) in jobs.items()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        scores=dict(zip(jobs,pool.map(score_one,tasks)))
    for key,row in output:
        q=scores[key]
        row.update(kakadu_psnr_db=q['psnr_db'],kakadu_ssim_y=q['ssim_y'],
            gain_db=round(q['psnr_db']-row['psnr_db'],6),gain_ssim=round(q['ssim_y']-row['ssim_y'],8),
            jpylyzer=q['jpylyzer'],cinema_check=q['cinema_check'],errors=q['errors'])
    save('matched_encodes',[row for _,row in output])

if __name__=='__main__':main()

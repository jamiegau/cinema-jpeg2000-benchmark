"""Check saved GPU jobs against the original Flat masters and OpenJPEG decodes."""
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
FLAT=PROJECT/'flat'
sys.path[:0]=[str(PROJECT/'src'),str(FLAT)]
os.environ['J2K_FLAT']='1'
import numpy as np
from score import pixels, score_one, component_sizes, LIMIT, SIZES
from raster import inspect_siz

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def save(name,rows):
    with (Path(os.environ.get('GAIL_RESULTS',HERE/'results'))/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def check(task):
    row,frame,root,ref,baseline=task
    idx=frame['index']
    k=int(row['k'])
    data=dict(name=row['name'],index=idx,scene=frame['scene'],frame=frame['frame'])
    out=root/row['name']
    if row['direction']=='dec':
        gpu=pixels(out/f'{idx}.xyz',k)
        expected=pixels(ref/f"dec-opj24/{idx}.xyz",k)
        delta=np.abs(np.subtract(gpu,expected,dtype=np.int16))
        return dict(**data,max_delta=int(delta.max()),mean_delta=round(float(delta.mean()),7))
    path=out/f'{idx}.j2c'
    buf=path.read_bytes()
    inspect_siz(buf,SIZES[k],True)
    base,full=component_sizes(buf,k)
    q=score_one((path,ref.parent/'ref'/f'{idx}.xyz',None,k,-1))
    return dict(**data,bytes=len(buf),over_cap=len(buf)>LIMIT,base_peak=base,full_peak=full,
                sha256=hashlib.sha256(buf).hexdigest(),**q,
                vs_kakadu_db=round(q['psnr_db']-float(baseline['psnr_db']),6))

def main():
    root=Path(sys.argv[1]).resolve()
    tag=root.name
    rows=list(csv.DictReader((root/'jobs.csv').open()))
    assert len(rows)==28, 'Expected a full GPU sweep'
    tasks=[]
    seen=set()
    for r in rows:
        group=r['group']
        k,rate=int(r['k']),int(r['rate'])
        assert r['ok']=='True' and r['device'] and float(r['fps'])>0,r
        assert r['name'] not in seen
        seen.add(r['name'])
        assert abs(statistics.median(int(r['batch'])*1e9/int(r[key]) for key in ['t1_ns','t2_ns','t3_ns'])-float(r['fps']))<.00006
        ref=FLAT/'.cache'/('camera' if group=='camera' else '')/f'{k}k'/str(rate)
        results=FLAT/'results'/group
        q={(t['mode'],int(t['frame'])):t for t in csv.DictReader((results/'quality.csv').open())
           if int(t['k'])==k and int(t['mbps'])==rate and t['style']=='-1'}
        frames=[t for t in json.loads((results/'inputs.json').read_text()) if t['profile']==k]
        assert len(frames)==6
        for frame in frames:
            idx=frame['index']
            if r['direction']=='dec':
                assert digest(ref/'enc-opj24'/f'{idx}.j2c')==q['opj24',frame['frame']]['sha256']
            tasks.append((r,frame,root,ref,q['kdu24',frame['frame']]))
    with ProcessPoolExecutor(5) as pool:
        results=list(pool.map(check,tasks))
    enc=[r for r in results if 'bytes' in r]
    dec=[r for r in results if 'max_delta' in r]
    save(tag+'-jobs.csv',rows)
    if enc: save(tag+'-encodes.csv',enc)
    if dec: save(tag+'-decodes.csv',dec)
    print(tag,len(rows),'jobs',sum(int(r['fallbacks']) for r in rows),'fallbacks')
    print('Encodes',len(enc),'QC flags',sum(not r['cinema_check'] for r in enc),
          'over limit',sum(r['over_cap'] for r in enc),'invalid',sum(not r['jpylyzer'] for r in enc))
    print('Decoder checks',len(dec),'maximum difference',max((r['max_delta'] for r in dec),default=None))
    assert all(r['jpylyzer'] and r['cinema_check'] and r['base_peak']<=1041666 and not r['over_cap'] for r in enc)
    assert all(r['max_delta']<=1 for r in dec)
    assert all(r['fallbacks']=='0' for r in rows)
if __name__=='__main__': main()

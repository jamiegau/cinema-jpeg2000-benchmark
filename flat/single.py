"""Independent quality-only test of 4K Flat CUDA with a fresh gail-enc process per shot."""
import json,subprocess as sp
from pathlib import Path
import hashlib,tempfile,time
from concurrent.futures import ProcessPoolExecutor
from compare import OUT,save
from raster import inspect_siz
from score import score_one
from frames import SIZES,FLAT

def main():
    assert FLAT
    rows=[]
    tasks=[]
    for group in ('film','camera'):
        for r in json.loads((OUT/group/'inputs.json').read_text()):
            if r['profile']!=4:continue
            root=Path('.cache/camera' if group=='camera' else '.cache')
            ref=root/f"4k/ref/{r['index']}.xyz"
            dest=Path('.cache/single')/group/str(r['frame'])
            dest.mkdir(exist_ok=True,parents=True)
            path=dest/'frame_000000.j2c'
            path.unlink(missing_ok=True)
            with tempfile.TemporaryDirectory(dir='.cache') as src:
                (Path(src)/'0.xyz').symlink_to(ref.resolve())
                cmd=['gail-enc','--profile','4k','--container','flat','--fps','24','--mbps','230','--backend','cuda',
                     '--slots','1','--xyz-dir',src,'-o',str(dest),'-v']
                res=sp.run(cmd,text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=120)
            (dest/'log.txt').write_text(res.stdout)
            ok=bool(res.returncode==0 and path.exists())
            record=dict(corpus=group,scene=r['scene'],frame=r['frame'],success=ok,
                fallback='cpu fallback' in res.stdout.lower(),bytes='',sha256='',psnr_db='',ssim_y='',
                jpylyzer='',cinema_check='',errors=' | '.join(t for t in res.stdout.splitlines() if 'error' in t.lower())[:500])
            if ok:
                buf=path.read_bytes()
                inspect_siz(buf,SIZES[4],True)
                record.update(bytes=len(buf),sha256=hashlib.sha256(buf).hexdigest())
                tasks.append((path,ref,None,4,-1))
            print(r['scene'],ok,record['fallback'],flush=True)
            rows.append(record)
    with ProcessPoolExecutor(max_workers=4) as pool:
        scores=iter(pool.map(score_one,tasks))
        for row in rows:
            if row['success']:row.update(next(scores))
    save('single_frames',rows)

if __name__=='__main__':main()

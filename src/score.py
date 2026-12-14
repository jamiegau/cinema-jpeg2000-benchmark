"""Validate saved streams, score reference decodes and audit decoder agreement."""
import csv
import hashlib
import json
import statistics
import subprocess as sp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
import numpy as np
from jpylyzer import jpylyzer
from skimage.metrics import peak_signal_noise_ratio, structural_similarity
from bench import folder, MODES, MAIN, RATES
from frames import IDS, SIZES, OUT, FLAT

LIMIT=250_000_000//192

def component_sizes(data, k):
    # DCI 4K stores the 2K contribution in the first three tile-parts.
    # Psot includes each tile-part header. Walk marker lengths, not payload bytes.
    pos=2
    while data[pos:pos+2]!=b'\xff\x90':
        length=int.from_bytes(data[pos+2:pos+4],'big')
        if length<2: raise ValueError('Malformed main header')
        pos+=2+length
    lengths=[]
    while data[pos:pos+2]==b'\xff\x90':
        length=int.from_bytes(data[pos+6:pos+10],'big')
        if length<14: raise ValueError('Malformed tile-part length')
        lengths.append(length)
        pos+=length
    if len(lengths)!=(6 if k==4 else 3) or data[pos:]!=b'\xff\xd9':
        raise ValueError('Unexpected cinema tile structure')
    return max(lengths[:3]),max(sum(lengths[i::3]) for i in range(3))

def write_csv(name, rows):
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def pixels(path,k,reduce=0):
    w,h=SIZES[k]
    w,h=[(v+(1<<reduce)-1)>>reduce for v in (w,h)]
    a=np.memmap(path,dtype='<u2',mode='r')
    if a.size!=w*h*3 or a.max()>4095:
        raise ValueError(f'Bad decoded image {path}')
    return a.reshape(h,w,3)

def metrics(ref,im):
    # PSNR includes all three components. Structure uses the Y' plane.
    psnr=peak_signal_noise_ratio(ref,im,data_range=4095)
    ssim=structural_similarity(ref[:,:,1].astype('f'),im[:,:,1].astype('f'),
                               data_range=4095,gaussian_weights=True,sigma=1.5,
                               use_sample_covariance=False)
    return dict(psnr_db=round(float(psnr),6),ssim_y=round(float(ssim),8))

def preserve_example(path,ref,img):
    # Save a sample of the real reconstruction, indexed by the exact input stream.
    # One fixed window for every implementation prevents cherry-picking.
    if (not FLAT and OUT.name!='camera') or ref.shape[1]!=SIZES[4][0] or path.parent.parent.name not in ('50','230'):
        return
    dest=Path('.cache/examples')
    dest.mkdir(exist_ok=True)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    y,x=ref.shape[0]//2,ref.shape[1]//2
    np.save(dest/(digest+'.npy'),img[y-144:y+144,x-256:x+256])

def score_one(args):
    path,reference,decoded,k,style=args
    ref=pixels(reference,k)
    check=jpylyzer.checkOneFile(str(path),validationFormat='j2c')
    valid=check.findtext('isValid')=='True'
    info=dict(jpylyzer=valid,cinema_check='',errors='')
    if style<0:
        proc=sp.run(['gail-check',path],text=True,stdout=sp.PIPE,stderr=sp.STDOUT)
        info.update(cinema_check=proc.returncode==0,
                    errors=' | '.join(t.strip() for t in proc.stdout.splitlines() if 'error:' in t))
    if decoded:
        img=pixels(decoded,k)
        if style==64:
            if not np.array_equal(ref,img): raise ValueError('Lossless mismatch')
            return dict(**info,psnr_db='inf',ssim_y=1.)
        preserve_example(path,ref,img)
        return dict(**info,**metrics(ref,img))
    # The worker performs a warm-up for benchmarks. For scoring, use opj_decompress
    # with native planar 12-bit output to avoid a second full decode.
    with tempfile.TemporaryDirectory(dir='.cache') as temp:
        tmp=Path(temp)
        sp.run(['opj_decompress','-i',path,'-o',tmp/'result.rawl','-threads','4'],
               check=True,capture_output=True)
        planes=np.fromfile(tmp/'result.rawl','<u2').reshape(3,*ref.shape[:2])
        img=np.moveaxis(planes,0,-1)
        if img.max()>4095: raise ValueError('OpenJPEG output outside 12 bits')
        preserve_example(path,ref,img)
        return dict(**info,**metrics(ref,img))

def configs():
    for k in (2,4):
        for rate in RATES:
            for mode in MODES if rate==230 else MAIN:
                for op in ('enc','dec'):
                    yield folder(k,rate)/f'{op}-{mode}'
        for r in (1,2):
            for mode in MAIN:
                yield folder(k,230)/f'dec-{mode}-r{r}'
    for s in range(65):
        for op in ('enc','dec'):
            yield folder(2,150 if s!=64 else 0)/f'{op}-style{s}'

def main():
    timings,quality,decoders=[],[],[]
    jobs={}
    for dest in configs():
        if not (dest/'timing.json').exists() and (dest/'failed.json').exists():
            cmd=json.loads((dest/'failed.json').read_text())
            timings.append(dict(k=int(cmd[5]),mbps=int(cmd[6]),mode=dest.name.split('-')[1],style=-1,
                operation='enc',reduce=0,frames=0,fps='',device=cmd[2],warnings='FAILED - no complete batch',
                command=' '.join(cmd)))
            continue
        d=json.loads((dest/'timing.json').read_text())
        k,rate,mode,r,s=[d[key] for key in ('k','mbps','mode','reduce','style')]
        base=folder(k,rate)
        speeds=[1e9*d['frames']/ns for ns in d['ns']]
        identity=dict(k=k,mbps=rate,mode=mode,style=s)
        timings.append(dict(**identity,operation=d['operation'],reduce=r,frames=d['frames'],
                            fps=round(statistics.median(speeds),5),
                            **{f'ns_{i+1}':ns for i,ns in enumerate(d['ns'])},
                            device=next((line for line in d['log'].splitlines() if not line.startswith('libgail:')), MODES[mode][0]) if mode.startswith(('cuda','vk','cpu')) else MODES[mode][0],
                            warnings=' | '.join(dict.fromkeys(line for line in d['log'].splitlines() if line.startswith('libgail:') or mode.startswith(('opj','kdu')))),command=' '.join(d['command'])))
        for i,number in enumerate(IDS if s<0 else IDS[:1]):
            ref=base.parent/'ref'/f'{i}.xyz'
            if d['operation']=='enc':
                path=dest/f'{i}.j2c'
                data=path.read_bytes()
                digest=hashlib.sha256(data).hexdigest()
                shape={}
                if FLAT:
                    from raster import inspect_siz
                    shape=inspect_siz(data,SIZES[k],s<0)
                if s>=0:
                    cod=data.index(b'\xff\x52')
                    if data[cod+12] != s%64: raise ValueError(f'Wrong COD style {path}')
                base_max,full_max=component_sizes(data,k) if s<0 else ('','')
                quality.append(dict(**identity,frame=number,**shape,bytes=len(data),
                                    actual_mbps=round(len(data)*192/1e6,6),
                                    bpp=round(len(data)*8/np.prod(SIZES[k]),6),
                                    max_2k_component=base_max,max_full_component=full_max,
                                    over_limit=(len(data)>LIMIT if s<0 else ''),sha256=digest))
                decoded=None
                if mode=='opj24':
                    decoded=base/('dec-opj24' if s<0 else f'dec-style{s}')/f'{i}.xyz'
                jobs.setdefault(digest,(path,ref,decoded,k,s))
            elif s<0:
                suffix=f'-r{r}' if r else ''
                a=pixels(base/f'dec-opj24{suffix}'/f'{i}.xyz',k,r)
                b=pixels(dest/f'{i}.xyz',k,r)
                delta=np.abs(a.astype(np.int16)-b.astype(np.int16))
                decoders.append(dict(**identity,frame=number,reduce=r,max_delta=int(delta.max()),
                                     mean_delta=round(float(delta.mean()),8)))
    write_csv('timings.csv',timings)
    write_csv('decoder_deltas.csv',decoders)
    print(f'Scoring {len(jobs)} distinct streams',flush=True)
    with ProcessPoolExecutor(max_workers=5) as pool:
        scores=dict(zip(jobs,pool.map(score_one,jobs.values())))
    for row in quality: row.update(scores[row['sha256']])
    write_csv('quality.csv',quality)

if __name__=='__main__': main()

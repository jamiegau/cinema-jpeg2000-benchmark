"""Check the delivered matrix and independently reproduce four PSNR values."""
import hashlib
from statistics import median,mean
import math
import re
import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from pypdf import PdfReader
from frames import IDS,SIZES
from score import LIMIT,pixels
from bench import RATES

def ffmpeg_score(base,k):
    # Treat the XYZ planes as three integer planes without a colour conversion.
    # The ordering has no effect on the aggregate PSNR.
    args=['ffmpeg','-hide_banner','-nostats']
    with TemporaryDirectory(dir='.cache') as temp:
        for j,src in enumerate([(base/f'{k}k/230').parent/'ref',(base/f'{k}k/230')/'dec-opj24']):
            path=Path(temp)/f'{j}.raw'
            np.moveaxis(pixels(src/'0.xyz',k),2,0).tofile(path)
            args+=['-f','rawvideo','-video_size','%dx%d'%SIZES[k],'-pixel_format','gbrp12le','-i',str(path)]
        args+=['-lavfi','psnr','-frames:v','1','-f','null','-']
        output=sp.run(args,check=True,capture_output=True,text=True).stderr
        return float(re.search(r'average:([0-9.]+)',output).group(1))

def verify_matrix(host,root):
    name=str(root)
    from compare import read,SETS
    timing=read('', 'timings',root)
    quality=read('', 'quality',root)
    deltas=read('', 'decoder_deltas',root)
    n=2*(len(host.main)*(len(RATES)-1)+len(host.modes))
    assert len(host.summary)==n
    assert len(timing)==2*(n*2+4*len(host.main)+130)
    missing=sum(t['fps']=='' for t in timing)
    assert len(quality)==2*(len(IDS)*n+65)-len(IDS)*missing
    assert len(deltas)==2*len(IDS)*(n+4*len(host.main))
    assert len(host.source)==12
    assert len(host.pairs)==24*len(host.main)
    for row in timing:
        if not row['fps']:
            assert 'FAILED' in row['warnings'] and row['operation']=='enc' and row['mode']=='cuda1'
            continue
        seconds=[int(row[f'ns_{j}'])/1e9 for j in (1,2,3) if row[f'ns_{j}']]
        assert len(seconds)==3 or (row['operation']=='enc' and row['mode'].startswith('cuda') and row['k']=='4')
        assert math.isclose(median(int(row['frames'])/t for t in seconds),float(row['fps']),abs_tol=0.000006)
        if row['mode'].startswith(('cuda','vk')):
            assert ('CUDA' if row['mode'].startswith('cuda') else 'Vulkan') in row['device'],row
    for row in quality:
        assert row['jpylyzer']=='True',row
        if row['style']=='-1':
            assert int(row['max_2k_component'])<=1041666,row
            assert (int(row['bytes'])>LIMIT)==(row['over_limit']=='True')
            assert float(row['psnr_db'])>20 and .50<float(row['ssim_y'])<=1,row
            assert math.isclose(int(row['bytes'])*192/1e6,float(row['actual_mbps']),abs_tol=1e-6)
        elif row['style']=='64':
            assert row['psnr_db']=='inf'
    assert all(int(row['max_delta'])<=1 for row in deltas),max(deltas,key=lambda x:int(x['max_delta']))
    assert all(int(row['max_delta'])==0 for row in deltas if row['mode']=='opj24')
    for row in host.summary:
        s=host.samples_at(row['k'],row['mbps'],row['mode'])
        if row['enc_fps']=='':
            assert len(s)<12
            continue
        assert math.isclose(row['psnr_db'],mean(float(q['psnr_db']) for q in s),abs_tol=1.e-6)
    print(f"{name}  {len(timing)} configurations, {len(quality)} saved streams, {len(deltas)} decoder comparisons")

def main():
    from compare import Comparison, OUT, read
    from hosts import SECOND
    a=Comparison()
    verify_matrix(a,OUT)
    if (SECOND/'summary.csv').exists():
        b=Comparison(root=SECOND,cpu_only=True)
        verify_matrix(b,SECOND)
        assert a.inputs==b.inputs
        assert len(read('','host_comparison'))==len(b.summary)
    pairs=read('','matched_encodes')
    assert len(pairs)==96
    for row in pairs:
        orig=a.samples[row['corpus'],int(row['frame']),int(row['k']),230,row['mode']]
        assert row['sha256']==orig['sha256']
        assert int(row['byte_delta'])==int(row['kakadu_bytes'])-int(orig['bytes'])
        assert abs(int(row['byte_delta']))<=128 and row['jpylyzer']=='True'
        assert abs(float(row['gain_db'])+float(orig['psnr_db'])-float(row['kakadu_psnr_db']))<1e-5
    for row in a.inputs:
        base=Path('.cache/camera' if row['corpus']=='camera' else '.cache')
        k=row['profile']
        path=base/f"{k}k/ref/{row['index']}.xyz"
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row['xyz_sha256']
        if row['index']==0:
            q=a.samples[row['corpus'],row['frame'],k,230,'opj24']
            score=ffmpeg_score(base,k)
            assert math.isclose(float(q['psnr_db']),score,abs_tol=.001),(q,score)
            print(f"{row['corpus']} {k}K FFmpeg {score} dB, scikit-image {q['psnr_db']} dB")
    for file,count in [('cinema-jpeg2000',11),('codec-overview',3)]:
        pdf=PdfReader(OUT/(file+'.pdf'))
        assert len(pdf.pages)==count
        for i,page in enumerate(pdf.pages):
            assert len(page.extract_text())>450,(i,page.extract_text())
    assert b'/*DATA*/' not in (OUT/'review.html').read_bytes()
    print('Verified matrix, device selection, scores, references, component budgets and reports.')

if __name__=='__main__': main()

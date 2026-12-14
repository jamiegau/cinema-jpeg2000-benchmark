"""Check Flat geometry, cached output identity, both hosts and report integrity."""
import hashlib,json,math
from pathlib import Path
from statistics import median
from pypdf import PdfReader
from compare import Comparison,read,OUT
from hosts import SECOND
from frames import SIZES,FLAT
from verify import ffmpeg_score
from raster import inspect_siz
from score import LIMIT

def main():
    assert FLAT and SIZES=={2:(1998,1080),4:(3996,2160)}
    a=Comparison()
    b=Comparison(root=SECOND,cpu_only=True)
    assert a.inputs==b.inputs and len(a.inputs)==24
    for t in a.inputs:
        k=t['profile']
        w,h=SIZES[k]
        ref=Path('.cache/camera' if t['corpus']=='camera' else '.cache')
        path=ref/f"{k}k/ref/{t['index']}.xyz"
        assert path.stat().st_size==t['bytes']==w*h*6
        assert hashlib.sha256(path.read_bytes()).hexdigest()==t['xyz_sha256']
        assert t['crop'][2]*20==t['crop'][3]*37 and t['crop'][2]>=3996 and t['crop'][3]>=2160
        if t['index']==0:
            q=a.samples[t['corpus'],t['frame'],k,230,'opj24']
            d=ffmpeg_score(ref,k)
            assert math.isclose(float(q['psnr_db']),d,abs_tol=.001)
            print(t['corpus'],k,'FFmpeg and scikit-image PSNR',d)
    for host,count in [(a,628),(b,484)]:
        settings=len(host.summary)
        assert len(host.combined_times)==count
        absent=sum(row['fps']=='' for row in host.combined_times)
        assert len(host.quality)==settings*12+130-absent*6
        assert len(host.deltas)==12*(settings+4*len(host.main))
        for row in host.combined_times:
            if not row['fps']:
                assert 'FAILED' in row['warnings'] and row['operation']=='enc'
                continue
            f=[int(row['frames'])*1e9/int(row[f'ns_{i}']) for i in (1,2,3) if row[f'ns_{i}']]
            assert math.isclose(median(f),float(row['fps']),abs_tol=.000006)
            if row['mode'].startswith(('cuda','vk')):
                assert ('CUDA' if row['mode'].startswith('cuda') else 'Vulkan') in row['device']
        for q in host.quality:
            k=int(q['k'])
            assert (int(q['width']),int(q['height']))==SIZES[k]
            assert (q['bits'],q['components'],q['subsampling'])==('12','3','4:4:4')
            assert q['jpylyzer']=='True',q
            if q['style']=='-1':
                assert int(q['rsiz'])==(3 if k==2 else 4)
                assert (int(q['bytes'])>LIMIT)==(q['over_limit']=='True')
                assert 0<float(q['ssim_y'])<=1 and float(q['psnr_db'])>15
            if host is a:
                root=Path('.cache/camera' if q['corpus']=='camera' else '.cache')
                folder='enc-'+(q['mode'] if q['style']=='-1' else 'style'+q['style'])
                i=next(v['index'] for v in a.inputs if v['corpus']==q['corpus'] and v['frame']==int(q['frame']))
                stream=(root/f"{k}k"/q['mbps']/folder/f'{i}.j2c').read_bytes()
                assert hashlib.sha256(stream).hexdigest()==q['sha256']
                inspect_siz(stream,SIZES[k],q['style']=='-1')
        assert max(int(v['max_delta']) for v in host.deltas)<=1
        print(host.root,len(host.combined_times),'jobs',len(host.quality),'verified streams',len(host.deltas),'decoder comparisons')
    singles=read('','single_frames')
    assert len(singles)==12 and all(s['success']=='True' and s['jpylyzer']=='True' for s in singles)
    print('Standalone fallback count',sum(s['fallback']=='True' for s in singles))
    pairs=read('','matched_encodes')
    assert len(pairs)==sum(1 for (_,_,_,rate,m) in a.samples if rate==230 and m in a.main and m!='kdu24')
    for q in pairs:
        assert q['jpylyzer']=='True'
        assert int(q['byte_delta'])==int(q['kakadu_bytes'])-int(q['bytes'])
        assert math.isclose(float(q['gain_db']),float(q['kakadu_psnr_db'])-float(q['psnr_db']),abs_tol=.000002)
    for label,n in [('overview',2),('benchmark',9)]:
        pdf=PdfReader(OUT/f'flat-{label}.pdf')
        assert len(pdf.pages)==n
        for page in pdf.pages:
            txt=page.extract_text()
            assert len(txt)>400 and 'Scope' not in txt,txt[:200]
    assert len(read('','host_frames'))==len(b.samples)
    assert (OUT/'review.html').stat().st_size>1000000
    print('Flat checks complete.')
if __name__=='__main__':main()

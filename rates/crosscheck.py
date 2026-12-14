"""Check the PSNR arithmetic in FFmpeg on one frame per resolution and target."""
from measure import CACHE, OUT, MODES, RATES, SIZES, samples, write, read
import csv,re,subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

def evaluate():
    results=[]
    for i,rate in enumerate(RATES):
        for k in (2,4):
            mode=list(MODES)[(i+k)%5]
            group=('film','camera')[(i+k//2)%2]
            _,frame,path,_,digest=list(samples((group,k,rate,mode)))[i%6]
            w,h=SIZES[k]
            ref=np.memmap(CACHE/'input'/group/str(k)/f"{frame['index']}.xyz",mode='r',dtype='<u2').reshape(h,w,3)
            with TemporaryDirectory(dir=CACHE) as folder:
                original,decoded=(Path(folder)/s for s in ('master.rawl','reconstruction.rawl'))
                np.moveaxis(ref,2,0).copy().tofile(original)
                sp.run(['opj_decompress','-i',path,'-o',decoded,'-threads','3'],check=True,capture_output=True)
                # Treat XYZ as anonymous 12-bit planes, with no colour conversion.
                args=['ffmpeg','-nostats','-hide_banner']
                for f in (original,decoded):
                    args+=['-f','rawvideo','-video_size',f'{w}x{h}','-pixel_format','gbrp12le','-i',str(f)]
                txt=sp.run(args+['-lavfi','psnr','-frames:v','1','-f','null','-'],capture_output=True,text=True,check=True).stderr
                value=float(re.search('average:([0-9.]+)',txt).group(1))
                print(rate,k,mode,frame['scene'],value,flush=True)
                results.append(dict(mbps=rate,k=k,mode=mode,scene=frame['scene'],sha256=digest,ffmpeg_psnr_db=value))
    write(OUT/'ffmpeg.csv',results)
def check():
    scores={r['sha256']:float(r['psnr_db']) for r in read(OUT/'per-frame.csv')}
    ff=read(OUT/'ffmpeg.csv')
    assert len(ff)==18
    diff=max(abs(scores[r['sha256']]-float(r['ffmpeg_psnr_db'])) for r in ff)
    print('Maximum FFmpeg vs scikit-image delta (dB)',diff)
    assert diff<0.000002
if __name__=='__main__':
    import sys
    if '--compare-only' not in sys.argv:evaluate()
    if (OUT/'per-frame.csv').exists():check()

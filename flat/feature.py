"""Prepare a display-referred cinema reference from Netflix Open Content PQ masters."""
import hashlib,json,subprocess as sp
from pathlib import Path
import numpy as np
P3=np.array([[.48657095,.26566769,.19821729],[.22897456,.69173852,.07928691],[0,.04511338,1.04394437]],dtype='f')
BT2020=np.array([[.63695805,.14461690,.16888098],[.26270021,.67799807,.05930172],[0,.02807269,1.06098506]],dtype='f')

def pq_lut():
    p=(np.arange(65536)/65535)**(32/2523)
    return (10000*(np.maximum(p-3424/4096,0)/(2413/128-(2392/128)*p))**(16384/2610)).astype('f')

def prepare(rows,save):
    lut=pq_lut()
    for i,s in enumerate(json.loads(Path('films.json').read_text())):
        path=Path('../.cache/filmsearch')/s['file']
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            sp.run(['curl','-fsSL','--retry','3',s['url'],'-o',path],check=True)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==s['sha256']
        im=sp.check_output(['ffmpeg','-v','error','-threads','2','-filter_threads','2','-i',path,
                            '-pix_fmt','rgb48le','-f','rawvideo','-'])
        lin=lut[np.frombuffer(im,'<u2').reshape(2160,4096,3)]
        if s['title']=='Sparks':
            lin=np.maximum(0,lin@(np.linalg.inv(P3)@BT2020).T)
        # Same SDR trim for every film shot. Preserve RGB ratios across the shoulder.
        lin/=100
        peak=lin.max(axis=2,keepdims=True)
        scale=np.maximum(peak,.5)
        lin*=(1-.25/scale)/scale
        save(rows,lin,i,s,(0,0,4096,2160),P3)

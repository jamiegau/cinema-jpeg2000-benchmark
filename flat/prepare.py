"""Produce identical Flat cinema reference rasters before any timing."""
import hashlib, json
import numpy as np
from pathlib import Path
from PIL import Image
import rawpy
import frames
import film

assert frames.FLAT
MATRIX=np.array([[.4124564,.3575761,.1804375],[.2126729,.7151522,.0721750],
                 [.0193339,.1191920,.9503041]],dtype='f')
def resize(a,sz):
    return np.stack([np.asarray(Image.fromarray(a[:,:,j]).resize(sz,Image.Resampling.LANCZOS))
                     for j in range(3)],axis=-1)

def save(rows,src,i,s,active,matrix=MATRIX):
    x,y,w,h=active
    factor=min(w//37,h//20)
    cw,ch=37*factor,20*factor
    x+=(w-cw)//2
    y+=(h-ch)//2
    assert cw>=3996 and ch>=2160
    linear=src[y:y+ch,x:x+cw]
    assert linear.shape==(ch,cw,3)
    for k,(width,height) in frames.SIZES.items():
        directory=frames.CACHE/f'{k}k/ref'
        directory.mkdir(parents=True,exist_ok=True)
        xyz=(np.clip(resize(linear,(width,height)),0,1)@matrix.T)*(48/52.37)
        a=np.rint(4095*np.clip(xyz,0,1)**(1/2.6)).astype('<u2')
        assert a.shape==(height,width,3) and a.std()>50 and a.nbytes==width*height*6
        a.tofile(directory/f'{i}.xyz')
        rows.append(dict(profile=k,index=i,frame=s['id'],**s,source_size=list(src.shape[1::-1]),
                        crop=[x,y,cw,ch],size=[width,height],bytes=a.nbytes,
                        xyz_sha256=hashlib.sha256(a).hexdigest()))
        print(k,s['scene'],a.shape,a.nbytes,flush=True)

def camera(rows):
    for i,s in enumerate(frames.SOURCES):
        path=Path('../.cache/bmd')/s['file']
        if not path.is_file():path=frames.fetch(s)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==s['sha256']
        with rawpy.imread(str(path)) as raw:
            z=raw.sizes
            rgb=raw.postprocess(output_bps=16,output_color=rawpy.ColorSpace.sRGB,gamma=(1,1),
                use_camera_wb=True,no_auto_bright=False,demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD)
            active=(z.crop_left_margin,z.crop_top_margin,z.crop_width or rgb.shape[1],z.crop_height or rgb.shape[0])
        save(rows,rgb.astype('f')/65535,i,s,active)

if __name__=='__main__':
    rows=[]
    if frames.CORPUS=='camera':camera(rows)
    else:
        from feature import prepare
        prepare(rows,save)
    frames.OUT.mkdir(exist_ok=True,parents=True)
    (frames.OUT/'inputs.json').write_text(json.dumps(rows,indent=2)+'\n')

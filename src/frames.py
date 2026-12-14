"""Develop a second six-scene corpus from camera RAW using one common transform."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import numpy as np
from PIL import Image
import film

SOURCES=json.loads(Path(__file__).with_name('sources.json').read_text())
CORPUS=os.environ.get('CORPUS','camera')
if CORPUS not in ('film','camera'):
    raise ValueError('expected film or camera')
CACHE=Path('.cache/camera' if CORPUS=='camera' else '.cache')
OUT=Path('results')/CORPUS
IDS=tuple(s['id'] for s in SOURCES) if CORPUS=='camera' else film.IDS
FLAT=os.environ.get('J2K_FLAT')=='1'
SIZES={2:(1998,1080),4:(3996,2160)} if FLAT else film.SIZES

if FLAT and CORPUS=='film':
    IDS=tuple(x['id'] for x in json.loads((Path(__file__).resolve().parents[1]/'flat/films.json').read_text()))

def fetch(s):
    path=Path('.cache/bmd')/s['file']
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists():
        part=path.with_suffix('.tmp')
        sp.run(['curl','-fsSL','--retry','3',s['url'],'-o',part],check=True)
        part.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=s['sha256']:
        raise ValueError(f'Wrong source checksum for {path}')
    return path

def develop(path):
    import rawpy
    with rawpy.imread(str(path)) as raw:
        size=raw.sizes
        rgb=raw.postprocess(output_bps=16,output_color=rawpy.ColorSpace.sRGB,
                            gamma=(1,1),use_camera_wb=True,no_auto_bright=False,
                            demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD)
    width=size.crop_width or rgb.shape[1]
    x=size.crop_left_margin if size.crop_width else 0
    height=round(width*1716/4096)
    y=(rgb.shape[0]-height)//2
    crop=rgb[y:y+height,x:x+width]
    assert crop.shape==(height,width,3)
    # Floating-point Lanczos resampling preserves precision through the Scope conversion.
    linear=np.stack([np.asarray(Image.fromarray(crop[:,:,ch].astype('f')/65535).resize(
        SIZES[4],Image.Resampling.LANCZOS)) for ch in range(3)],axis=-1)
    matrix=np.array([[.4124564,.3575761,.1804375],[.2126729,.7151522,.0721750],
                     [.0193339,.1191920,.9503041]],dtype='f')
    return (np.clip(linear,0,1)@matrix.T)*(48/52.37),[x,y,width,height],[size.raw_width,size.raw_height]

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if CORPUS=='film':
        return film.main()
    rows=[]
    for i,s in enumerate(SOURCES):
        full,crop,raw_size=develop(fetch(s))
        for k,size in SIZES.items():
            dest=CACHE/f'{k}k/ref'
            dest.mkdir(parents=True,exist_ok=True)
            light=full if k==4 else full.reshape(858,2,2048,2,3).mean(axis=(1,3))
            pixels=np.rint(4095*np.clip(light,0,1)**(1/2.6)).astype('<u2')
            assert pixels.std()>50 and pixels.shape==(size[1],size[0],3)
            pixels.tofile(dest/f'{i}.xyz')
            rows.append(dict(profile=k,index=i,frame=s['id'],**s,raw_size=raw_size,
                             crop=crop,size=size,xyz_sha256=hashlib.sha256(pixels).hexdigest()))
            print(s['scene'],k,pixels.mean(),pixels.std(),flush=True)
    (OUT/'inputs.json').write_text(json.dumps(rows,indent=2)+'\n')

if __name__=='__main__': main()

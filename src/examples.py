"""Export display previews and absolute Y' error maps of real codec outputs."""
import base64
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from compare import OUT, LABELS, read
from frames import SOURCES
from score import pixels

CAMERA=Path('.cache/camera/4k/ref')
EXAMPLES=Path('.cache/examples')
def display(xyz):
    # Inverse of reference preparation. This is an SDR monitor preview only.
    matrix=np.array([[.4124564,.3575761,.1804375],[.2126729,.7151522,.0721750],
                     [.0193339,.1191920,.9503041]],dtype='f')
    light=(xyz.astype('f')/4095)**2.6*(52.37/48)
    rgb=np.clip(light @ np.linalg.inv(matrix).T,0,1)
    srgb=np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    return Image.fromarray(np.rint(srgb*255).astype('uint8'))

def preview(i):
    # Box integration in code values for the contact sheet only.
    a=pixels(CAMERA/f'{i}.xyz',4)
    return display(a.reshape(429,4,1024,4,3).mean(axis=(1,3),dtype='f'))

def png(im):
    buf=io.BytesIO()
    im.save(buf,format='PNG',compress_level=3)
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode('ascii')

def export():
    examples={}
    by_key={(int(q['frame']),int(q['mbps']),q['mode']):q for q in read('camera','quality')
            if q['k']=='4' and q['style']=='-1'}
    for i,source in enumerate(SOURCES):
        frame=source['id']
        ref=pixels(CAMERA/f'{i}.xyz',4)[714:1002,1792:2304]
        row=dict(scene=source['scene'],camera=source['camera'],original=png(display(ref)),rates={})
        for r in (50,230):
            variants={}
            for key,label in LABELS.items():
                q=by_key[frame,r,key]
                path=EXAMPLES/(q['sha256']+'.npy')
                reconstructed=np.load(path,allow_pickle=False)
                assert reconstructed.shape==ref.shape
                diff=np.abs(reconstructed[:,:,1].astype('i')-ref[:,:,1])
                error=np.minimum(diff*4,255).astype('uint8')
                variants[label]=dict(picture=png(display(reconstructed)),error=png(Image.fromarray(error)),
                                     psnr=float(q['psnr_db']),ssim=float(q['ssim_y']),bytes=int(q['bytes']))
            row['rates'][r]=variants
        examples[frame]=row
    html=Path(__file__).with_name('review.html').read_text()
    (OUT/'review.html').write_text(html.replace('/*DATA*/',json.dumps(examples,separators=(',',':'))))

if __name__=='__main__': export()

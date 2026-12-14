"""Offline, randomized 1:1 comparison for all 12 Flat inputs."""
from pathlib import Path
import json
import numpy as np
from compare import OUT,LABELS,read
from examples import EXAMPLES,display,png
from score import pixels

def export():
    data={}
    for group in ('film','camera'):
        by_key={(int(q['frame']),int(q['mbps']),q['mode']):q for q in read(group,'quality')
                if q['k']=='4' and q['style']=='-1'}
        for s in json.loads((OUT/group/'inputs.json').read_text()):
            if s['profile']!=4:continue
            i=s['index']
            frame=s['frame']
            ref=pixels(Path('.cache/camera' if group=='camera' else '.cache')/f'4k/ref/{i}.xyz',4)[936:1224,1742:2254]
            row=dict(scene=s['scene'],camera=s.get('camera') or 'Netflix Open Content / '+s['title'],
                     original=png(display(ref)),rates={})
            for rate in (50,230):
                records={}
                for mode,label in LABELS.items():
                    q=by_key.get((frame,rate,mode))
                    if not q:continue
                    img=np.load(EXAMPLES/(q['sha256']+'.npy'),allow_pickle=False)
                    assert img.shape==ref.shape
                    from PIL import Image
                    error=np.minimum(255,4*np.abs(img[:,:,1].astype('i')-ref[:,:,1])).astype('uint8')
                    records[label]=dict(picture=png(display(img)),error=png(Image.fromarray(error)),
                       psnr=float(q['psnr_db']),ssim=float(q['ssim_y']),bytes=int(q['bytes']))
                row['rates'][rate]=records
            data[frame]=row
    html=Path('../src/review.html').read_text()
    html=html.replace('4096 × 1716','3996 × 2160 Flat').replace('Camera scene','Scene').replace('DIGITAL CINEMA','FLAT 1.85   /   DIGITAL CINEMA')
    html=html.replace('All camera samples come from','The film samples are crops from <a href="https://opencontent.netflix.com/">Netflix Open Content</a>, Chimera and Sparks, under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. They were tone-mapped for cinema. Camera samples come from')
    html=html.replace('This file works offline.', 'Only successful reconstructions are available. CUDA used short retries where required. This file works offline.')
    html=html.replace('const scenes=[5415,4354,4437,970,4145,7790];','const scenes='+json.dumps(list(data))+';')
    start=html.index('const options=')
    end=html.index('let visible=')
    html=html[:start]+"""let pairs=[];
function rebuild(){
  const list=el('pair'), last=list.selectedOptions[0]?.textContent||'Kakadu / libgail CUDA';
  const options=Object.keys(data[el('scene').value].rates[el('rate').value]);
  pairs=[];list.length=0;
  for(let i=0;i<options.length;i++)for(let j=i+1;j<options.length;j++)pairs.push([options[i],options[j]]);
  for(const [i,p] of pairs.entries())list.add(new Option(p.join(' / '),i));
  list.selectedIndex=Math.max(0,pairs.findIndex(p=>p.join(' / ')===last));
}
rebuild();
"""+html[end:]
    html=html.replace("for(const id of ['rate','scene','pair'])el(id).onchange=randomise;","el('pair').onchange=randomise;for(const id of ['rate','scene'])el(id).onchange=()=>{rebuild();randomise()};")
    (OUT/'review.html').write_text(html.replace('/*DATA*/',json.dumps(data,separators=(',',':'))))

if __name__=='__main__':export()

"""Generate vector graphs, a cinema benchmark PDF, and a compact results table."""
import csv
from datetime import date
import math
from pathlib import Path
from statistics import mean
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
from bench import MAIN, RATES, MODES
from frames import IDS, SOURCES
from compare import Comparison, SCENES, read
from statistics import median
from reportlab.lib.utils import ImageReader
from score import LIMIT

OUT=Path('results')
W,H=612,792
INK='#14293B'
BLUE='#2455BA'
TEAL='#007F78'
ORANGE='#BB4D1F'
GRAY='#526576'
LIGHT='#E1E8ED'
PALE='#F2F6F8'
PURPLE='#874793'
COLORS=dict(zip(MAIN,[BLUE,ORANGE,PURPLE,TEAL,'#876209']))
NAMES=dict(zip(MAIN,['OpenJPEG','Kakadu','libgail CPU','libgail CUDA','libgail Vulkan']))
for alias,font in [('L','Regular'),('B','Bold'),('H','Heavy')]:
    pdfmetrics.registerFont(TTFont(alias,f'/usr/share/fonts/truetype/lato/Lato-{font}.ttf'))

def rows(filename):
    with (OUT/filename).open() as stream: return list(csv.DictReader(stream))

def load():
    global analysis,qual,delta,styles,summary
    analysis=Comparison()
    analysis.write()
    summary=analysis.index
    delta=analysis.deltas
    qual={key:analysis.samples_at(*key) for key in summary}
    styles={}
    for t in read('camera','timings'):
        if int(t['style'])>=0:
            styles[int(t['style']),t['operation']]=float(t['fps'])
    for q in read('camera','quality'):
        if int(q['style'])>=0: styles[int(q['style']),'score']=q

def fps(k,r,m,op,reduce=0): return analysis.fps(k,r,m,op,reduce)
def val(k,r,m,f): return summary[k,r,m][f]
def text(x,y,s,size=10,font='L',color=INK,align='left'):
    c.setFont(font,size)
    c.setFillColor(HexColor(color))
    width=pdfmetrics.stringWidth(str(s),font,size)
    if align=='right': x-=width
    if align=='center': x-=width/2
    if x<0 or x+width>W or not 0<y<H: raise ValueError((x,y,s))
    c.drawString(x,H-y,str(s))

def line(x,y,u,v,color=LIGHT,width=.65):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.line(x,H-y,u,H-v)

def rect(x,y,w,h,color):
    c.setFillColor(HexColor(color))
    c.rect(x,H-y-h,w,h,fill=1,stroke=0)

def para(y,s,x=40,w=532,size=11,leading=15,color=GRAY):
    for part in simpleSplit(s,'L',size,w):
        text(x,y,part,size,'L',color)
        y+=leading
    return y

FOOTER='Ryzen 9 3900XT    /    RTX 2080 SUPER    /    24 fps Scope'
def page(n,section,title,sub):
    if n>1: c.showPage()
    rect(40,32,15,5,TEAL)
    text(63,38,'CINEMA  /  JPEG 2000',9,'H',TEAL)
    text(572,38,section.upper(),9,'H',GRAY,'right')
    text(40,80,title,25,'H')
    assert para(104,sub)<=150
    line(40,744,572,744)
    text(40,762,FOOTER,9,'B',GRAY)
    text(572,762,f'{date.today():%d %b %Y}     /     {n:02d}',9,'B',GRAY,'right')

def table(y,headers,body,xs,height=20,emph=(),size=10):
    rect(40,y,532,height,INK)
    for i,(x,h) in enumerate(zip(xs,headers)):
        text(x,y+height*.68,h,9,'B','#FFFFFF','right' if i else 'left')
    y+=height
    for j,row in enumerate(body):
        if j%2==0: rect(40,y,532,height,PALE)
        for i,(x,item) in enumerate(zip(xs,row)):
            font='B' if i==0 or i in emph else 'L'
            text(x,y+height*.68,item,size,font,ORANGE if item=='Hold' else TEAL if i in emph else INK,'right' if i else 'left')
            if i>0:
                left=xs[0]+pdfmetrics.stringWidth(str(row[0]),'B',size) if i==1 else xs[i-1]
                assert x-pdfmetrics.stringWidth(str(item),font,size)>left+3,(item,row)
        y+=height
    line(40,y,572,y)
    return y

def legend(y):
    for x,m in zip([40,144,233,342,465],MAIN):
        rect(x,y-7,8,8,COLORS[m])
        text(x+13,y,NAMES[m],9,'B')

def plot(x,y,title,k,field,low,high,step,dp=0,real=False):
    text(x,y,title,12,'H')
    a,b=x+39,x+246
    top,bot=y+20,y+151
    X=lambda v:a+(v-45)*(b-a)/210
    Y=lambda v:bot-(v-low)*(bot-top)/(high-low)
    for i in range(round((high-low)/step)+1):
        v=low+i*step
        line(a,Y(v),b,Y(v))
        text(a-5,Y(v)+3,f'{v:.{dp}f}',8,'L',GRAY,'right')
    for r in [50,100,150,200,250]:
        text(X(r),bot+13,r,8,'L',GRAY,'center')
    if low<24<high and not real:
        c.setDash(3,2)
        line(a,Y(24),b,Y(24),INK,1)
        c.setDash()
    for j,m in enumerate(MAIN):
        points=[(X(val(k,r,m,'actual_mbps') if real else r),Y(val(k,r,m,field))) for r in RATES]
        assert all(top-1<=v<=bot+1 for _,v in points),(title,m,points,low,high)
        if real and j: c.setDash([j+1,2])
        for p,q in zip(points,points[1:]): line(*p,*q,COLORS[m],1.4)
        c.setDash()
        for u,v in points:
            c.setFillColor(HexColor(COLORS[m]))
            c.circle(u,H-v,(3.4-.52*j) if real else 2.1,stroke=0,fill=1)

def opening():
    page(1,'Decision brief','JPEG 2000 for digital cinema',
         "Six graded film frames and six camera RAW scenes, including a 6K Pro DNG, tested as 12-bit X’Y’Z’ Scope at six targets. Results combine two equal sets of scenes on the Ryzen workstation.")
    rect(40,144,532,91,'#E4F4EF')
    text(54,168,'Detailed camera frames change the 4K decision',16,'H',TEAL)
    para(189,'Kakadu is the dependable CPU choice. libgail CUDA is fast for playback, but its 4K encoder failed on repeated camera batches. CUDA encode bars include successful retries only. Vulkan completed the sweep with CPU fallback. See page 9 for the failure tests.',54,501,10.8,14)
    text(40,266,'4K throughput at 230 Mbit/s',15,'H')
    text(572,266,'Frames per second',10,'B',GRAY,'right')
    for x,op,title in [(164,'enc','Encode'),(377,'dec','Decode')]:
        text(x,291,title,11,'H')
        scale=151/max(24,max(fps(4,230,m,op) for m in MAIN))
        for i,m in enumerate(MAIN):
            y=306+i*30
            if op=='enc': text(40,y+11,NAMES[m]+(' *' if m=='cuda3' else ''),10.5,'B')
            v=fps(4,230,m,op)
            rect(x,y,v*scale,13,COLORS[m])
            text(x+v*scale+5,y+10,f'{v:.1f}',9.5,'B')
        xx=x+24*scale
        c.setDash(3,2)
        line(xx,299,xx,447,INK,1)
        c.setDash()
        text(xx,460,'24 fps',8.5,'B',GRAY,'center')
    text(40,493,'2K and 4K at the same target',14,'H')
    table(505,['Implementation','2K encode','2K decode','4K encode','4K decode'],
          [[NAMES[m]]+[f'{fps(k,230,m,op):.1f}' for k in [2,4] for op in ['enc','dec']] for m in MAIN],
          [48,283,377,470,561],21)
    para(653,'* CUDA 4K encoding required retries. CPU rows request 24 threads. GPU rows allow three frames in flight. Decoder tests share OpenJPEG inputs. Rates give each set equal weight by averaging seconds per frame. The dashed line marks real time.')
    para(708,'Use the separate codec overview for the two-host comparison and recommendations. Short batches cannot establish feature-length playback or certify a DCP.',color=INK)

def throughput():
    page(2,'Throughput','How bitrate changes speed',
         'The horizontal axis is the target picture bitrate in Mbit/s. The dashed line marks 24 fps. Each panel uses its own vertical scale so that slower implementations remain visible.')
    legend(149)
    for i,k in enumerate([2,4]):
        for j,op in enumerate(['enc','dec']):
            field=op+'_fps'
            peak=max(val(k,r,m,field) for m in MAIN for r in RATES)
            step=next(s for s in (5,10,15,20,25,30,40,50,60,80,100,150) if 5*s>peak)
            plot(40+274*j,183+200*i,f'{k}K   /   {"Encode" if not j else "Decode"} fps',k,field,0,5*step,step)
    text(40,584,'Meeting the picture rate',14,'H')
    def passing(op):
        return ', '.join(NAMES[m] for m in MAIN if min(fps(4,r,m,op) for r in RATES)>=24) or 'None'
    para(606,f'No encoder sustained 24 fps across every 4K target without failed batches. For 4K decoding, {passing("dec")} reached at least 24 fps on average at each target. Individual frames can still take longer than 41.7 ms.')
    para(666,'The 4K CUDA encode curve includes successful retries only. Vulkan sometimes moved work to the CPU. At 230 Mbit/s its three-slot camera trials ranged from 1.47 to 21.09 fps. The GPU clock includes transfers and waiting for the final frame.')

def quality():
    page(3,'Image fidelity','Quality at the achieved bitrate',
         'Each point averages 12 frames after OpenJPEG decoding. The horizontal axis uses measured Mbit/s. Higher PSNR and SSIM indicate closer matches to the uncompressed reference. Overlapping lines indicate similar scores.')
    legend(157)
    for i,k in enumerate([2,4]):
        for j,field in enumerate(['psnr_db','ssim_y']):
            values=[val(k,r,m,field) for m in MAIN for r in RATES]
            steps=[1,2,3,4,5,6,8,10] if j==0 else [.0005,.001,.002,.003,.004,.005,.01,.02,.03,.04,.05,.1]
            step=next(s for s in steps if s*5>max(values)-min(values))
            low=math.floor(min(values)/step)*step
            high=math.ceil(max(values)/step)*step
            if j==1: high=min(high,1)
            plot(40+274*j,184+192*i,f'{k}K   /   '+("SSIM on Y'" if j else 'PSNR in dB'),k,field,low,high,step,
                 (4 if step<.001 else 3) if j else 0,True)
    text(40,568,'At a 230 Mbit/s target',13,'H')
    table(579,['Implementation','2K dB','2K SSIM','4K dB','4K SSIM','4K Mbit/s'],
          [[NAMES[m]]+[f"{val(k,230,m,f):.{d}f}" for k in (2,4) for f,d in [('psnr_db',3),('ssim_y',5)]]
           +[f"{val(4,230,m,'actual_mbps'):.2f}"] for m in MAIN],[48,232,313,386,475,562],18)
    spread=max(val(4,230,m,'psnr_db') for m in MAIN)-min(val(4,230,m,'psnr_db') for m in MAIN)
    para(706,f'At 4K the five means span {spread:.3f} dB. The scores describe code-value error and structure. A projection review is still needed to judge visible differences.',size=10,leading=13)

def limits():
    page(4,'Rate control','What happens at the ceiling',
         'At 24 fps the DCI frame cap is 1,302,083 bytes including headers. The applicable 2K component cap is 1,041,666 bytes. The 2K portion of a 4K frame also has to meet the 2K constraints.')
    text(40,162,'250 Mbit/s   /   12 frames per row',14,'H')
    body=[]
    for k in [2,4]:
        for m in MAIN:
            d=summary[k,250,m]
            body.append([f'{k}K   {NAMES[m]}',f"{d['actual_mbps']:.2f}",f"{d['peak_bytes']:,}",
                         f"{d['peak_bytes']-LIMIT:+,}",str(d['over_limit']),str(d['failed'])])
    table(174,['Encoder','Mean Mbit/s','Max bytes','vs cap (B)','Over cap','QC fails'],body,
          [48,267,353,436,501,561],19)
    para(402,'A positive byte difference means the largest frame crossed the limit. QC failures include any error from gail-check. Generic JPEG 2000 structure is checked separately by jpylyzer.',size=10)
    text(40,454,'Quality gained by moving from 230 to 250 Mbit/s',14,'H')
    body=[]
    for m in MAIN:
        body.append([NAMES[m]]+[f"{val(k,250,m,f)-val(k,230,m,f):+.{dp}f}" for k in (2,4)
                                for f,dp in [('psnr_db',3),('ssim_y',5)]])
    table(466,['Encoder','2K dB','2K SSIM','4K dB','4K SSIM'],body,[48,253,360,451,560],19)
    n=sum(d['failed'] for d in summary.values() if d['mbps']<=230)
    n_all=sum(len(q) for key,q in qual.items() if key[1]<=230)
    bad=sum(d['invalid'] for d in summary.values())
    text(40,610,'Production implication',14,'H')
    kak=next(q for q in qual[4,230,'kdu24'] if q['frame']=='3500')
    para(631,f"At up to 230 Mbit/s, gail-check flagged {n} of {n_all} saved frames. For Kakadu 4K frame 3500 it counts the full component ({int(kak['max_full_component']):,} bytes at 230). DCI applies the component cap to the 2K portion ({int(kak['max_2k_component']):,} bytes), which fits. This also affects Brickwork at 250. Across all rates, jpylyzer flagged {bad} cinema streams.",size=10.5,leading=13)
    para(700,'Leave a margin below 250 Mbit/s and check every delivered frame. Retest any flagged material with an independent DCP validator and the intended server before delivery.',color=INK)

def tuning():
    page(5,'Configuration','Threads and frames in flight',
         'Pooled fps at 230 Mbit/s. CUDA 4K encode reflects successful batches only. CPU settings request workers from the codec. GPU settings bound the number of outstanding frames on one card. The fastest setting can differ between encode and decode.')
    labels=[('opj','OpenJPEG'),('kdu','Kakadu'),('cpu','libgail CPU'),('cuda','libgail CUDA'),('vk','libgail Vulkan')]
    body=[]
    for prefix,name in labels:
        gpu=prefix in ('cuda','vk')
        for v in ([1,3,6] if gpu else [1,12,24]):
            m=f'{prefix}{v}'
            body.append([name, f'{v} in flight' if gpu else f'{v} thread'+('s' if v>1 else '')]+
                        [(f'{fps(k,230,m,op):.2f}' if fps(k,230,m,op) else 'Failed') for k in (2,4) for op in ('enc','dec')])
        if prefix=='cpu':
            body.append([name, '24 T, 2 in flight']+[f"{fps(k,230,'cpu24x2',op):.2f}" for k in (2,4) for op in ('enc','dec')])
    table(146,['Implementation','Setting','2K enc','2K dec','4K enc','4K dec'],body,[48,265,339,413,487,561],19)
    text(40,500,'Playback at reduced resolution',14,'H')
    para(522,'Decoding the first wavelet levels can support previews. A half-size 4K decode gives 2048 x 858. The values below use the main five settings and the same 230 Mbit/s bitstreams.',size=10)
    table(557,['Decoder','2K half','2K quarter','4K half','4K quarter'],
          [[NAMES[m]]+[f"{fps(k,230,m,'dec',r):.1f}" for k in [2,4] for r in [1,2]] for m in MAIN],
          [48,250,354,455,562],19)
    para(694,'CPU cases process one frame at a time except for the extra libgail two-frame row. GPU slots are requested maxima. Camera fallback can dominate the 4K encode results. See page 9 for batch sizes and reliability.',size=10)

def detail():
    page(6,'Compression','Bitrate, size and scene variation',
         'The tables follow Kakadu with 24 threads. The ratio divides the 36-bit uncompressed XYZ payload by measured codestream size. A larger ratio means a smaller file.')
    y=150
    for k in [2,4]:
        text(40,y,f'{k}K   /   Kakadu rate sweep',13,'H')
        body=[]
        for r in RATES:
            d=summary[k,r,'kdu24']
            body.append([str(r),f"{d['actual_mbps']:.2f}", f"{d['bpp']:.3f}", f"{36/d['bpp']:.1f}x",
                         f"{d['psnr_db']:.2f}",f"{d['ssim_y']:.5f}"])
        y=table(y+10,['Target Mbit/s','Actual Mbit/s','Bits/pixel','Ratio','PSNR dB','SSIM'],body,
                [48,229,312,390,477,561],18)+30
    text(40,y,'4K camera scenes at 230 Mbit/s   /   PSNR in dB',13,'H')
    body=[]
    for num in IDS:
        body.append([SCENES[num]]+[f"{float(analysis.samples['camera',num,4,230,m]['psnr_db']):.2f}" for m in MAIN])
    y=table(y+11,['Scene','OpenJPEG','Kakadu','libgail CPU','CUDA','Vulkan'],body,
            [48,208,292,396,479,560],18)+22
    values=[float(q['psnr_db']) for q in qual[4,230,'kdu24']]
    para(y,f'Kakadu scores span {max(values)-min(values):.2f} dB across all 12 scenes at this one target. '
         'The camera frames above capture texture, noise and fine detail. Compare the fixed crops in review.html to see where reconstruction errors occur.',size=10.5,leading=14)

def methods():
    page(7,'Method and sources','How the results were measured',
         'The comparison isolates JPEG 2000 picture coding for 2D digital cinema. All rates assume 24 frames per second, 12 bits per component, no chroma subsampling and a single quality layer.')
    y=157
    def block(title,s):
        nonlocal y
        text(40,y,title,13,'H')
        y=para(y+19,s,size=10.5,leading=14)+19
    block('Film source and conversion',
          'Tears of Steel (CC) Blender Foundation | mango.blender.org, CC BY 3.0. Graded TIFF frames '
          '1300, 3500, 5700, 8400, 10700 and 13400 were checksum-verified against Xiph. We linearised 16-bit sRGB, converted to D65 XYZ at 48 cd/m² white and used a 52.37 cd/m² scale with gamma 2.6. '
          'One black row above and below makes 4096 x 1716. A 2 x 2 linear-light average makes 2048 x 858.')
    block('Host and codecs',
          'Ubuntu 26.04.1, Ryzen 9 3900XT (12 cores, 24 logical CPUs), GeForce RTX 2080 SUPER 8 GB, driver 595.112.07. OpenJPEG 2.5.4 uses its cinema profiles. Kakadu 8.6.2 uses the stripe API and explicit 4K guard bits. libgail 1.1.0 uses its CPU, CUDA 13 and Vulkan paths with compliance checking enabled. Each GPU backend was selected explicitly.')
    block('Timing boundaries',
          'A C++ worker preloads the inputs and warms one frame. Normally three timed batches process six CPU or 24 GPU frames. We pool set medians using a harmonic mean. See p. 9 for retries. Timing covers in-memory layout conversion, codec calls and output delivery. OpenJPEG creates per-frame codecs. Kakadu reuses threads and libgail reuses the pipeline. Tests ran on a shared desktop without clock locking.')
    block('Scoring and verification',
          "scikit-image 0.26 measures PSNR over all three components with peak 4095, and SSIM on Y' with Gaussian weighting, sigma 1.5 and population covariance. Each of 12 scenes has equal weight. Only the last saved output per scene is scored. gail-check tests cinema syntax and byte limits. jpylyzer 2.2.1 independently checks raw codestream structure.")
    largest=max(int(d['max_delta']) for d in delta)
    block('Decoder agreement',
          f'Across all {len(delta)} decoder comparisons, including reduced sizes, the largest absolute error relative to the OpenJPEG reconstruction was {largest} on a 0 to 4095 scale. Decoder differences and source distortion are separate measurements. See decoder_deltas.csv for every frame and scale.')
    assert y<672,y
    text(40,673,'References and tools',12,'H')
    links=[('DCI specification','https://dcss.dcimovies.com/latest/dcss.html'),
           ('Film source','https://media.xiph.org/tearsofsteel/tearsofsteel-4k-tiff/README.txt'),
           ('CC BY 3.0','https://creativecommons.org/licenses/by/3.0/'),
           ('OpenJPEG','https://github.com/uclouvain/openjpeg/tree/v2.5.4'),
           ('libgail','https://github.com/Josephur/libgail/releases/tag/v1.1.0'),
           ('scikit-image','https://scikit-image.org/docs/stable/api/skimage.metrics.html'),
           ('jpylyzer','https://jpylyzer.openpreservation.org/')]
    x=40
    for label,url in links:
        width=pdfmetrics.stringWidth(label,'B',9.5)
        text(x,694,label,9.5,'B',BLUE)
        c.linkURL(url,(x,H-698,x+width,H-683))
        x+=width+16
    text(40,719,'Local reference   /   Kakadu SDK 8.6.2, cinema profile and stripe API documentation.',9.5,'L',GRAY)

def camera():
    from examples import preview
    page(8,'Camera sources','Six new RAW scenes',
         'These are display previews of the 4K reference frames. Four Blackmagic DNGs and two high-resolution stills add fine detail and sensor noise to the original six graded film frames.')
    labels=['Blackmagic Pocket 6K Pro','Blackmagic Pocket 4K','Blackmagic Pocket 4K',
            'Blackmagic URSA 4K','Sony a7C','Panasonic S5 II']
    for i,s in enumerate(SOURCES):
        x=40+i%2*274
        y=142+i//2*149
        width,h=258,258*1716/4096
        c.drawImage(ImageReader(preview(i)),x,H-y-h,width,h)
        text(x,y+123,s['scene'],11,'H')
        text(x+width,y+123,labels[i],9.5,'B',GRAY,'right')
        label=next(d for d in analysis.inputs if d['corpus']=='camera' and d['id']==s['id'])
        u,v=label['raw_size']
        text(x,y+136,f"RAW #{s['id']}    /    {u} x {v}    /    {s['depth']}",8.5,'B',TEAL)
        c.linkURL(s['url'],(x,H-y-139,x+width,H-y))
    text(40,615,'Preparing a common reference',14,'H')
    para(635,'LibRaw via rawpy 0.28 uses AHD, camera white balance and automatic brightness. We crop the 16-bit linear sRGB image to Scope, resample with Lanczos and use the same XYZ transfer as the film set. The URSA crop is upscaled from 4000 to 4096 pixels wide. All codecs receive identical developed frames.',size=10.3,leading=13)
    para(689,'Sources are CC0 samples from raw.pixls.us. Click a preview for the original. The 6144 × 3456 frame is a camera DNG. These are individual frames, so the test cannot assess motion or RAW video decoding.',size=10.3,leading=13,color=INK)
    c.linkURL('https://raw.pixls.us/',(40,H-725,563,H-676))

def stress():
    page(9,'GPU diagnostics','When the GPU path breaks down',
         '4K camera inputs exposed an intermittent CUDA error and CPU fallback on both GPU backends. A requested GPU device alone does not establish that every frame ran entirely on the GPU.')
    text(40,153,'In-memory encoding   /   230 Mbit/s',13,'H')
    body=[]
    for m in ['cuda1','cuda3','cuda6','vk1','vk3','vk6']:
        t=next(t for t in read('camera','timings') if t['k']=='4' and t['mbps']=='230' and t['mode']==m and t['operation']=='enc')
        per=[int(t['frames'])*1e9/int(t['ns_'+j]) for j in '123' if t['ns_'+j]]
        fails=sum(f['command'][12].endswith('/230/enc-'+m) for f in analysis.failures)
        body.append([('CUDA' if m.startswith('cuda') else 'Vulkan')+' × '+m[-1],
            f"{analysis.timing['film',4,230,m,'enc',0]:.2f}",f"{float(t['fps']):.2f}" if per else "Failed",
            f"{min(per):.2f} – {max(per):.2f}" if per else "–",str(len(per))+' × '+t['frames'] if per else "0",fails])
    table(167,['Backend × slots','Film fps','Camera fps','Camera range','Runs × frames','Failures'],body,
          [48,203,286,393,489,560],20,size=9.5)
    para(326,'Failures count logged worker errors for this setting. The standard job times three 24-frame batches. After an error, the harness tries three six-frame batches, then separate six-frame processes if necessary. Only completed runs count toward speed. CUDA with one slot has no completed camera batch.',size=10,leading=13)
    jobs=len(analysis.failures)
    para(376,f'Across all targets the worker logged {jobs} failed jobs. CUDA reported a misaligned address at stream synchronization. Logs also show Tier-1 buffer overflow and CPU fallback. The underlying cause remains unconfirmed. Warning capture began partway through the sweep.',size=10,leading=13,color=INK)
    text(40,437,'Independent check with the packaged gail-enc tool',13,'H')
    data=read('camera','diagnostics')
    scores=read('camera','diagnostic_quality')
    body=[]
    for b in ('cuda','vulkan'):
        for step in ('2','4','8'):
            rows=[d for d in data if d['backend']==b and d['step']==step]
            if not rows: continue
            passed=[float(d['cli_fps']) for d in rows if d['passed']=='True']
            q=[float(t['psnr_db']) for t in scores if t['backend']==b and t['step']==step]
            body.append([('CUDA' if b=='cuda' else 'Vulkan'),step,f'{len(passed)} / {len(rows)}',
               sum(int(t['fallbacks']) for t in rows), f'{median(passed):.2f}' if passed else '–',
               f'{mean(q):.3f}' if q else '–'])
    table(449,['Backend','Step','OK / tried','Fallbacks','CLI fps','PSNR dB'],body,[48,200,288,379,463,559],18)
    para(595,'At default step 1, four single-image CUDA tests fell back to CPU — Branches, Workshop, Leaves and Brickwork. The batch test uses six slots at 230 Mbit/s. Each step stops at the first error or fallback, or after three clean 24-frame runs. Step 8 completed on both backends.',size=10,leading=13)
    base=mean(float(analysis.samples['camera',i,4,230,'cuda3']['psnr_db']) for i in IDS)
    val8=mean(float(q['psnr_db']) for q in scores if q['backend']=='cuda')
    para(642,f'Step 8 CUDA averaged {val8:.3f} dB vs {base:.3f} dB for the default worker on these scenes. We scored the last six outputs of the first clean batch. The CLI reads and writes files and reports its own elapsed time. Its fps cannot be compared directly to the in-memory results.',size=10,leading=13,color=INK)

    helpers=read('camera','fallback')
    v=[float(t['median_fps']) for t in helpers if t['backend']=='vulkan']
    para(691,f'Requesting 24 CPU threads instead of one still gave CUDA errors at three and six slots. Vulkan logged fallback and reached {v[0]:.2f} and {v[1]:.2f} fps respectively on the same camera inputs.',size=10,leading=13)

def matched():
    page(10,'Direct comparison','What if the files are the same size?',
        'Kakadu used more bytes on some shots. To isolate the effect, we re-encoded every scene with Kakadu at each alternative’s achieved size, starting from the 230 Mbit/s outputs.')
    data=rows('matched_encodes.csv')
    others=[m for m in MAIN if m!='kdu24']
    def values(k,m,field):
        return [float(t[field]) for t in data if t['mode']==m and t['k']==str(k)]
    text(40,153,'Average Kakadu advantage at matched size',14,'H')
    body=[[NAMES[m]]+[f'{mean(values(k,m,f)):+.{dp}f}' for k in (2,4)
                      for f,dp in [('gain_db',4),('gain_ssim',6)]] for m in others]
    table(165,['Compared with','2K dB','2K SSIM','4K dB','4K SSIM'],body,[48,242,354,449,561],19)
    residual=max(abs(int(t['byte_delta'])) for t in data)
    para(280,f'Positive numbers favour Kakadu. Each cell averages 12 paired comparisons. For each target we tried up to three byte budgets and chose the closest size before looking at quality. All {len(data)} pairs were within {residual} bytes. The reruns do not enter the speed grades.',size=10,leading=13)
    text(40,342,'4K PSNR difference by scene',14,'H')
    text(562,342,'Kakadu minus alternative, dB',9.5,'B',GRAY,'right')
    body=[]
    for scene in analysis.source.values():
        scores={t['mode']:float(t['gain_db']) for t in data if t['k']=='4' and t['scene']==scene}
        body.append([scene]+[f'{scores[m]:+.4f}' if abs(scores[m])>=.00005 else '0.0000' for m in others])
    table(354,['Scene','OpenJPEG','libgail CPU','CUDA','Vulkan'],body,[48,241,353,455,561],18)
    extreme=next(t for t in data if t['k']=='4' and t['frame']=='3500' and t['mode']=='opj24')
    text(40,618,'The largest gap at a common target',13,'H')
    para(639,f"On film frame 3500, Kakadu originally used 230.02 Mbit/s and OpenJPEG used 217.82. Kakadu’s PSNR lead fell from 0.380 dB to {float(extreme['gain_db']):.3f} dB after size matching. This direct test complements the log-rate estimates in the overview.",size=10.5,leading=14)
    para(696,'gail-check flagged the whole 4K component on all four rematches for film frame 3500. Each 2K portion was within the limit. See page 4 for the distinction.',size=10.5,leading=14,color=INK)

def appendix():
    page(11,'Appendix   /   outside cinema','OpenJPEG coding switches',
         'OpenJPEG clears the code-block switches when applying a cinema profile. These generic Part 1 tests cover all 64 combinations separately, using the 2K Branches scene (5415), 24 threads and a 150 Mbit/s equivalent target.')
    text(40,160,'All 64 masks   /   frames per second',13,'H')
    for x,op,title in [(40,'enc','Encode'),(314,'dec','Decode')]:
        text(x,186,title,11,'H')
        peak=max(styles[i,op] for i in range(64))
        for j in range(8):
            for i in range(8):
                s=8*j+i
                v=styles[s,op]
                u=x+31+i*27
                y=210+j*21
                fraction=v/peak
                color='#%02x%02x%02x'%tuple(round(a+(b-a)*fraction) for a,b in [(239,0),(246,109),(246,108)])
                rect(u,y,26,20,color)
                if j==0: text(u+13,y-6,f'+{i}',8,'B',GRAY,'center')
                if i==0: text(x+23,y+13,8*j,8.5,'B',GRAY,'right')
                text(u+13,y+13,f'{v:.1f}',8,'B','#FFFFFF' if fraction>.60 else INK,'center')
    para(399,'Read each mask by adding its row and column. Darker cells are faster within each panel. The unmodified mode is in the upper left. Each timed pass contains one frame, so small differences are noisy.',size=10)
    text(40,449,'Single switches and lossless reference',14,'H')
    labels={0:'Default',1:'Bypass',2:'Reset',4:'Terminate each pass',8:'Vertical causal',
            16:'Predictable termination',32:'Segmentation symbols',64:'Lossless 5/3'}
    body=[]
    for s,name in labels.items():
        q=styles[s,'score']
        body.append([name,str(s) if s<64 else 'n/a',f"{styles[s,'enc']:.1f}",f"{styles[s,'dec']:.1f}",
                     f"{int(q['bytes']):,}",f"{float(q['psnr_db']):.2f}" if s!=64 else 'Exact'])
    table(462,['Setting','Mask','Enc fps','Dec fps','Bytes','PSNR dB'],body,[48,239,314,387,478,561],20)
    para(667,'Mask 18 produced a PTERM warning on this scene. The film run had warnings for masks 16, 17, 19 and 27. The uncapped reversible 5/3 control reproduced the input exactly. The 64 masks use irreversible 9/7 coding and are excluded from the cinema recommendation.',size=10.5)

def main():
    global c
    load()
    c=Canvas(str(OUT/'cinema-jpeg2000.pdf'),pagesize=(W,H))
    c.setTitle('JPEG 2000 for digital cinema | 2K and 4K Scope')
    c.setAuthor('Cinema codec benchmark')
    for draw in [opening,throughput,quality,limits,tuning,detail,methods,camera,stress,matched,appendix]: draw()
    c.save()

if __name__=='__main__': main()

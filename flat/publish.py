"""Generate the Flat-only technical report and decision summary from measured CSVs."""
from pathlib import Path
from statistics import mean,median
import json,math
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
import report as r
from report import W,H,INK,TEAL,BLUE,ORANGE,GRAY,PALE,COLORS,NAMES,text,line,rect,para,table,page,legend
from frames import SIZES,FLAT
from hosts import both,SECOND
from compare import Comparison,OUT,read,save,GROUPS
from bench import MAIN,RATES
from examples import display
from score import pixels,LIMIT

def fmt(t,d=2):
    return f'{float(t):.{d}f}' if t is not None and t!='' else '–'

def db(k,rate,m,field='psnr_db'):
    return A.index[k,rate,m].get(field)

def span(values):
    a=[v for v in values if v!=None]
    return max(a)-min(a)

def start(name,title):
    r.c=Canvas(str(OUT/name),pagesize=(W,H))
    r.c.setTitle(title+' | Cinema Flat 1.85')
    r.c.setAuthor('JPEG 2000 cinema benchmark')
    r.FOOTER='FLAT 1.85    /    1998 × 1080    /    3996 × 2160    /    24 fps'

def link(x,y,label,url):
    text(x,y,label,9,'B',BLUE)
    width=pdfmetrics.stringWidth(label,'B',9)
    r.c.linkURL(url,(x,H-y-4,x+width,H-y+10))

def grades():
    page(1,'Flat   /   Production choices','Cinema encoding at a fixed size',
        'Each test starts from a finished 12-bit Flat master. Both machines read identical pixels. The six graded film shots and six camera scenes have equal weight. All results here use a 230 Mbit/s target.')
    for x,head,winner,note in [
        (40,'CPU ONLY   /   BOTH MACHINES','Kakadu','Best CPU performer. Plan offline time for 4K mastering on both systems.'),
        (314,'RTX 2080 SUPER','libgail CUDA','Use for 2K and for 4K playback. Choose Kakadu for repeatable mixed-source 4K encoding.')]:
        rect(x,144,258,88,'#E3F3EF')
        text(x+12,163,head,9,'H',TEAL)
        text(x+12,187,winner,16,'H')
        para(205,note,x+12,232,9.5,12)
    text(40,260,'Grades and best throughput',14,'H')
    text(561,260,'Frames per second',10,'B',GRAY,'right')
    body=[]
    for prefix,host in [('Ryzen',A),('i7',B)]:
        for u,v in zip(host.grades2,host.grades):
            body.append([prefix+'   '+u['implementation'],u['grade'],fmt(u['enc_fps']),fmt(u['dec_fps']),
                         v['grade'],fmt(v['enc_fps']),fmt(v['dec_fps'])])
    table(272,['Machine and path','2K','Encode','Decode','4K','Encode','Decode'],body,
          [48,230,299,367,418,487,561],20,emph=(1,4),size=9.8)
    para(471,'The grade uses the slower of the best encode and decode speeds. A+ starts at 48 fps, A at 24, B at 12 and C at 4.8. D is below 4.8. Hold overrides speed for a failed encoding job at that resolution or a confirmed limit or structural violation at the grading point.',size=10,leading=13)
    text(40,535,'What changes in production',14,'H')
    para(558,'Every 4K CUDA film encoding configuration failed, including short retries. Vulkan completed the sweep with CPU fallback. OpenJPEG remains useful for independent checks. libgail CPU provides an offline fallback. See page 7 of the technical report for the failure counts.',size=10.5,leading=14)
    para(618,'On the i7-4930K, the Radeon RX 580 advertises only 64-wide Vulkan subgroups. libgail needs 32. The card was visible, but both GPU paths on that machine were unavailable. CPU results are measured separately.',size=10.5,leading=14)
    text(40,682,'Reading the results',12,'H')
    para(702,'Each direction can select a different setting. Missing timings are marked with a dash. Short runs measure throughput, with no guarantee of uninterrupted playback. See host_grades.csv for the settings.',size=10,leading=13)

def picture():
    page(2,'Flat   /   Quality verdict','How close are the pictures?',
        'OpenJPEG decoded the saved streams for scoring against their own uncompressed Flat references. Higher PSNR and SSIM indicate closer reconstructions. The five main paths use 24 CPU threads or three GPU slots.')
    text(40,154,'Quality at 230 Mbit/s',14,'H')
    body=[[NAMES[m]]+[fmt(db(k,230,m,f),dp) for k in (2,4)
        for f,dp in [('psnr_db',3),('ssim_y',5)]]+[fmt(db(4,230,m,'actual_mbps'))] for m in MAIN]
    table(167,['Path','2K dB','2K SSIM','4K dB','4K SSIM','4K Mbit/s'],body,
          [48,211,301,378,466,561],21)
    gap=span([db(4,230,m) for m in MAIN])
    sgap=span([db(4,230,m,'ssim_y') for m in MAIN])
    single=read('','single_frames')
    standalone_db=mean(float(t['psnr_db']) for t in single)
    standalone_ssim=mean(float(t['ssim_y']) for t in single)
    para(314,f'The four complete 4K paths span {gap:.3f} dB and {sgap:.5f} SSIM. A separate single-frame CUDA run averaged {standalone_db:.3f} dB and {standalone_ssim:.5f} SSIM. Eight of those 12 images logged CPU fallback. Its scores are excluded from the batch table.',size=10.7,leading=14)
    text(40,375,'Direct check at nearly identical file sizes',14,'H')
    body=[]
    for m in MAIN:
        if m=='kdu24':continue
        group=[[t for t in matches if int(t['k'])==k and t['mode']==m] for k in (2,4)]
        body.append([NAMES[m]]+[f"{mean(float(t[f]) for t in subset):+.{precision}f}" if subset else '–'
               for subset in group for f,precision in [('gain_db',4),('gain_ssim',6)]])
    table(388,['Kakadu minus','2K dB','2K SSIM','4K dB','4K SSIM'],body,[48,241,349,447,561],20)
    limit=max(abs(int(t['byte_delta'])) for t in matches)
    para(508,f'Positive values favour Kakadu. We matched each other encoder’s output size before scoring. All {len(matches)} pairs were within {limit} bytes. The 4K CUDA row covers only six camera frames. All other cells cover 12 scenes.',size=10.5,leading=14)
    rect(40,578,532,117,'#E3F3EF')
    text(54,606,'Choose on reliability and speed',15,'H',TEAL)
    para(629,'The measured average differences give little reason to favour one encoder for visible quality. A blinded projection test is still needed to establish visibility. The offline viewer compares randomized 4K crops against the originals and shows absolute errors at 50 and 230 Mbit/s.',54,499,10.5,14,INK)
    text(40,722,'The technical report separates the two source sets and covers the complete bitrate sweep.',9.5,'B',GRAY)

def photos():
    page(1,'Flat   /   Source selection','Twelve full-height reference frames',
        'Every source covers 3996 × 2160 before scaling. There is no upsampling, stretching or added border. Both sizes are generated directly from the same linear-light crop at exactly 37:20.')
    for j,t in enumerate(x for x in A.inputs if x['profile']==4):
        x=40+(j%3)*181
        y=141+(j//3)*128
        base=Path('.cache/camera' if t['corpus']=='camera' else '.cache')
        img=pixels(base/f"4k/ref/{t['index']}.xyz",4)
        preview=display(img.reshape(540,4,999,4,3).mean(axis=(1,3),dtype='f')).resize((703,380))
        r.c.drawImage(ImageReader(preview),x,H-y-92,170,92)
        r.c.linkURL(t['url'],(x,H-y-92,x+170,H-y))
        text(x,y+105,t['scene'],10,'H')
        title=t.get('title') or ['Pocket 6K Pro','Pocket 4K','Pocket 4K','URSA 4K','Sony a7C','Lumix S5 II'][t['index']]
        text(x+170,y+105,title,8.3,'B',TEAL,'right')
        w,h=t['source_size']
        text(x,y+117,f"#{t['frame']}    /    {w} × {h}    /    {t['depth']}",8,'B',GRAY)
    para(672,'Netflix Open Content supplied the 16-bit Chimera and Sparks TIFFs. The camera frames include four Blackmagic DNGs and two stills from raw.pixls.us. These monitor previews show the reference images after conversion. Click a shot for the original.',size=10,leading=13)
    link(40,728,'Netflix Open Content','https://opencontent.netflix.com/')
    link(170,728,'CC BY 4.0','https://creativecommons.org/licenses/by/4.0/')
    link(250,728,'raw.pixls.us','https://raw.pixls.us/')
    link(330,728,'CC0','https://creativecommons.org/publicdomain/zero/1.0/')
    link(413,728,'Flat format reference','https://dcpomatic.com/faq/31')

def graph(host,x,y,k,field):
    speed=field.endswith('fps')
    title={'enc_fps':'Encode fps','dec_fps':'Decode fps','psnr_db':'PSNR in dB','ssim_y':'SSIM on Y′'}[field]
    text(x,y,f'{k}K   /   '+title,12,'H')
    def measure(rate,m):return host.index[k,rate,m].get(field)
    points=[float(measure(rate,m)) for m in host.main for rate in RATES if measure(rate,m)]
    low=0 if speed else min(points)
    high=max(points)
    step=next(n for n in [.0001,.0002,.0005,.001,.002,.005,.01,.02,.025,.05,.10,.2,.5,1,2,3,4,5,6,8,10,12,15,20,25,30,40,50,60,100] if n*5>=(high-low))
    low=math.floor(low/step)*step
    high=math.ceil(high/step)*step
    if field=='ssim_y':high=min(1,high)
    X=lambda t:x+40+205*(t-50)/200
    Y=lambda t:y+153-136*(t-low)/(high-low)
    for i in range(round((high-low)/step)+1):
        v=low+i*step
        line(X(50),Y(v),X(250),Y(v))
        text(x+34,Y(v)+3,f'{v:.{4 if step<.001 else 3}f}' if step<.1 else f'{v:g}',8,'L',GRAY,'right')
    if speed and high>=24:
        r.c.setDash(3,2)
        line(X(50),Y(24),X(250),Y(24),INK,1)
        r.c.setDash()
    for rate in RATES:text(X(rate),y+166,rate,8,'L',GRAY,'center')
    for j,m in enumerate(host.main):
        last=None
        for rate in RATES:
            v=measure(rate,m)
            if not v:
                last=None
                continue
            point=X(rate),Y(v)
            if last is not None:
                if j and not speed:r.c.setDash(j+1,2)
                line(*last,*point,COLORS[m],1.5)
                r.c.setDash()
            r.c.setFillColor(HexColor(COLORS[m]))
            r.c.circle(point[0],H-point[1],2.2 if speed else 3.3-j*.53,fill=1,stroke=0)
            last=point

def charts(n,host,title,quality=False):
    page(n,'Flat   /   Rate sweep',title,
          'Horizontal axes show the target picture rate in Mbit/s. The CPU tests request 24 threads. '
          + ('The GPU tests allow three frames in flight. ' if host is A else '')
          + 'The charts combine both source sets, with a separate scale for each panel.')
    if host is B:
        for j,m in enumerate(B.main):
            rect(40+125*j,143,8,8,COLORS[m])
            text(53+125*j,150,NAMES[m],9.5,'B')
    else:legend(150)
    for i,k in enumerate((2,4)):
        for j,field in enumerate(('psnr_db','ssim_y') if quality else ('enc_fps','dec_fps')):
            graph(host,40+j*273,184+i*198,k,field)
    if quality:
        text(40,594,'Kakadu as a size reference',13,'H')
        table(604,['Target Mbit/s','2K actual','2K ratio','4K actual','4K ratio'],
              [[t]+[v for k in (2,4) for v in (fmt(db(k,t,'kdu24','actual_mbps')),fmt(36/db(k,t,'kdu24','bpp'),1)+'×')] for t in RATES],
              [48,246,353,457,560],17,size=9)
    else:
        text(40,589,'Real-time playback at 24 fps',13,'H')
        passed=[NAMES[m] for m in host.main if all(host.fps(4,t,m,'dec')>=24 for t in RATES)]
        para(611,('The following 4K decoders averaged at least 24 fps at every target in the sweep — '+', '.join(passed)+'.' if passed else 'No full-resolution 4K decoder averaged 24 fps at every target in the sweep.')+' The dashed line marks real time where it falls within the range. The test measures batch throughput. Single frames can still miss their deadlines.',size=10.6,leading=14)
        if host is A:
            note='No 4K CUDA encoding curve appears because no setting completed both the camera and film tests. The Vulkan path can fall back to CPU on individual frames. See page 7 for the full stability check.'
        else:
            p=host.fps(4,230,'kdu24','dec',1)
            note=f'The i7 has 12 logical processors. Use the next page to compare alternative settings. At 230 Mbit/s a half-size Kakadu decode produced 1998 × 1080 previews at {p:.1f} fps with 24 requested threads.'
        para(675,note,size=10.6,leading=14,color=INK)

def tuning():
    page(5,'Flat   /   Tuning','Thread count and GPU concurrency',
        'Throughput in frames per second at 230 Mbit/s. CPU settings give requested threads. GPU settings give maximum simultaneous frames on the RTX. A dash means no completed result or no available GPU.')
    body=[]
    for name,group in GROUPS.items():
        for m in group:
            label=m.removeprefix('opj').removeprefix('kdu').removeprefix('cpu').removeprefix('cuda').removeprefix('vk')
            body.append([name+'   '+label]+[fmt(host.fps(k,230,m,op)) if m in host.modes else '–' for host in (A,B)
                                                      for k in (2,4) for op in ('enc','dec')])
    text(279,151,'Ryzen 9 3900XT',11,'H',TEAL,'center')
    text(463,151,'Core i7-4930K',11,'H',TEAL,'center')
    table(159,['Setting']+['2K E','2K D','4K E','4K D']*2,body,[48,203,254,305,356,407,458,509,560],18,size=9.4)
    para(484,'E means encode and D means decode. The CPU 24x2 setting permits two frames at once. At 24 requested threads, the i7 runs more workers than it has logical processors.',size=10,leading=13)
    text(40,532,'4K preview decoding at 230 Mbit/s',13,'H')
    table(547,['Decoder','Ryzen half','Quarter','i7 half','Quarter'],
          [[NAMES[m]]+[fmt(host.fps(4,230,m,'dec',n),1) if m in host.main else '–' for host in (A,B)
                         for n in (1,2)] for m in MAIN],[48,260,357,456,560],19)
    para(691,'The main settings on each host read common streams at half and quarter dimensions, giving 1998 × 1080 and 999 × 540. Reduced-resolution runs are separate from the full-size grades.',size=10.5,leading=14)

def sources():
    page(6,'Flat   /   Content effects','Same dimensions, different pictures',
        '4K at 230 Mbit/s. Each group of six scenes has the same dimensions and decoded byte count. Variation here reflects the picture content, codec behaviour and timing variability.')
    text(40,151,'Ryzen and RTX   /   frames per second',13,'H')
    table(164,['Path','Film enc','RAW enc','Film dec','RAW dec'],
          [[NAMES[m]]+[fmt(A.timing[g,4,230,m,op,0]) for op in ('enc','dec') for g in ('film','camera')] for m in MAIN],
          [48,241,352,456,560],19)
    text(40,310,'4K quality by scene   /   PSNR in dB',13,'H')
    rows=[]
    for (group,i),label in A.source.items():
        rows.append([label]+[fmt(A.samples.get((group,i,4,230,m),{}).get('psnr_db')) for m in MAIN])
    table(322,['Scene','OpenJPEG','Kakadu','libgail CPU','CUDA','Vulkan'],rows,[48,207,289,394,478,560],19)
    q=[float(t['psnr_db']) for t in A.samples_at(4,230,'kdu24')]
    para(601,f'Kakadu spans {span(q):.2f} dB across scenes at this single target. The first six rows use graded film material and the last six use developed camera RAW. A large difference between scenes does not establish which image looks better.',size=10.5,leading=14)
    para(670,'The viewer uses a 512 × 288 centre crop from each 4K reference and its actual reconstructions. The images are converted to 8-bit sRGB for monitoring. Metrics always use the complete 12-bit Flat picture.',size=10.5,leading=14,color=INK)

def reliability():
    page(7,'Flat   /   Reliability','What completed on the RTX?',
        'The worker explicitly requested CUDA or Vulkan. A device name confirms selection. A fallback warning means some work went to the CPU. Failed attempts count even when the retry produced good images.')
    data=[t for t in A.combined_times if t['operation']=='enc' and t['k']=='4'
          and t['mode'].startswith(('cuda','vk'))]
    def failure(group,m,t):
        return sum(row['command'][12].endswith(f"/{t}/enc-{m}") and
                   ('camera' in row['command'][12])==(group=='camera') for row in A.failures)
    rows=[]
    for t in data:
        if t['mbps']!='230':continue
        seconds=[1e-9*int(t['ns_'+j]) for j in '123' if t['ns_'+j]]
        rates=[int(t['frames'])/s for s in seconds]
        rows.append([t['corpus'].title()+'   '+t['mode'],f"{len(rates)} × {t['frames']}" if rates else '–',
           fmt(t['fps']),f"{min(rates):.1f} – {max(rates):.1f}" if rates else '–',
           failure(t['corpus'],t['mode'],230),'Yes' if 'fallback' in t['warnings'] else ('–' if not rates else 'No')])
    text(40,155,'4K encode   /   230 Mbit/s',13,'H')
    table(167,['Source and mode','Runs × frames','fps','Range','Errors','Fallback'],rows,[48,260,316,411,480,560],18,size=9.5)
    para(422,'Errors count failed worker invocations. Fallback refers to warnings from successful processes including warm-up. The normal job times three batches of 24. An error triggers a three-batch retry of six frames, then up to three independent six-frame jobs.',size=10,leading=13)
    text(40,484,'Failures across all 4K encode attempts by target',13,'H')
    table(496,['Path','50','100','150','200','230','250'],[[name]+[sum(f['command'][2]==b and f['command'][5]=='4' and int(f['command'][6])==rate for f in A.failures) for rate in RATES] for b,name in [('cuda','CUDA'),('vulkan','Vulkan')]],
          [48,193,263,332,408,481,560],19)
    para(573,'A CUDA misaligned-address error occurred during stream synchronization. Logs also recorded Tier-1 buffer overflow and CPU fallback. These observations do not identify the underlying cause. Failed work is excluded, so production throughput may be lower.',size=10.5,leading=14)
    singles=read('','single_frames')
    passed=sum(v['success']=='True' for v in singles)
    falls=sum(v['fallback']=='True' for v in singles)
    para(635,f'The standalone gail-enc CUDA check at 230 Mbit/s completed {passed} of 12 isolated images, with CPU fallback logged on {falls}. These fresh processes are excluded from the batch results.',size=10,leading=13)
    text(40,675,'Implications for a GPU upgrade',12,'H')
    para(693,'The i7 can run libgail on its CPU. The RX 580 reports a fixed Vulkan subgroup size of 64 and the encoder needs 32. Test any replacement on the intended material. A CUDA card is one option.',size=10.5,leading=14)
    link(40,730,'libgail hardware requirements','https://github.com/Josephur/libgail/blob/v1.1.0/docs/LIBRARY.md#supported-hardware')

def limits():
    page(8,'Flat   /   Delivery checks','Compression and byte limits',
        'At 24 fps a 250 Mbit/s picture budget allows 1,302,083 bytes per frame, including headers. A 2K component must fit 1,041,666 bytes. In 4K, we independently check that component limit on the 2K portion.')
    text(40,156,'Ryzen workstation   /   250 Mbit/s',14,'H')
    body=[]
    for k in (2,4):
        for m in MAIN:
            t=A.index[k,250,m]
            if t.get('peak_bytes'):
                body.append([f'{k}K   '+NAMES[m],fmt(t['actual_mbps']),f"{t['peak_bytes']:,}",
                    f"{t['peak_bytes']-LIMIT:+,}",t['over_limit'],t['failed']])
            else:body.append([f'{k}K   '+NAMES[m]]+['–']*5)
    table(168,['Path','Mbit/s','Peak bytes','vs cap','Over cap','QC flags'],body,[48,253,347,429,502,562],19)
    para(402,'The rate column gives the achieved average. A positive byte difference means the largest frame crossed the cap. The last column counts gail-check flags, which can include full 4K component checks. Missing results are omitted from totals.',size=10.3,leading=14)
    text(40,469,'Independent checks by machine',14,'H')
    body=[]
    for label,host in [('Ryzen',A),('i7',B)]:
        for at in (False,True):
            q=[v for v in host.quality if v['style']=='-1' and (v['mbps']=='250')==at]
            body.append([label+('   250' if at else '   ≤ 230'),len(q),
              sum(int(t['bytes'])>LIMIT for t in q),sum(int(t['max_2k_component'])>1041666 for t in q),
              sum(t['jpylyzer']!='True' for t in q),sum(t['cinema_check']!='True' for t in q)])
    table(482,['Host and rate','Frames','Over cap','Base overs','Invalid J2C','QC flags'],body,[48,218,299,391,478,560],19)
    para(601,'Each count covers one saved stream per scene and configuration, including thread and slot variants. Base overs count 2K component breaches. jpylyzer assesses codestream structure. See quality.csv for the complete error text and component lengths.',size=10.5,leading=14)
    para(674,'Leave margin below the maximum and validate the complete DCP with the intended server. Neither the frame checks nor short speed runs certify projection compatibility.',size=10.5,leading=14,color=INK)
    link(40,725,'Digital Cinema System Specification','https://dcss.dcimovies.com/latest/dcss.html')

def methods():
    page(9,'Flat   /   Method','What the benchmark measures',
         'Every timed encode begins after reading a fixed Flat frame into RAM. Decode jobs read common OpenJPEG streams. The same binary ran on both workstations under Ubuntu 26.04.1.')
    y=152
    def block(title,note):
        nonlocal y
        text(40,y,title,12.6,'H')
        y=para(y+18,note,size=10,leading=13)+16
    total=len(A.quality)+len(B.quality)
    block('Independent size checks',f'Every source was cropped to the largest centred 37:20 rectangle within active pixels. Lanczos generated both sizes directly in linear light. Each 2K file is 12,947,040 bytes and each 4K file 51,788,160 bytes, with three 12-bit codes in 16-bit words per pixel. Both hosts verified SHA-256. The SIZ markers on {total:,} saved outputs confirmed the raster, precision and full sampling.')
    block('Film and camera preparation','Chimera and Sparks by Netflix, CC BY 4.0. We interpreted the TIFFs as P3-D65 PQ and BT.2020 PQ respectively. After PQ inversion and conversion to P3-D65 we scaled by 100 cd/m² and rolled off peaks above 0.5. This is a benchmark trim. Camera RAW used LibRaw AHD, camera white balance and auto brightness to produce linear sRGB. Both sets use D65 XYZ scaled by 48/52.37 with gamma 2.6.')
    block('Timing and aggregation','Each process warms one frame and normally measures three six-frame CPU batches or three 24-frame GPU batches. The clock includes layout conversion, codec work, host transfers and waiting for final output. It excludes storage, startup, RAW processing, resizing and scoring. We combine the two medians by averaging seconds per frame. Only completed jobs contribute speeds. Both desktops were shared.')
    block('Encoders and controls','OpenJPEG 2.5.4 uses cinema profiles. Kakadu 8.6.2 uses stripe APIs. libgail 1.1.0 uses CPU, CUDA 13 or Vulkan, with one CPU thread requested for GPU runs. Generic OpenJPEG masks 0–63 and a reversible control run separately on the first 2K frame of each set. These controls are outside cinema grading. Full results are in timings.csv.')
    delta=A.deltas+B.deltas
    block('Quality and decoder checks',f"scikit-image computes PSNR across all three 12-bit components and Gaussian SSIM on Y′, sigma 1.5, peak 4095. We average each image equally. Across {len(delta):,} decoder comparisons the largest difference from OpenJPEG was {max(int(t['max_delta']) for t in delta)} code value, including reduced sizes. Matching tests adjust Kakadu’s byte target up to three times per source.")
    block('Hardware and independent checks','The Ryzen 9 3900XT has 12 cores and 24 logical CPUs with an 8 GB GeForce RTX 2080 SUPER. The i7-4930K has six cores and 12 logical CPUs with an 8 GB Radeon RX 580. FFmpeg independently reproduced PSNR on the first film and camera shots in both sizes on each host. The offline viewer offers 192 comparisons across scenes, bitrates and codecs.')
    assert y<705,y
    for x,name,url in [(40,'OpenJPEG','https://github.com/uclouvain/openjpeg/tree/v2.5.4'),(129,'libgail','https://github.com/Josephur/libgail/releases/tag/v1.1.0'),
      (190,'scikit-image','https://scikit-image.org/docs/stable/api/skimage.metrics.html'),(284,'jpylyzer','https://jpylyzer.openpreservation.org/'),(363,'ST 2084 PQ','https://colour.readthedocs.io/en/latest/generated/colour.models.eotf_ST2084.html')]:link(x,720,name,url)

def main():
    global A,B,matches
    assert FLAT
    A,B,diff=both()
    A.write()
    matches=read('','matched_encodes')
    start('flat-overview.pdf','Flat codec recommendations')
    grades()
    picture()
    r.c.save()
    start('flat-benchmark.pdf','Flat benchmark and validation')
    photos()
    charts(2,A,'Ryzen 9 3900XT and RTX 2080 SUPER')
    charts(3,A,'Fidelity as the bitrate rises',True)
    charts(4,B,'Core i7-4930K on CPU')
    tuning()
    sources()
    reliability()
    limits()
    methods()
    r.c.save()

if __name__=='__main__':main()

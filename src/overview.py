"""Decision report based on the two independent suites and optional second host."""
from statistics import mean, median
from reportlab.pdfgen.canvas import Canvas
import report as r
from report import text,para,rect,line,page,table,INK,TEAL,GRAY,ORANGE
from compare import OUT,LABELS,save,read
from hosts import both
from bench import MAIN,RATES

def card(x,y,title,big,note):
    rect(x,y,258,81,'#E4F4EF')
    text(x+12,y+18,title,9,'H',TEAL)
    text(x+12,y+41,big,16,'H')
    assert para(y+57,note,x+12,235,9.6,12)<=y+82

def suitable(a):
    page(1,'Final overview   /   Decisions','Which codec should we use?',
        'Digital cinema at 24 fps, 230 Mbit/s. Twelve scenes combine six graded film frames and six RAW camera samples. The table shows the best measured settings on the Ryzen workstation.')
    card(40,139,'CPU ONLY   /   BOTH MACHINES','Kakadu','Best CPU throughput for mastering and playback. Allow extra time to master 4K.')
    card(314,139,'RTX 2080 SUPER   /   GPU','libgail CUDA','First choice for 2K and for 4K decoding. Use Kakadu for reliable mixed-source 4K encoding.')
    text(40,252,'Performance grades by implementation',14,'H')
    body=[]
    for g,h in zip(a.grades,a.grades2):
        body.append([g['implementation'],h['grade'],f"{h['enc_fps']:.2f}",f"{h['dec_fps']:.2f}",
                     g['grade'],f"{g['enc_fps']:.2f}",f"{g['dec_fps']:.2f}"])
    table(264,['Path','2K grade','Enc fps','Dec fps','4K grade','Enc fps','Dec fps'],body,
          [48,207,277,343,424,493,560],22,emph=(1,4))
    para(415,'Grades use the slower of the best encode and decode rates at each resolution. A+ means at least 48 fps, A at least 24, B at least 12, C at least 4.8 and D below 4.8. Hold overrides speed for failed encoder jobs or confirmed size or structure violations. Quality is assessed separately on page 2.',size=10,leading=13)
    text(40,479,'Where each implementation fits',14,'H')
    notes=[
        ('OpenJPEG','Use for independent decoding, verification or offline open-source work. It is the slowest CPU encoder here.'),
        ('Kakadu','Use for CPU mastering and CPU playback. Check licence terms and validate delivered streams, especially near the bitrate ceiling.'),
        ('libgail CPU','A useful offline path when a single libgail integration needs to work without a supported GPU. It trails Kakadu in 4K.'),
        ('libgail CUDA','Excellent for 2K and 4K playback. The 4K encode number reflects successes only. Repeated camera batches failed on the RTX.'),
        ('libgail Vulkan','Completed the 4K sweep on the RTX, sometimes with slow CPU fallback. The Radeon RX 580 rejected both GPU operations.')]
    for i,(name,note) in enumerate(notes):
        y=502+43*i
        line(40,y-11,572,y-11)
        text(40,y+5,name,10.6,'H')
        assert para(y+4,note,158,410,10.2,13)<=y+43
    text(40,729,'Grade settings and individual direction grades are listed in host_grades.csv.',9.5,'B',TEAL)

def paired(a):
    # Calculate every gap on a corresponding image, so the scene mix cancels.
    data=[]
    for k in (2,4):
        for m in MAIN:
            for j,q in enumerate(a.samples_at(k,230,m)):
                base=a.samples_at(k,230,'kdu24')[j]
                ref=[t for t in a.pairs if t['frame']==int(q['frame']) and t['k']==k]
                pair={t['mode']:t for t in ref}
                data.append(dict(k=k,mode=m,scene=ref[0]['scene'],frame=q['frame'],
                    gap_db=round(float(q['psnr_db'])-float(base['psnr_db']),6),
                    gap_ssim=round(float(q['ssim_y'])-float(base['ssim_y']),8),
                    matched_gap_db=round(pair[m]['matched_psnr_db']-pair['kdu24']['matched_psnr_db'],6)))
    save('vs_kakadu',data)
    return data

def quality(a):
    page(2,'Final overview   /   Picture quality','Is there a picture-quality winner?',
        'Every encoder sees the same source. OpenJPEG reconstructs the outputs for scoring, so the figures isolate encoding differences. The table uses 24 CPU threads or three GPU slots at a 230 Mbit/s target.')
    gaps=paired(a)
    rows=[]
    for m in MAIN:
        q=a.index[4,230,m]
        p=[t for t in a.pairs if t['k']==4 and t['mode']==m]
        rows.append([LABELS[m],f"{q['actual_mbps']:.2f}",f"{q['psnr_db']:.3f}",f"{q['ssim_y']:.5f}",
                     f"{mean(t['matched_psnr_db'] for t in p):.3f}",f"{mean(t['matched_ssim'] for t in p):.5f}"])
    text(40,155,'4K means across 12 scenes',14,'H')
    table(167,['Path','Mbit/s','PSNR dB','SSIM','Matched dB','Matched SSIM'],rows,[48,206,280,353,453,560],21)
    qs=[a.index[4,230,m] for m in MAIN]
    peak=max(qs,key=lambda x:x['psnr_db'])
    target=max(q['psnr_db'] for q in qs)-min(q['psnr_db'] for q in qs)
    matched=[mean(p['matched_psnr_db'] for p in a.pairs if p['k']==4 and p['mode']==m) for m in MAIN]
    sat=max(q['ssim_y'] for q in qs)-min(q['ssim_y'] for q in qs)
    para(312,f"{LABELS[peak['mode']]} has the highest average PSNR. The full range is {target:.3f} dB and {sat:.5f} SSIM. At a common bitrate per scene the estimated PSNR range is {max(matched)-min(matched):.3f} dB. Matched values interpolate in log bitrate to the lowest achieved rate among the five outputs for that scene.",size=10.5,leading=14)
    text(40,383,'How far apart are the encoders?',14,'H')
    text(562,383,'PSNR range in dB',10,'B',GRAY,'right')
    def spread(v):return max(v)-min(v)
    def span(k,rate):
        return spread([a.index[k,rate,m]['psnr_db'] for m in MAIN])
    def individual(k,rate):
        return [spread(list(map(float,scores))) for scores in zip(*[[q['psnr_db'] for q in a.samples_at(k,rate,m)] for m in MAIN])]
    xs=[48,219,335,450,561]
    table(396,['Target Mbit/s','2K means','4K means','4K median shot','4K worst shot'],
        [[str(t),f'{span(2,t):.3f}',f'{span(4,t):.3f}',f'{median(individual(4,t)):.3f}',f'{max(individual(4,t)):.3f}'] for t in RATES],xs,18)
    shot=individual(4,230)
    title=list(a.source.values())[shot.index(max(shot))]
    branch=shot[list(a.source.values()).index('Branches')]
    para(544,f'The last two columns compare the highest and lowest PSNR on each 4K scene. At 230 Mbit/s the largest gap is {max(shot):.3f} dB on {title}. The 6K Pro shot, Branches, spans {branch:.3f} dB. Matching OpenJPEG’s size directly cut the film 3500 gap to 0.026 dB. See the benchmark on page 10.',size=10.5,leading=14)
    rect(40,604,532,111,'#E4F4EF')
    text(54,628,'Choose on reliability and throughput',14,'H',TEAL)
    para(649,'At matched 4K sizes Kakadu averaged 0.027 dB above OpenJPEG and 0.0015 dB below CUDA. These small differences give no clear reason to prefer one for picture quality. There was no controlled cinema screening. Use review.html to inspect randomized 4K crops and amplified errors, then screen difficult scenes on the intended projector.',54,501,10.5,14,INK)

def remote_graph(b):
    text(40,384,'4K throughput on the i7',13,'H')
    text(562,384,'24 threads   /   fps by target Mbit/s',9.5,'B',GRAY,'right')
    for x,m in zip((40,162,258),MAIN[:3]):
        rect(x,395,8,8,r.COLORS[m])
        text(x+13,403,LABELS[m],9,'B')
    for x,op,label in [(40,'enc','Encode'),(310,'dec','Decode')]:
        text(x,425,label,10,'H')
        left=x+26
        top,base=437,517
        high=max(b.fps(4,t,m,op) for m in b.main for t in RATES)
        step=next(n for n in (.5,1,1.5,2,2.5,3,4,5,6,7,8,10,15,20) if n*4>high)
        X=lambda t:left+221*(t-50)/200
        Y=lambda v:base-(base-top)*v/(4*step)
        for i in range(5):
            y=Y(i*step)
            line(left,y,X(250),y)
            text(left-6,y+3,f'{i*step:g}',8,'L',GRAY,'right')
        for t in RATES:
            text(X(t),base+12,t,8,'L',GRAY,'center')
        for m in b.main:
            points=[(X(t),Y(b.fps(4,t,m,op))) for t in RATES]
            for a,z in zip(points,points[1:]):line(*a,*z,r.COLORS[m],1.7)
            for u,v in points:
                r.c.setFillColor(r.HexColor(r.COLORS[m]))
                r.c.circle(u,r.H-v,2,fill=1,stroke=0)

def second(a,b,diff):
    page(3,'Final overview   /   Second workstation','How the second machine compares',
        'The second workstation has a six-core Intel Core i7-4930K with 12 logical CPUs and a Radeon RX 580 with 8 GB. Both machines used the same 12-bit XYZ files, codec versions, rates and timing boundaries.')
    text(40,151,'CPU throughput at 230 Mbit/s',14,'H')
    text(562,151,'Best tested setting per direction, fps',9.5,'B',GRAY,'right')
    body=[]
    for aa,bb in [(a.grades2,b.grades2),(a.grades,b.grades)]:
        for u,v in zip(aa,bb):
            body.append([f"{v['k']}K   {v['implementation']}",v['grade'],f"{v['enc_fps']:.2f}",f"{v['dec_fps']:.2f}",
                         f"{u['enc_fps']:.2f}",f"{u['dec_fps']:.2f}"])
    table(165,['CPU path','i7 grade','i7 enc','i7 dec','Ryzen enc','Ryzen dec'],body,[48,224,299,375,468,560],21,emph=(1,2,3))
    para(331,f"Kakadu won both directions with 12 threads on the i7. Full 4K decoding missed 24 fps. A 2K preview from the 4K stream reached {b.fps(4,230,'kdu24','dec',1):.1f} fps with 24 requested threads. The sweep requests 1, 12 and 24 on both machines, so 24 oversubscribes the i7.",size=10.1,leading=13)
    remote_graph(b)
    audit=read('','host_frames')
    matches=[]
    for mode in ['opj','kdu','cpu']:
        clip=[f for f in audit if f['mode'].startswith(mode)]
        matches.append(f"{sum(f['identical']=='True' for f in clip)}/{len(clip)}")
    gap=max(abs(q['ryzen_psnr']-q['i7_psnr']) for q in diff)
    para(558,f"Identical files across machines — OpenJPEG {matches[0]}, Kakadu {matches[1]}, libgail CPU {matches[2]}. The largest change in mean PSNR for a setting was {gap:.4f} dB. Across the 250 Mbit/s CPU tests, {sum(f['ryzen_over']=='True' for f in audit)} Ryzen and {sum(f['i7_over']=='True' for f in audit)} i7 files exceeded the frame limit. Recheck sizes on the delivery host.",size=10.2,leading=14)
    text(40,627,'No eligible GPU path on the RX 580',14,'H',ORANGE)
    para(649,'With access to the render node, libgail 1.1.0 identified RADV POLARIS10. It skipped this card because its Vulkan Tier-1 encoder requires 32-wide subgroups. The Vulkan decoder also reported no usable device. CUDA was unavailable. GPU timings on this host are therefore absent. The CPU run completed independently.',size=10.4,leading=14)

def main():
    a,b,diff=both()
    r.c=Canvas(str(OUT/'codec-overview.pdf'),pagesize=(r.W,r.H))
    r.FOOTER='Ryzen 9 3900XT    /    Core i7-4930K    /    24 fps Scope'
    r.c.setTitle('Cinema JPEG 2000 | Codec grades and two-host recommendations')
    r.c.setAuthor('Cinema codec benchmark')
    suitable(a)
    quality(a)
    second(a,b,diff)
    r.c.save()

if __name__=='__main__':main()

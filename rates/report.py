from pathlib import Path
import csv
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
for name,f in [('r','Regular'),('b','Bold'),('h','Heavy'),('s','Semibold')]:
 fm.registerFont(TTFont(name,'/usr/share/fonts/truetype/lato/Lato-'+f+'.ttf'))
W,H=A4
Path('docs').mkdir(exist_ok=True)
p=Canvas('docs/cinema-jpeg2000.pdf',pagesize=A4,pageCompression=1,invariant=1)
p.setAuthor('James Gardiner')
p.setTitle('JPEG 2000 for digital cinema | Kakadu, OpenJPEG and libgail')
p.setSubject('2K and 4K Flat quality, CPU performance and GPU acceleration')
ink='#142C3E'; slate='#465E70'; teal='#006F64'; blue='#2860A5'; pale='#E5F3EE'; line='#CDD9DF'; white='#FFFFFF'; gray='#F1F5F7'; stone='#687D8D'
X=39; R=W-X; area=R-X
def box(x,y,w,h,c):
 p.setFillColor(HexColor(c)); p.rect(x,H-y-h,w,h,fill=1,stroke=0)
def text(x,y,t,sz=10,font='r',color=ink,right=False):
 t=str(t);width=fm.stringWidth(t,font,sz)
 if right:x-=width
 assert x>=0 and x+width<W, t
 p.setFillColor(HexColor(color));p.setFont(font,sz);p.drawString(x,H-y,t)
 return x+width
def para(y,t,sz=11.1,lead=15,x=X,width=area,color=ink,font='r'):
 s=''
 for w in t.split():
  if fm.stringWidth((s+' '+w).strip(),font,sz)>width:
   text(x,y,s,sz,font,color);y+=lead;s=''
  s=(s+' '+w).strip()
 text(x,y,s,sz,font,color)
 return y
def link(x,y,title,url):
 end=text(x,y,title,9.1,'b',teal);p.linkURL(url,(x,H-y-2,end,H-y+9),relative=0,thickness=0)
 return end+19
def page(n,label,title):
 box(X,32,15,5,teal)
 text(X+22,38,'DIGITAL CINEMA     /     JPEG 2000',9.1,'h',teal)
 text(R,38,label.upper(),9.1,'h',slate,True)
 box(X,51,area,.7,line)
 text(X,91,title,28,'h')
 box(X,789,area,.7,line)
 text(X,807,'James Gardiner    /    14 December 2026',9,'s',slate)
 text(R,807,f'Cinema JPEG 2000 benchmark     /     {n} of 5',9,'s',slate,True)
def read(path):
 with open(path) as f:return list(csv.DictReader(f))
cpu=read('flat/results/host_grades.csv')
base=read('flat/results/summary.csv')
gpu=read('gpu_fix/results/summary.csv')
def cval(host,imp,k,f):
 return float(next(t for t in cpu if t['host'].startswith(host) and t['implementation']==imp and int(t['k'])==k)[f])
def val(host,k,f,slots=3):
 return float(next(t for t in gpu if t['host']==host and t['mbps']=='230' and int(t['requested_slots'])==slots and int(t['k'])==k)[f])
def bv(mode,k,f):
 return float(next(t for t in base if t['mbps']=='230' and t['mode']==mode and int(t['k'])==k)[f])
p1=[]
for name,code,host in [('Ryzen','rtx','Ryzen 9 3900XT  /  GeForce RTX 2080 SUPER'),('i7','amd','Core i7-4930K  /  Radeon RX 580')]:
 rows=[]
 for imp in ['OpenJPEG','libgail CPU','Kakadu']:
  rows.append((imp,)+tuple(cval(name,imp,k,f) for k in (2,4) for f in ['enc_fps','dec_fps']))
 rows.append(('libgail '+('CUDA' if code=='rtx' else 'Vulkan'),)+tuple(val(code,k,f,6 if k==4 and f=='enc_fps' else 3) for k in (2,4) for f in ['enc_fps','dec_fps']))
 p1.append((host,rows))
page(1,'Performance    /    Flat 1.85','JPEG 2000 for digital cinema')
para(120,'Kakadu led CPU encoding and decoding on both workstations. A patched build of the open-source libgail encoder pushed 4K past 24 frames per second on the RTX 2080 SUPER. Average picture quality was very close across the encoders.',12.3,16.5,color=slate,font='s')
text(X,195,'Throughput at 230 Mbit/s',16,'h')
text(R,195,'FRAMES PER SECOND   /   HIGHER IS BETTER',8.9,'h',slate,True)
def perf(y,host,rows):
 box(X,y,area,23,ink);text(X+9,y+15.7,host,10.2,'b',white)
 edges=[X+9,231,301,477,R-9]
 for j,t in enumerate(['Implementation','2K enc.','2K dec.','4K enc.','4K dec.']):
  text(edges[j],y+39,t,9.2,'h',slate,j>0)
 # Reference marker and actual rates share a common 0-40 fps scale.
 left=316; scale=2.8; mark=left+24*scale
 text(mark+5,y+39,'24 fps',8.6,'b',slate)
 for j,(name,twoE,twoD,fourE,fourD) in enumerate(rows):
  y0=y+46+j*23
  col=[stone,stone,teal,blue][j]
  if j%2==0:box(X,y0,area,23,gray)
  text(edges[0],y0+15.5,name,10.4,'h' if j>=2 else 's',col if j>=2 else ink)
  for pos,val0 in zip(edges[1:],[twoE,twoD,fourE,fourD]):
   text(pos,y0+15.5,f'{val0:.2f}',10.7,'b' if j>=2 else 'r',ink,True)
  box(left,y0+7,fourE*scale,9,col)
 p.setDash(2,2);p.setStrokeColor(HexColor(slate));p.setLineWidth(.7);p.line(mark,H-y-32,mark,H-y-138);p.setDash()
 box(X,y+138,area,.55,line)
perf(209,*p1[0]);perf(359,*p1[1])
last=para(514,'CPU entries use the fastest tested setting for each direction. GPU tests used three frames in flight, except 4K encoding, where I requested six. The RTX used five and the Radeon used six. With three, 4K encoding averaged 23.10 fps and 11.90 fps respectively.',9.8,12.6,color=slate)
assert last<=544,last
box(X,560,area,108,pale)
text(X+13,583,'Choose encoding and playback separately',14,'h',teal)
last=para(603,'On the i7 I’d use the Radeon to encode 2K and Kakadu on the CPU to decode it. The Radeon encoded at 33.48 fps but decoded at only 18.67 fps. Kakadu decoded at 30.85 fps. That gives the decoder some headroom for 24 fps playback. I’d still check for dropped frames in the player.',10.8,14.6,X+13,area-26)
assert last<660,last
text(X,696,'What if there’s no suitable GPU?',13.7,'h')
last=para(716,'Kakadu on the Ryzen exceeded 24 fps for 2K encoding and 4K decoding. For an open-source CPU option, libgail more than doubled OpenJPEG’s 4K encoding speed on that machine. OpenJPEG had a slight edge for 2K encoding on the i7 and decoded every stream used for quality scoring.',10.7,14.6)
assert last<777,last
p.showPage()
page(2,'Image quality    /    Method','How close were the pictures?')
last=para(118,'At 230 Mbit/s, Kakadu led both measures in 2K and 4K. All five encoders were so close that I’d expect the pictures to look very similar. It would take a blind comparison on a cinema screen to establish whether viewers could tell them apart.',11.9,16.2,color=slate,font='s')
assert last<=157,last
text(X,185,'Average quality across twelve scenes',15.4,'h')
text(R,185,'230 Mbit/s   /   24 fps   /   Higher is better',9.5,'h',slate,True)
labels=['Encoder','2K PSNR (dB)','2K SSIM','4K PSNR (dB)','4K SSIM']
edges=[X+9,282,359,463,R-9]
box(X,197,area,23,ink)
for j,t in enumerate(labels):text(edges[j],212,t,9.3,'b',white,j>0)
table=[]
for i,(label,mode) in enumerate([('Kakadu','kdu24'),('OpenJPEG','opj24'),('libgail CPU','cpu24'),('libgail CUDA','rtx'),('libgail Vulkan','amd')]):
 values=[(bv(mode,k,f) if i<3 else val(mode,k,f)) for k in (2,4) for f in ['psnr_db','ssim_y']]
 table.append(values); y=220+21*i
 if i%2==0:box(X,y,area,21,gray)
 text(edges[0],y+14.4,label,10.6,'b',teal if i==0 else blue if i>2 else ink)
 for j,v in enumerate(values):text(edges[j+1],y+14.4,format(v,'.3f' if j%2==0 else '.5f'),10.4,'s',ink,True)
for i in (2,3):print('span',max(t[i] for t in table)-min(t[i] for t in table))
last=para(340,'The 4K averages differed by just 0.0275 dB in PSNR and 0.00028 in SSIM. I used 24 CPU threads on the Ryzen and three slots on each GPU. OpenJPEG decoded each output for PSNR across XYZ and Gaussian SSIM on Y′.',9.7,12.7,color=slate)
assert last<370,last
shots=read('flat/results/quality.csv')
text(X,394,'How scene content changes the score',13.5,'h')
text(R,394,'KAKADU   /   4K PSNR (dB)   /   HIGHER IS BETTER',8.4,'h',slate,True)
for j,scene in enumerate(['Workshop','Branches','Waterfront']):
    t=next(v for v in shots if v['scene']==scene and v['k']=='4' and v['mode']=='kdu24' and v['mbps']=='230')
    score=float(t['psnr_db'])
    y=418+j*23
    text(X,y,scene,10.4,'b')
    box(X+90,y-10,area-145,11,gray)
    box(X+90,y-10,(area-145)*score/60,11,teal)
    text(R,y,f'{score:.2f} dB',10.4,'b',ink,True)
last=para(490,'These three camera shots from raw.pixls.us show how much the material matters. The difference between scenes at 230 Mbit/s was far greater than the difference between encoders on the same scenes.',10,13,color=slate)
assert last<518,last
text(X,537,'What I tested',14.5,'h')
last=para(557,'I prepared six film frames from Netflix’s Chimera and Sparks and six camera RAW shots, including Blackmagic 6K Pro material. Each 12-bit XYZ master was already Flat 2K (1998 × 1080) or 4K (3996 × 2160) before timing. Pages 3 and 4 compare nine bitrates at both sizes.',10.4,13.7)
assert last<602,last
last=para(612,'I used Kakadu 8.6.2’s stripe API, OpenJPEG 2.5.4 and libgail 1.1.0. My local GPU patches addressed Tier-1 overflow and 64-lane Vulkan support. Each GPU finished its original 28 performance tests without a logged CPU fallback. These were short runs on two desktops. No full feature or complete DCP was tested.',10.4,13.7)
assert last<659,last
last=para(666,'Timing included GPU transfers and excluded disk access. I averaged seconds per frame from three-batch medians for the film and camera sets. At 230 Mbit/s, a separate check on the stock builds matched 90 Kakadu re-encodes to within 49 bytes of the comparison files. The median absolute PSNR gap was 0.00155 dB.',10.4,13.7)
assert last<709,last
box(X,711,area,48,pale)
last=para(726,'I’d leave some headroom below 250 Mbit/s. At that target, two Kakadu frames exceeded the 1,302,083-byte limit by 23 and 112 bytes. The largest 4K CUDA and Vulkan frames came within 21 and 59 bytes of the limit.',9.7,12.6,X+10,area-20,ink,'s')
assert last<757,last
x=X
for label,url in [('Kakadu','https://kakadusoftware.com/'),('OpenJPEG','https://www.openjpeg.org/'),('libgail v1.1.0','https://github.com/Josephur/libgail/tree/v1.1.0'),('Netflix Open Content','https://opencontent.netflix.com/'),('Camera sources','https://raw.pixls.us/'),('CC0','https://creativecommons.org/publicdomain/zero/1.0/')]:
 x=link(x,776,label,url)
p.showPage()

import math
rates=list(range(80,241,20))
modes=['kdu24','opj24','cpu24','cuda3','vk3']
names=['Kakadu','OpenJPEG','libgail CPU','libgail CUDA','libgail Vulkan']
scores={(int(r['k']),int(r['mbps']),r['mode']):r for r in read('rates/results/summary.csv')}
assert len(scores)==90 and all(int(s['n'])==12 for s in scores.values())
def q(k,rate,mode,f='psnr_db'):
    return float(scores[k,rate,mode][f])
def gap(k,rate,f):
    data=[q(k,rate,m,f) for m in modes]
    return max(data)-min(data)
def centre(x,y,label,sz=8.3,f='s',colour=slate):
    text(x-fm.stringWidth(label,f,sz)/2,y,label,sz,f,colour)
def chart(x,y,series,lo,hi,ticks,title,colour,bar=False):
    end=text(x,y,title,11.4,'h')
    hint='Smaller means closer' if bar else 'Higher is better'
    assert end+10 < x+244-fm.stringWidth(hint,'b',9.3)
    text(x+244,y,hint,9.3,'b',colour,True)
    l=x+29
    t=y+17
    w,h=215,82
    def xx(i):return l+10+(w-20)*i/8
    def yy(z):return t+h-h*(z-lo)/(hi-lo)
    for level in ticks:
        box(l,yy(level),w,.55,line)
        text(l-5,yy(level)+3,f'{level:.2f}' if bar else str(level),8.6,'s',slate,True)
    for i,v in enumerate(series):
        assert lo<=v<=hi
        centre(xx(i),t+h+14,str(rates[i]),8.2)
        if bar:
            box(xx(i)-6.5,yy(v),13,yy(0)-yy(v),colour)
        else:
            p.setStrokeColor(HexColor(colour));p.setLineWidth(1.8)
            if i:p.line(xx(i-1),H-yy(series[i-1]),xx(i),H-yy(v))
            p.setFillColor(HexColor(colour));p.circle(xx(i),H-yy(v),2.8,fill=1,stroke=0)
def qtable(k,y,heading,f):
    text(X,y,heading,14,'h')
    text(R,y,'MEAN OF 12 FRAMES   /   HIGHER IS BETTER',8.4,'h',slate,True)
    delta,at=max((gap(k,r,f),r) for r in rates)
    assert all(q(k,r,'kdu24',f)==max(q(k,r,m,f) for m in modes) for r in rates)
    if f=='psnr_db':
        comment=f'Kakadu led at all nine bitrates. The widest gap between encoders was just {delta:.3f} dB at {at} Mbit/s.'
    else:
        comment=f'All five had nearly identical mean SSIM scores. The largest difference was {delta:.5f} at {at} Mbit/s.'
    assert text(X,y+14,comment,9.9,'s',slate)<=R
    y+=12
    edges=[X+10,188,274,363,453,R-9]
    box(X,y+11,area,21,ink)
    for j,col in enumerate(['Mbit/s']+names):
        text(edges[j],y+25,col,9.6,'b',white,j>0)
    for i,rate in enumerate(rates):
        yt=y+32+i*16.75
        if i%2==0:box(X,yt,area,16.75,gray)
        text(X+10,yt+11.9,rate,10.1,'b')
        for j,mode in enumerate(modes):
            num=q(k,rate,mode,f)
            text(edges[j+1],yt+11.9,format(num,'.3f' if f=='psnr_db' else '.5f'),10.1,'b' if j==0 else 's',teal if j==0 else ink,True)
    box(X,yt+16.75,area,.5,line)
for k in (2,4):
    size='1998 × 1080' if k==2 else '3996 × 2160'
    page(3 if k==2 else 4, f'{k}K Flat    /    {size}', f'{k}K picture quality by bitrate')
    curve=[q(k,r,'kdu24') for r in rates]
    spreads=[gap(k,r,'psnr_db') for r in rates]
    biggest=max(spreads)
    gain=curve[-1]-curve[0]
    if k==2:
        takeaway=f'I’d expect all five encoders to look very similar at the same 2K bitrate. Bitrate had a much larger effect on the scores. Kakadu gained {gain:.2f} dB as the target rose from 80 to 240 Mbit/s.'
    else:
        takeaway=f'Kakadu again had a small lead on both measures. I’d expect little visible difference between the five at a given 4K bitrate. Raising the target from 80 to 240 Mbit/s improved Kakadu’s PSNR by {gain:.2f} dB.'
    last=para(116,takeaway,11.6,15,color=slate,font='s')
    assert last<=147
    low,high=(40,50) if k==2 else (36,42)
    top=max(.06,math.ceil(biggest/.03)*.03)
    chart(X,166,curve,low,high,list(range(low,high+1,2)),'Kakadu PSNR (dB)',teal)
    chart(X+268,166,spreads,0,top,[top*i/3 for i in range(4)],'PSNR spread (dB)',blue,True)
    centre(W/2,300,'Target picture bitrate (Mbit/s) at 24 frames per second',9.3,'s',slate)
    qtable(k,331,'Peak signal-to-noise ratio (dB)','psnr_db')
    qtable(k,551,'Structural similarity on Y′ (SSIM)','ssim_y')
    if k==2:
        note='I reused scores at 100 and 200 Mbit/s where the settings matched and measured the remaining cases directly. Both GPU columns use the patched build. The visual assessment is an estimate from the scores.'
    else:
        note='At 240 Mbit/s, gail-check flagged full 4K component sizes on three Kakadu frames and one OpenJPEG frame. All four met the total frame and 2K base limits. I included them in the quality averages.'
    last=para(762,note,9.65,12,color=slate)
    assert last<784,last
    p.showPage()
page(5,'libgail    /    GPU tests','How many frames in flight?')
last=para(119,'On the RTX 2080 SUPER, raising the number of 4K frames in flight from three to five lifted encoding speed from 23.10 to 37.46 fps. The Radeon also gained speed, but even with six frames in flight it stayed below 24 fps.',11.9,16.2,color=slate,font='s')
assert last<163
text(X,189,'4K Flat encoding at 230 Mbit/s',15,'h')
text(R,189,'FRAMES PER SECOND   /   HIGHER IS BETTER',8.5,'h',slate,True)
left=X+136
step=(R-left-37)/40
for n in (0,8,16,24,32,40):
    x=left+n*step
    box(x,228,.65,174,slate if n==24 else line)
    centre(x,216,'24 fps' if n==24 else str(n),9.3,'h' if n==24 else 's')
for j,(code,title,col) in enumerate([('rtx','RTX 2080 SUPER',teal),('amd','RX 580',blue)]):
    y=243+j*93
    text(X,y,title,10,'h',col)
    text(X,y+16,'CUDA' if not j else 'Vulkan',9.5,'s',slate)
    for i,requested in enumerate((1,3,6)):
        fps=val(code,4,'enc_fps',requested)
        actual=5 if (i==2 and j==0) else requested
        yy=y+24*i
        text(left-9,yy,'1 frame' if i==0 else f'{actual} frames',9.2,'s',slate,True)
        box(left,yy-10,step*fps,12,col)
        xval=left+step*fps+6
        box(xval-1.5,yy-10,30,13,white)
        text(xval,yy,f'{fps:.2f}',10.2,'b')
last=para(422,'Each frame in flight needs its own memory slot. I requested six slots on each card for the last run. The RTX could allocate five at roughly 980 MiB each. The bars show the actual number of slots.',10,13.5,color=slate)
assert last<462
text(X,478,'What changed in my Linux build of libgail 1.1.0',14.5,'h')
for y,heading,detail in [
    (508,'4K overflow','I cleared stale block offsets and lengths after a Tier-1 overflow and doubled the symbol budget per block to 12,288 bytes. That allowed the CUDA test to finish on the film shots that previously failed.'),
    (574,'Vulkan on AMD','The RX 580 uses 64-lane subgroups. I used the lower 32 lanes for each code-block and scheduled two blocks per workgroup on this card. Both encoding and decoding then ran on the Radeon.'),
    (640,'Cross-checks','Each GPU completed 28 test jobs without a logged CPU fallback. The decoded samples differed from OpenJPEG by at most one 12-bit code value across 96 comparisons. These results apply to the patched build.')]:
    box(X,y-17,area,.5,line)
    text(X,y,heading,10.8,'h',teal)
    assert para(y,detail,10.3,13.7,X+110,area-110)<y+46
box(X,699,area,72,pale)
text(X+12,720,'Before using this in production',12,'h',teal)
assert para(738,'Log the actual GPU slot count and time each direction separately. Run a full reel through the pipeline and check for dropped frames in playback and CPU fallbacks during encoding.',10.3,13.6,X+12,area-24)<765
p.showPage()
p.save()

"""Compare the two hosts on common CPU modes without mixing timings."""
from pathlib import Path
from compare import Comparison, SETS, OUT, read, save

SECOND=OUT/'i7'
def both():
    a=Comparison()
    b=Comparison(root=SECOND,cpu_only=True)
    assert b.inputs==a.inputs, 'Reference identities differ'
    b.write()
    for group in SETS:
        for host,flags in ((OUT,False),(SECOND,True)):
            part=Comparison((group,),host,flags)
            save('summary',part.summary,host/group)
    diff=[]
    for row in b.summary:
        k,r,m=row['k'],row['mbps'],row['mode']
        local=a.index[k,r,m]
        exact=sum(x['sha256']==y['sha256'] for x,y in zip(a.samples_at(k,r,m),b.samples_at(k,r,m)))
        diff.append(dict(k=k,mbps=r,mode=m,identical_streams=exact,
            ryzen_encode=local['enc_fps'],i7_encode=row['enc_fps'],
            ryzen_decode=local['dec_fps'],i7_decode=row['dec_fps'],
            ryzen_psnr=local['psnr_db'],i7_psnr=row['psnr_db'],
            ryzen_ssim=local['ssim_y'],i7_ssim=row['ssim_y']))
    audit=[]
    for key,y in b.samples.items():
        group,frame,k,rate,m=key
        x=a.samples[key]
        audit.append(dict(corpus=group,frame=frame,k=k,mbps=rate,mode=m,identical=x['sha256']==y['sha256'],
            ryzen_bytes=x['bytes'],i7_bytes=y['bytes'],ryzen_over=x['over_limit'],i7_over=y['over_limit'],
            i7_minus_ryzen_db=round(float(y['psnr_db'])-float(x['psnr_db']),6),
            i7_minus_ryzen_ssim=round(float(y['ssim_y'])-float(x['ssim_y']),8)))
    save('host_frames',audit)
    save('host_comparison',diff)
    save('host_grades',[dict(host=name,**grade) for name,h in [('Ryzen 9 3900XT',a),('i7-4930K',b)] for grade in h.grades+h.grades2])
    return a,b,diff

if __name__=='__main__':both()

"""Summarize both picture sets using seconds per frame as in the Flat report."""
from pathlib import Path
import csv, statistics as st
folder=Path(__file__).resolve().parent/'results'
def read(name):
    with (folder/name).open() as f:
        return list(csv.DictReader(f))
def main():
    pooled=[]
    for host in ['amd','rtx']:
        jobs=read(host+'-jobs.csv')
        enc=read(host+'-encodes.csv')
        dec=read(host+'-decodes.csv')
        assert len(jobs)==28 and len(enc)==120 and len(dec)==48
        assert all(r['ok']=='True' and int(r['fallbacks'])==0 for r in jobs)
        assert all(int(t['max_delta'])<=1 for t in dec)
        assert all(t['jpylyzer']==t['cinema_check']=='True' and t['over_cap']=='False' for t in enc)
        for k,rate,slots in sorted({(int(r['k']),int(r['rate']),int(r['slots'])) for r in jobs}):
            rows=[r for r in jobs if (int(r['k']),int(r['rate']),int(r['slots']))==(k,rate,slots)]
            def speed(direction):
                values=[float(t['fps']) for t in rows if t['direction']==direction]
                if not values:return ''
                assert len(values)==2
                return round(st.harmonic_mean(values),2)
            q=[t for t in enc if t['name'] in {r['name'] for r in rows}]
            assert len(q)==12
            def mean(field):return round(st.mean(float(x[field]) for x in q),6)
            peak=max(int(x['bytes']) for x in q)
            pooled.append(dict(host=host,k=k,mbps=rate,requested_slots=slots,enc_fps=speed('enc'),dec_fps=speed('dec'),
                 achieved_mbps=round(mean('bytes')*192/1e6,3),peak_bytes=peak,vs_cap=peak-1302083,psnr_db=mean('psnr_db'),
                 ssim_y=mean('ssim_y'),vs_kakadu_db=mean('vs_kakadu_db')))
    with (folder/'summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(pooled[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(pooled)
if __name__=='__main__':main()

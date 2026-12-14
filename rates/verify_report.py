"""Cross-check every printed PSNR and SSIM value against the per-frame export."""
from pathlib import Path
from collections import Counter
import csv,itertools,statistics,sys
from pypdf import PdfReader
from encode import RATES,MODES
from crosscheck import check

def load(file):
    with Path('rates/results',file).open() as fp:return list(csv.DictReader(fp))

def main():
    check()
    doc=PdfReader('docs/cinema-jpeg2000.pdf')
    assert len(doc.pages)==5
    with Path('gpu_fix/results/summary.csv').open() as fp:
        chart=[r['enc_fps'] for r in csv.DictReader(fp) if r['k']=='4' and r['mbps']=='230']
    assert len(chart)==6 and all(f'{float(v):.2f}' in doc.pages[4].extract_text() for v in chart)
    per=load('per-frame.csv')
    summary=load('summary.csv')
    assert len(per)==1080 and len(summary)==90
    print(Counter(r['origin'] for r in per))
    print('Flags',sum(int(t['flags']) for t in summary))
    for k in [2,4]:
        page=doc.pages[{2:2,4:3}[k]].extract_text()
        for rate in RATES:
            for mode in MODES:
                cond=lambda r:(int(r['k']),int(r['mbps']),r['mode'])==(k,rate,mode)
                s,=filter(cond,summary)
                group=list(filter(cond,per))
                assert len(group)==12 and len(set(r['frame'] for r in group))==12
                for field,precision in [('psnr_db',3),('ssim_y',5)]:
                    mu=statistics.mean(float(t[field]) for t in group)
                    assert abs(mu-float(s[field]))<1e-7
                    assert f'{float(s[field]):.{precision}f}' in page,(k,rate,mode,field)
        print(f'{k}K checked across all rates and encoder modes.')
    for page in doc.pages:
        txt=page.extract_text()
        assert not any(t in txt for t in ('/home/','Prepared for ','Traceback','nan dB'))
if __name__=='__main__':main()

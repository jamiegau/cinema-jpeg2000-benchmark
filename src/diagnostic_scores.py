"""Score the last cycle of the first clean batch of a successful CLI setting."""
import csv
import hashlib
from diagnose import BASE,DEST,LOG
from score import score_one,write_csv
from frames import SOURCES

def main():
    with LOG.open() as f:
        logs=list(csv.DictReader(f))
    singles=[]
    for i,s in enumerate(SOURCES):
        name='scene'+str(s['id'])+'-cuda-1-1-1'
        path=DEST/name/'frame_000000.j2c'
        if not path.exists(): continue
        singles.append(dict(test=name,frame=s['id'],actual_mbps=path.stat().st_size*192/1e6,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            **score_one((path,BASE/'ref'/f'{i}.xyz',None,4,-1))))
    if singles:write_csv('single_frame_quality.csv',singles)
    data=[]
    for b in ('cuda','vulkan'):
        for step in (2,4,8):
            runs=[d for d in logs if d['backend']==b and int(d['step'])==step
                  and d['passed']=='True' and d['fallbacks']=='0']
            if len(runs)<3: continue
            for i,s in enumerate(SOURCES):
                path=DEST/runs[0]['test']/f'frame_{18+i:06d}.j2c'
                scores=score_one((path,BASE/'ref'/f'{i}.xyz',None,4,-1))
                data.append(dict(test=runs[0]['test'],backend=b,step=step,frame=s['id'],
                    actual_mbps=path.stat().st_size*192/1e6,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),**scores))
    if data: write_csv('diagnostic_quality.csv',data)
if __name__=='__main__':main()

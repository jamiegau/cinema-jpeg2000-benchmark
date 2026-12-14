"""Measure short independent runs after GPU batch failures. Never discard the failures."""
import json
from pathlib import Path
import subprocess as sp
from frames import CACHE, OUT

def main():
    for path in sorted(CACHE.glob('*k/*/enc-*/failed.json')):
        cmd=json.loads(path.read_text())
        dest=path.parent
        if (dest/'timing.json').is_file(): continue
        cmd[9:11]=['1','1']
        print('Isolated six-frame repeats',dest,flush=True)
        samples=[]
        logs=[]
        for i in range(3):
            p=sp.run(cmd,capture_output=True,text=True,timeout=180)
            if p.returncode:
                with (OUT/'failures.jsonl').open('a') as f:
                    print(json.dumps(dict(command=cmd,error=p.stderr,output=p.stdout)),file=f)
                continue
            samples.append(int(p.stdout.strip()))
            logs.append(p.stderr.strip())
        if not samples:
            print('No complete six-frame trial',dest,flush=True)
            continue
        result=dict(mode=dest.name.split('-')[1],k=int(cmd[5]),mbps=int(cmd[6]),
                    operation='enc',style=-1,reduce=0,frames=int(cmd[-1]),ns=samples,
                    command=cmd,log='\n'.join(logs),restarted=True)
        (dest/'timing.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()

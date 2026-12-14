"""Check if requesting a full CPU pool changes GPU fallback at 4K."""
import csv
from pathlib import Path
from statistics import median
import subprocess as sp
from frames import CACHE,OUT
from score import write_csv

def main():
    dest=Path('.cache/fallback')
    dest.mkdir(exist_ok=True)
    tests=[]
    for backend in ('cuda','vulkan'):
        for slots in (3,6):
            folder=dest/f'{backend}{slots}'
            cmd=['.cache/worker','enc',backend,'24',str(slots),'4','230','-1','0','3','4',
                 str(CACHE/'4k/ref'),str(folder),'6']
            p=sp.run(cmd,capture_output=True,text=True,timeout=480)
            speeds=[24e9/int(t) for t in p.stdout.splitlines()]
            ok=p.returncode==0 and len(speeds)==3
            row=dict(backend=backend,slots=slots,cpu_threads=24,job_ok=ok,
                median_fps=round(median(speeds),4) if ok else '',completed=len(speeds),
                fallbacks=p.stderr.count('CPU fallback'),ns=p.stdout.strip().replace('\n',' '),
                messages=' | '.join(dict.fromkeys(p.stderr.splitlines())),command=' '.join(cmd))
            print(row,flush=True)
            tests.append(row)
            write_csv('fallback.csv',tests)
if __name__=='__main__':main()

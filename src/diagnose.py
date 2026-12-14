"""Isolate input-dependent GPU behaviour with the unmodified libgail CLI."""
import json
from pathlib import Path
import re
import subprocess as sp
import tempfile
import time
import csv
from frames import SOURCES

BASE=Path('.cache/camera/4k')
DEST=Path('.cache/diagnostics')
LOG=Path('results/camera/diagnostics.csv')

def run(backend,slots,step,indices,trial,label,rate=230):
    key=f'{label}-{backend}-{slots}-{step}-{trial}'
    dest=DEST/key
    dest.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=DEST) as td:
        for j,i in enumerate(indices):
            (Path(td)/f'{j:04d}.xyz').symlink_to((BASE/'ref'/f'{i}.xyz').resolve())
        cmd=['gail-enc','--profile','4k','--container','scope','--fps','24','--mbps',str(rate),
             '--backend',backend,'--slots',str(slots),'--step',str(step),'--xyz-dir',td,'-o',str(dest),'-v']
        start=time.monotonic()
        try:
            p=sp.run(cmd,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=95,text=True)
            log=p.stdout
            code=p.returncode
        except sp.TimeoutExpired:
            log='timeout'
            code=124
        elapsed=time.monotonic()-start
    (dest/'log.txt').write_text(log)
    stats=re.search(r'encoded (\d+) frames in .*?\(([\d.]+) fps\).*non-compliant (\d+)',log)
    hits=[line.strip() for line in log.splitlines() if 'error' in line.lower() or 'failed' in line.lower()]
    passed=bool(not code and stats and int(stats[1])==len(indices) and int(stats[3])==0)
    row=dict(test=key,backend=backend,slots=slots,step=step,target=rate,frames=len(indices),
             trial=trial,passed=passed,cli_fps=float(stats[2]) if passed else '',
             wall_sec=round(elapsed,4),fallbacks=log.lower().count('cpu fallback'),
             messages=' | '.join(hits)[:500])
    print(row,flush=True)
    empty=not LOG.is_file()
    with LOG.open('a') as f:
        w=csv.DictWriter(f,fieldnames=row.keys(),lineterminator='\n')
        if empty:w.writeheader()
        w.writerow(row)
    return passed and row['fallbacks']==0

def main():
    if LOG.is_file(): LOG.unlink()
    for i,s in enumerate(SOURCES):
        run('cuda',1,1,[i],1,'scene'+str(s['id']))
    for b in ['cuda','vulkan']:
        for step in (2,4,8):
            ok=True
            for trial in (1,2,3):
                if not run(b,6,step,list(range(6))*4,trial,'batch'):
                    ok=False
                    break
            if ok:break

if __name__=='__main__': main()

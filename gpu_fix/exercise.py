"""Flat regression jobs. Working directory holds worker, inputs and a private library."""
from pathlib import Path
import argparse, csv, statistics, subprocess as sp

def jobs(sweep):
    for k, rate in [(4,250),(2,230),(4,230),(2,250)]:
        for group in ('film','camera'):
            for direction in ('enc','dec'):
                yield group,k,rate,3,direction
    if sweep:
        for rate,slots in [(50,3),(100,3),(150,3),(200,3),(230,1),(230,6)]:
            for group in ('film','camera'):
                yield group,4,rate,slots,'enc'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('backend',choices=['cuda','vulkan'])
    parser.add_argument('dest',type=Path)
    parser.add_argument('--sweep',action='store_true')
    parser.add_argument('--loops',default=4,type=int)
    args=parser.parse_args()
    out=args.dest
    out.mkdir()
    with (out/'jobs.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['group','k','rate','slots','direction','batch','t1_ns','t2_ns','t3_ns','fps','fallbacks','ok','device','name'])
        for group,k,rate,slots,op in jobs(args.sweep):
            name=f'{group}-{k}-{rate}-{slots}-{op}'
            root=Path('inputs')/group/str(k)
            src=root/('ref' if op=='enc' else ('opj230' if rate==230 else 'opj'))
            target=out/name
            cmd=['./worker',op,args.backend,'1',str(slots),str(k),str(rate),'-1','0','3',str(args.loops),str(src),str(target),'6']
            proc=sp.run(cmd,capture_output=True,text=True,timeout=400)
            (out/(name+'.log')).write_text(' '.join(cmd)+'\n'+proc.stderr+proc.stdout)
            times=[int(v) for v in proc.stdout.splitlines() if v.isdigit()]
            device=next((v for v in proc.stderr.splitlines() if '('+args.backend.lower()+')' in v.lower()),'')
            ok=proc.returncode==0 and len(times)==3 and len(list(target.glob('*')))==6 and bool(device)
            fallbacks=proc.stderr.lower().count('cpu fallback')
            fps=round(6*args.loops*1e9/statistics.median(times),4) if ok else ''
            writer.writerow([group,k,rate,slots,op,6*args.loops,*((times+['']*3)[:3]),fps,fallbacks,ok,device,name])
            f.flush()
            print(name, fps, 'fps',fallbacks,'fallbacks',device if ok else proc.stderr[-360:],flush=True)
if __name__=='__main__':main()

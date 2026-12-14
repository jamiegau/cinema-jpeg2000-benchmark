"""Complete the Flat quality sweep with unmodified CPUs and patched GPUs."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess as sp

RATES=tuple(range(80,241,20))
MODES={'kdu24':'kdu','opj24':'opj','cpu24':'cpu','cuda3':'cuda','vk3':'vulkan'}
GROUPS=('film','camera')
def source(k,rate,mode):
    if os.environ.get('REUSE_BASELINE') != '1' or rate not in (100,200):return 'new'
    if mode.endswith('24'):return 'Flat'
    return 'GPU retest' if k==4 else 'new'
def key(group,k,rate,mode):
    return f'{group}-{k}-{rate}-{mode}'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('modes',nargs='+',choices=MODES)
    ap.add_argument('--worker',type=Path,default=Path('flat/.cache/worker'))
    ap.add_argument('--out',type=Path,default=Path('.cache/quality-rates'))
    args=ap.parse_args()
    out=args.out.resolve()
    for k in (2,4):
        for group in GROUPS:
            ref=out/'input'/group/str(k)
            ref.mkdir(parents=True,exist_ok=True)
            for row in json.loads(Path('flat/results',group,'inputs.json').read_text()):
                if row['profile']!=k:continue
                p,=Path(f'flat/masters/{k}K').glob(f"*-{row['frame']}.xyz")
                assert sha(p)==row['xyz_sha256'] and p.stat().st_size==row['bytes']
                target=ref/f"{row['index']}.xyz"
                if not target.exists():target.symlink_to(p.resolve())
                assert target.resolve()==p.resolve()
    for rate in RATES:
        for k in (2,4):
            for mode in args.modes:
                if source(k,rate,mode)!='new':continue
                gpu=mode in ('cuda3','vk3')
                for group in GROUPS:
                    name=key(group,k,rate,mode)
                    dest=out/name
                    done=dest/'done.json'
                    if done.exists():continue
                    env=os.environ.copy()
                    if gpu:
                        lib=Path('.cache/gpu-fix/candidate/lib').resolve()
                        if not (lib/'libgail.so.1').is_file():
                            raise SystemExit('Build patched libgail first with gpu_fix/build.sh')
                        env['LD_LIBRARY_PATH']=str(lib)+':'+env.get('LD_LIBRARY_PATH','')
                    cmd=[str(args.worker.resolve()),'enc',MODES[mode],'1' if gpu else '24',
                         '3' if gpu else '1',str(k),str(rate),'-1','0','3' if gpu else '1','4' if gpu else '1',
                         str(out/'input'/group/str(k)),str(dest),'6']
                    proc=sp.run(cmd,text=True,capture_output=True,env=env,timeout=280)
                    if proc.returncode or 'fallback' in proc.stderr.lower() or (gpu and '('+MODES[mode]+')' not in proc.stderr.lower()):
                        raise RuntimeError((name,proc.stderr))
                    files=[sha(dest/f'{i}.j2c') for i in range(6)]
                    done.write_text(json.dumps(dict(args=cmd[1:11],sha256=files,device=proc.stderr.strip())))
                    print(name,proc.stderr.strip(),flush=True)
if __name__=='__main__':main()

"""Expose the exact pre-timed pixel files without duplicating their storage."""
import os,json,hashlib,csv,shutil
from pathlib import Path

def main():
    rows=[]
    for group in ('camera','film'):
        base=Path('.cache/camera' if group=='camera' else '.cache')
        for d in json.loads(Path('results',group,'inputs.json').read_text()):
            k=d['profile']
            src=base/f"{k}k/ref/{d['index']}.xyz"
            name=f"{d['scene'].lower()}-{d['id']}"
            dst=Path(f"masters/{k}K/{name}.xyz")
            dst.parent.mkdir(parents=True,exist_ok=True)
            if not dst.exists() or not dst.samefile(src):
                temp=dst.with_suffix('.xyz.tmp')
                temp.unlink(missing_ok=True)
                try:os.link(src,temp)
                except OSError:shutil.copyfile(src,temp)
                temp.replace(dst)
            rows.append(dict(file=str(dst),source=d.get('title',d.get('camera')),scene=d['scene'],
                width=d['size'][0],height=d['size'][1],bytes=d['bytes'],sha256=d['xyz_sha256']))
    with Path('results/masters.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
if __name__=='__main__':main()

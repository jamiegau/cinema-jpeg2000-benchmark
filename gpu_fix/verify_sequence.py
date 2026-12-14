"""Decode every file from the shuffled XYZ CLI run using OpenJPEG."""
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import numpy as np
from check_gpu import save,inspect_siz,digest,SIZES,LIMIT,component_sizes

def test(item):
    number,source,path=item
    data=path.read_bytes()
    inspect_siz(data,SIZES[4],True)
    assert component_sizes(data,4)[0]<=1041666 and len(data)<=LIMIT
    sp.run(['gail-check',path],check=True,capture_output=True)
    with tempfile.TemporaryDirectory(dir='.cache') as tmp:
        decoded=Path(tmp)/'out.rawl'
        sp.run(['opj_decompress','-i',path,'-o',decoded,'-threads','3'],check=True,capture_output=True)
        im=np.fromfile(decoded,'<u2').reshape(3,-1)
        assert im.max()<=4095
        ref=np.memmap(source,mode='r',dtype='<u2').reshape(-1,3)
        err=np.subtract(im.T,ref,dtype=np.float32)
        db=10*math.log10(4095**2/np.mean(np.square(err),dtype=np.float64))
    assert db>27,(path,source,db)
    return dict(index=number,source=source,bytes=len(data),sha256=digest(path),psnr_db=round(db,6))

if __name__=='__main__':
    root=Path(sys.argv[1])
    seq=[line.split()[1] for line in Path('mixed.txt').read_text().splitlines()]
    files=sorted(root.glob('*.j2c'))
    assert len(seq)==len(files)==120
    with ProcessPoolExecutor(5) as pool:
        scores=list(pool.map(test,[(i,seq[i],p) for i,p in enumerate(files)]))
    save(sys.argv[2]+'-sequence.csv',scores)
    print(sys.argv[2],len(scores),'frames decoded and checked',min(t['psnr_db'] for t in scores))

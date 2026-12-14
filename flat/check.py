import hashlib,json
from frames import CACHE,OUT,SIZES,FLAT
from pathlib import Path
import numpy as np
assert FLAT
manifest=json.loads((OUT/'inputs.json').read_text())
assert {(r['profile'],r['index']) for r in manifest}=={(k,i) for i in range(6) for k in SIZES}
for r in manifest:
    k=r['profile']
    w,h=SIZES[k]
    assert r['size']==[w,h] and r['crop'][2]*20==r['crop'][3]*37
    assert r['crop'][2]>=w and r['crop'][3]>=h
    path=CACHE/f"{k}k/ref/{r['index']}.xyz"
    assert path.stat().st_size==w*h*6==r['bytes']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==r['xyz_sha256']
    assert np.memmap(path,dtype='<u2',mode='r').max()<=4095
print('Verified 12 pre-sized Flat masters',OUT,flush=True)

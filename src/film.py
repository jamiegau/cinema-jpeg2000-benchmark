"""Prepare 12-bit Scope frames from the 16-bit sRGB Tears of Steel master."""
import hashlib
import json
import subprocess as sp
from pathlib import Path
import numpy as np

BASE = 'https://media.xiph.org/tearsofsteel/tearsofsteel-4k-tiff/'
IDS = (1300, 3500, 5700, 8400, 10700, 13400)
SIZES = {2: (2048, 858), 4: (4096, 1716)}

def linear_xyz(rgb):
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    matrix = np.array([[.4124564, .3575761, .1804375],
                       [.2126729, .7151522, .0721750],
                       [.0193339, .1191920, .9503041]], dtype=np.float32)
    return (linear @ matrix.T) * (48 / 52.37)

def fetch(name):
    path = Path('.cache/tos') / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        part = path.with_suffix('.tmp')
        sp.run(['curl', '-fsSL', '--retry', '3', BASE + name, '-o', part], check=True)
        part.replace(path)
    return path

def main():
    checks = {line.split()[1]:line.split()[0] for line in fetch('SHA1SUMS.txt').read_text().splitlines()}
    rows = []
    for i, number in enumerate(IDS):
        file = fetch(f'graded_edit_{number:05d}.tif')
        if hashlib.sha1(file.read_bytes()).hexdigest() != checks[file.name]:
            raise ValueError(f'Checksum mismatch for {file}')
        data = sp.check_output(['ffmpeg', '-loglevel','error', '-i', file, '-pix_fmt',
                                'rgb48le','-f','rawvideo','-'])
        rgb = np.frombuffer(data, '<u2').reshape(1714,4096,3).astype('f')/65535
        full = np.pad(linear_xyz(rgb), ((1,1),(0,0),(0,0)))
        for k, size in SIZES.items():
            dest = Path(f'.cache/{k}k/ref')
            dest.mkdir(parents=True, exist_ok=True)
            light = full if k==4 else full.reshape(858,2,2048,2,3).mean(axis=(1,3))
            pixels = np.rint(4095 * np.clip(light, 0, 1) ** (1 / 2.6)).astype('<u2')
            pixels.tofile(dest / f'{i}.xyz')
            rows.append(dict(profile=k,index=i,frame=number,url=BASE+file.name,size=size,
                             source_sha1=checks[file.name],xyz_sha256=hashlib.sha256(pixels).hexdigest()))
    Path('results/film/inputs.json').write_text(json.dumps(rows, indent=2)+'\n')

if __name__ == '__main__':
    main()

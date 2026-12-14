"""Encode and decode ten shuffles of all twelve 4K Flat masters from disk."""
from pathlib import Path
import random
import subprocess
import sys


def main():
    tool, backend = sys.argv[1:]
    raw = Path('mixed')
    raw.mkdir(exist_ok=True)
    output = Path('fast-enc')
    if output.exists():
        raise FileExistsError('Use a fresh run directory for the stress test.')
    inputs = sorted(Path('inputs').glob('*/4/ref/*.xyz'))
    assert len(inputs) == 12
    rng = random.Random(233)
    with open('mixed.txt', 'w') as manifest:
        for i in range(10):
            rng.shuffle(inputs)
            for j, src in enumerate(inputs):
                name = raw / f'{i*12+j:03d}.xyz'
                if not name.is_symlink():
                    name.symlink_to(src.resolve())
                assert name.resolve() == src.resolve()
                print(name.name, src, file=manifest)
    subprocess.run([tool, 'enc', backend, '--profile', '4k', '--container', 'flat',
                    '--fps', '24', '--mbps', '250', '--slots', '3', '--xyz-dir', raw,
                    '-o', output, '-v'], check=True)
    assert len(list(output.glob('*.j2c'))) == 120
    subprocess.run([tool, 'dec', backend, '--slots', '3', '-i', output, '-v'], check=True)


if __name__ == '__main__':
    main()

"""Run three CPU codecs on a generated 2K Flat frame after building the worker."""
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "flat"))
from raster import inspect_siz


def main():
    worker = ROOT / "flat" / ".cache" / "worker"
    if not worker.is_file():
        raise SystemExit("Build first with scripts/build.sh and scripts/build-flat.sh")
    width, height = 1998, 1080
    y, x = np.ogrid[:height, :width]
    pattern = (x + y + 350 * ((x // 47 + y // 47) % 2))
    frame = np.stack([pattern + offset for offset in (0, 60, 120)], axis=2).astype("<u2")
    with tempfile.TemporaryDirectory(dir=worker.parent) as temp:
        source = Path(temp)
        frame.tofile(source / "0.xyz")
        for backend in ("opj", "kdu", "cpu"):
            encoded = source / backend
            decoded = encoded / "decoded"
            for operation, src, dest in [("enc", source, encoded), ("dec", encoded, decoded)]:
                subprocess.run([worker, operation, backend, "2", "1", "2", "230", "-1",
                                "0", "1", "1", src, dest, "1"], check=True, stdout=subprocess.PIPE)
            stream = (encoded / "0.j2c").read_bytes()
            inspect_siz(stream, (width, height), True)
            result = np.fromfile(decoded / "0.xyz", dtype="<u2").reshape(frame.shape)
            error = np.sqrt(np.mean((result.astype(float) - frame) ** 2))
            if result.max() > 4095 or error > 10 or len(stream) > 1_302_083:
                raise ValueError(f"{backend} failed the synthetic frame check")
            print(f"{backend}: 2K encode and decode OK ({len(stream):,} bytes, RMSE {error:.2f})")


if __name__ == "__main__":
    main()

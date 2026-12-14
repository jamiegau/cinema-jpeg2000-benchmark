#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
export CPU_ONLY=1
export PYTHONPATH="$PWD/src:$PYTHONPATH"
for CORPUS in film camera; do
    export CORPUS
    python3 - <<'PY'
import hashlib,json
from frames import OUT,CACHE
for x in json.loads((OUT/'inputs.json').read_text()):
    path=CACHE/f"{x['profile']}k/ref/{x['index']}.xyz"
    assert hashlib.sha256(path.read_bytes()).hexdigest()==x['xyz_sha256'], path
print(OUT, 'reference checksums OK',flush=True)
PY
    python3 src/bench.py --resume
done
for CORPUS in film camera; do
    export CORPUS
    python3 src/score.py
done
echo COMPLETE

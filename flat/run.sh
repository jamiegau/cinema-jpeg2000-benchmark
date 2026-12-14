#!/usr/bin/env bash
# Run from a clean checkout for fresh results. Set CPU_ONLY=1 for the second host.
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/build.sh
scripts/build-flat.sh
for group in camera film;do
    (source flat/env.sh; CORPUS=$group python3 prepare.py)
    rm -f "flat/results/$group/failures.jsonl"
    flat/time.sh "$group"
done
source flat/env.sh
python3 masters.py
for group in camera film;do
    CORPUS=$group python3 ../src/score.py
done
if [[ ${CPU_ONLY:-0} != 1 ]]; then
    python3 single.py
    python3 ../src/matched.py
    python3 viewer.py
    python3 publish.py
    python3 verify_flat.py
fi

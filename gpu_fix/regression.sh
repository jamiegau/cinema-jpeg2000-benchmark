#!/bin/bash
# Run from the workstation holding the original Flat reference cache.
set -euo pipefail
case ${1:-} in
    cuda) label=rtx ;;
    vulkan) label=amd ;;
    *) echo "Usage: $0 cuda|vulkan" >&2; exit 2 ;;
esac
cd "$(dirname "$0")/.."
here=$PWD/gpu_fix
source scripts/env.sh
prefix=${GAIL_FIX_PREFIX:-"$ROOT/gpu-fix/candidate"}
export LD_LIBRARY_PATH="$prefix/lib:$LD_LIBRARY_PATH"
export OPENBLAS_NUM_THREADS=1
run=$(mktemp -d "$ROOT/gpu-fix/check-XXXXXXXX")
echo "Results and logs in $run"
ln -s "$PWD/flat/.cache/worker" "$run/worker"
for group in film camera; do
    base=$PWD/flat/.cache
    if [[ $group == camera ]]; then base+=/camera; fi
    for k in 2 4; do
        to="$run/inputs/$group/$k"
        mkdir -p "$to"
        ln -s "$base/${k}k/ref" "$to/ref"
        ln -s "$base/${k}k/250/enc-opj24" "$to/opj"
        ln -s "$base/${k}k/230/enc-opj24" "$to/opj230"
    done
done
cd "$run"
mkdir .cache
sha256sum --quiet -c "$here/results/inputs.sha256"
export GAIL_RESULTS="$run/results"
mkdir "$GAIL_RESULTS"
python3 "$here/exercise.py" "$1" "$label" --sweep
python3 "$here/check_gpu.py" "$label"
python3 "$here/stress.py" "$here/gail" "$1" >stress.log 2>&1
if grep -i 'CPU fallback' stress.log; then exit 1; fi
python3 "$here/verify_sequence.py" fast-enc "$label"

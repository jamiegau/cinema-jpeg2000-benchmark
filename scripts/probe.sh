#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
mkdir -p results
{
    date --iso-8601=seconds
    uname -srmo
    lscpu | grep -E 'Model name|^CPU\(s\)|Thread.s. per core'
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
    gail-enc --list-devices 2>&1 | sed -E 's/GPU-[0-9a-f-]+/GPU-ID/g'
    for gpu in cuda vulkan; do
        dir=$(mktemp -d "$ROOT/probe-XXXXXX")
        gail-enc --pattern --profile 2k --container scope --frames 4 --backend "$gpu" -o "$dir"
        gail-dec -i "$dir" --backend "$gpu"
        rm -f "$dir"/*.j2c
        rmdir "$dir"
    done
} 2>&1 | tr -d '\r' | tee results/devices.txt

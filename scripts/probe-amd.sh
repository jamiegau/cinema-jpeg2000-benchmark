#!/usr/bin/env bash
# Requires read and write access to the GPU render node and prepared inputs.
set -eu
cd "$(dirname "$0")/.."
source scripts/env.sh
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/radeon_icd.json
mkdir -p results
{
    lscpu | grep -E 'Model name|^CPU\(s\)|Thread.s. per core'
    gail-enc --list-devices
    for b in vulkan cpu kdu opj; do
        echo "$b encode"
        .cache/worker enc "$b" 12 1 2 230 -1 0 1 1 .cache/2k/ref ".cache/probe-$b" 1 || echo "Failed $b encode"
    done
    for b in vulkan cpu kdu; do
        echo "$b decode"
        .cache/worker dec "$b" 12 1 2 230 -1 0 1 1 .cache/probe-opj ".cache/probe-dec-$b" 1 || echo "Failed $b decode"
    done
} 2>&1 | sed -E 's/GPU-[0-9a-f-]+/GPU-ID/g' | tee results/devices.txt

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
mkdir -p flat/.cache
K=$ROOT/kdu
g++ -DJ2K_FLAT -O3 -std=c++17 -I"$ROOT/gail/include" -I"$K/coresys/common" -I"$K/apps/support" \
    -I"$K/apps/compressed_io" src/worker.cpp \
    "$K"/apps/make/{supp_local,file_io,kdu_stripe_compressor,kdu_stripe_decompressor,ssse3_stripe_transfer,avx2_stripe_transfer}.o \
    -L"$ROOT/gail/lib" -lgail -L"$K/lib/Linux-x86-64-gcc" -lkdu_v86R -lopenjp2 -lpthread -ldl -o flat/.cache/worker.new
mv flat/.cache/worker.new flat/.cache/worker

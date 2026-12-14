#!/bin/bash
# Build into a fresh private location. Usage: build.sh [extra CMake options]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base="$here/../.cache/gpu-fix"
mkdir -p "$base"
dest=${GAIL_FIX_PREFIX:-"$base/candidate"}
if [[ -e "$dest" ]]; then
    echo "Already exists: $dest. Set GAIL_FIX_PREFIX to a new absolute path for another build." >&2
    exit 1
fi
tmp=$(mktemp -d "$base/rebuild-XXXXXXXX")
git clone --depth=1 --branch v1.1.0 https://github.com/Josephur/libgail.git "$tmp/src"
test "$(git -C "$tmp/src" rev-parse HEAD)" = 60816563c87d9c2c6b91d73c1c12c67672726fcb
git -C "$tmp/src" apply "$here/libgail-1.1.0.patch"
cmake -S "$tmp/src" -B "$tmp/build" -DCMAKE_BUILD_TYPE=Release -DGAIL_BUILD_STATIC=OFF \
    -DGAIL_ENABLE_VULKAN=ON -DCMAKE_INSTALL_PREFIX="$dest" "$@"
cmake --build "$tmp/build" --parallel "${JOBS:-6}"
ctest --test-dir "$tmp/build" --output-on-failure
cmake --install "$tmp/build"
cp "$tmp/src/LICENSE" "$dest/LICENSE.libgail"

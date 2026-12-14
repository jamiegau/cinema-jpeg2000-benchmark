#!/usr/bin/env bash
# Ubuntu 26.04 amd64. Extract build dependencies privately, without sudo.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
K=$ROOT/kdu
sdk=$K
if [[ ! -d "$sdk" ]]; then
    sdk=${KAKADU_SRC:-}
fi
if [[ -z "$sdk" || ! -f "$sdk/coresys/make/Makefile-Linux-x86-64-gcc" || ! -d "$sdk/apps" ]]; then
    echo "Licensed Kakadu 8.6.2 source required. Set KAKADU_SRC to the directory containing coresys/ and apps/. See README.md." >&2
    exit 1
fi
mkdir -p "$ROOT/debs" results
if [[ ! -x $SYS/usr/bin/g++ ]]; then
    (
        cd "$ROOT/debs"
        apt-get download python3-pip libopenjp2-tools libopenjp2-7-dev libopenjp2-7 \
            g++-15-x86-64-linux-gnu gcc-15-x86-64-linux-gnu cpp-15-x86-64-linux-gnu \
            libstdc++-15-dev libgcc-15-dev libc6-dev linux-libc-dev make libisl23 libmpc3 \
            binutils-x86-64-linux-gnu binutils-common libbinutils libctf0 libctf-nobfd0 libsframe3
        for file in *.deb; do dpkg-deb -x "$file" "$SYS"; done
    )
    for file in ar as ld ranlib strip; do
        ln -sf "x86_64-linux-gnu-$file" "$SYS/usr/bin/$file"
    done
    cat > "$SYS/usr/bin/g++" <<'WRAPPER'
#!/usr/bin/env bash
exec x86_64-linux-gnu-g++-15 --sysroot="$SYS" -B"$SYS/usr/lib/x86_64-linux-gnu/" -L/usr/lib/x86_64-linux-gnu "$@"
WRAPPER
    chmod +x "$SYS/usr/bin/g++"
fi
if ! cmp -s requirements.txt "$ROOT/installed.txt"; then
    PYTHONPATH="$SYS/usr/lib/python3/dist-packages" python3 -m pip install \
        --target="$ROOT/python" --upgrade -r requirements.txt
    cp requirements.txt "$ROOT/installed.txt"
fi
if [[ ! -e $ROOT/gail/bin/gail-check ]]; then
    url=https://github.com/Josephur/libgail/releases/download/v1.1.0/libgail-v1.1.0-linux-x86_64.tar.gz
    curl -fsSL --retry 3 "$url" -o "$ROOT/gail.tgz"
    echo '742479f8ba763ee67018906c84f80b865e6ba16022ad6f5012eae968ed57cb28  .cache/gail.tgz' | sha256sum -c
    mkdir -p "$ROOT/gail"
    tar xf "$ROOT/gail.tgz" -C "$ROOT/gail" --strip-components=1
fi
if [[ ! -d "$K" ]]; then
    cp -a "$KAKADU_SRC" "$K"
fi
mf=Makefile-Linux-x86-64-gcc
make -C "$K/coresys/make" -j12 -f "$mf" all
make -C "$K/apps/make" -j12 -f "$mf" kdu_compress kdu_expand simple_example_c simple_example_d
g++ -O3 -std=c++17 -I"$ROOT/gail/include" -I"$K/coresys/common" -I"$K/apps/support" \
    -I"$K/apps/compressed_io" src/worker.cpp \
    "$K"/apps/make/{supp_local,file_io,kdu_stripe_compressor,kdu_stripe_decompressor,ssse3_stripe_transfer,avx2_stripe_transfer}.o \
    -L"$ROOT/gail/lib" -lgail -L"$K/lib/Linux-x86-64-gcc" -lkdu_v86R -lopenjp2 -lpthread -ldl -o "$ROOT/worker.new"
mv "$ROOT/worker.new" "$ROOT/worker"

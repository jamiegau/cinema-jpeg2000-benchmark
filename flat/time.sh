#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source flat/env.sh
export CORPUS="${1:?camera or film}"
python3 check.py
python3 ../src/bench.py "${@:2}"
python3 ../src/recover.py

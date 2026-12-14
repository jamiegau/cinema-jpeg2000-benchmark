#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
scripts/build.sh
scripts/probe.sh
source scripts/env.sh
unset CPU_ONLY
for CORPUS in film camera; do
    export CORPUS
    python3 src/frames.py
    rm -f "results/$CORPUS/failures.jsonl"
    python3 src/bench.py
    python3 src/recover.py
    python3 src/score.py
done
python3 src/diagnose.py
python3 src/diagnostic_scores.py
python3 src/fallback.py
python3 src/matched.py
python3 src/examples.py
python3 src/report.py
python3 src/overview.py
python3 src/verify.py

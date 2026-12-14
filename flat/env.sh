# Source from the repository root, then run Flat tasks in their own working directory.
source scripts/env.sh
export PYTHONPATH="$PWD/src:$PWD/flat:$PYTHONPATH"
export J2K_FLAT=1
cd flat

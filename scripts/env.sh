export ROOT=$PWD/.cache
export SYS=$ROOT/sysroot
export PATH=$SYS/usr/bin:$ROOT/gail/bin:$ROOT/kdu/bin/Linux-x86-64-gcc:$PATH
export LD_LIBRARY_PATH=$SYS/usr/lib/x86_64-linux-gnu:$ROOT/gail/lib:$ROOT/kdu/lib/Linux-x86-64-gcc:$ROOT/kdu/bin/Linux-x86-64-gcc
export PYTHONPATH=$ROOT/python

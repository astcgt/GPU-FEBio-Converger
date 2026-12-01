#!/bin/bash
# Fetch FEBio 4.13, apply the patches of this repository and build it with the Pardiso (MKL) CPU solver.
#
#   bash scripts/build_febio.sh [core|all]      (default: all)
#
#   core : patches 1-5 and the rigid-joint output fix (convergence, restart, prestrain, delayed tie)
#   all  : core + the frictional stick-memory patch set (6-8). Stick memory is OFF unless BIOCAGE_STICK_MEMORY=1 is set
#          in the environment, so an 'all' build behaves like a 'core' build by default.
#
# Requirements: git, cmake >= 3.16, a C++17 compiler, Intel oneMKL (set MKLROOT, e.g. the oneAPI install or a
# 'pip install mkl mkl-devel mkl-static' tree), zlib headers. About 20-40 minutes on 16 cores.
set -e
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SET="${1:-all}"
SRC="${FEBIO_SRC:-$HERE/third_party/FEBio}"
MKLROOT="${MKLROOT:?set MKLROOT to the directory that holds include/mkl.h and lib/libmkl_core.*}"
if [ ! -d "$SRC/.git" ]; then
  git clone https://github.com/febiosoftware/FEBio.git "$SRC"
fi
if [ -n "$(git -C "$SRC" status --porcelain)" ]; then
  echo "$SRC has local modifications; commit, stash or remove them first (this script does not discard work)" >&2; exit 3
fi
git -C "$SRC" checkout -q 32ae206ff4881dfb54f62296cd1558e58ed9fcc6     # v4.13 release commit
case "$SET" in
  core) git -C "$SRC" apply "$HERE/patches/febio-4.13-core.patch" ;;
  all)  git -C "$SRC" apply "$HERE/patches/febio-4.13-all.patch" ;;
  *) echo "unknown set $SET (core|all)" >&2; exit 2 ;;
esac
echo "patched files:"; git -C "$SRC" diff --stat | tail -1
BUILD="${FEBIO_BUILD:-$SRC/cbuild}"
mkdir -p "$BUILD"
cmake -S "$SRC" -B "$BUILD" -DCMAKE_BUILD_TYPE=Release -DUSE_MKL=ON \
  -DMKLROOT="$MKLROOT" -DMKL_INC="$MKLROOT/include" -DMKL_LIB_DIR="$MKLROOT/lib" -DMKL_OMP_LIB="$MKLROOT/lib/libiomp5.so" \
  -DUSE_ZLIB=ON -DUSE_HYPRE=OFF -DUSE_LEVMAR=OFF -DUSE_MMG=OFF -DUSE_FFTW=OFF -DUSE_NLOPT=OFF -DUSE_SUPERLU_MT=OFF
if [ "${CONFIGURE_ONLY:-0}" = 1 ]; then echo "configured $BUILD (CONFIGURE_ONLY=1, not built)"; exit 0; fi
cmake --build "$BUILD" -j "${JOBS:-16}"
echo "built $BUILD/bin/febio4 (run with LD_LIBRARY_PATH=$MKLROOT/lib if libiomp5.so is not on the loader path)"

#!/bin/bash
# Build the FEBio cuDSS linear-solver plugin (libfebio_cudss.so).
#
# Environment (or edit the defaults):
#   FEBIO_SRC   FEBio 4.13 source tree (headers: FECore/*.h)
#   FEBIO_LIB   directory with the built libfecore.so (default $FEBIO_SRC/cbuild/lib)
#   CUDA_INC    directory with cudss.h (and cuda_runtime_api.h, unless CUDART_INC is given)
#   CUDA_LIB    directory with libcudss.so or libcudss.so.0 (and libcudart.so*, unless CUDART_LIB is given)
#   CUDART_INC, CUDART_LIB   optional: separate CUDA runtime header / library directories (pip wheels keep them apart)
#   EXTRA_INC                optional extra include directory (the pip runtime wheel lacks crt/host_defines.h; the
#                            nvidia-cuda-nvcc-cu12 wheel ships it under cuda_nvcc/include)
#
# Example with the NVIDIA pip wheels (pip install nvidia-cudss-cu12 nvidia-cuda-runtime-cu12):
#   pip install nvidia-cudss-cu12 nvidia-cuda-runtime-cu12 nvidia-cuda-nvcc-cu12
#   NV=$(python -c "import nvidia, os; print(os.path.dirname(nvidia.__path__[0]))")/nvidia
#   CUDA_INC=$NV/cu12/include CUDA_LIB=$NV/cu12/lib CUDART_INC=$NV/cuda_runtime/include CUDART_LIB=$NV/cuda_runtime/lib EXTRA_INC=$NV/cuda_nvcc/include bash plugin/build.sh
#
# FECore and the cuDSS / CUDA runtime directories are written into the rpath, so the plugin finds them without LD_LIBRARY_PATH.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
FEBIO_SRC="${FEBIO_SRC:-$D/../third_party/FEBio}"
FEBIO_LIB="${FEBIO_LIB:-$FEBIO_SRC/cbuild/lib}"
CUDA_INC="${CUDA_INC:-$D/../third_party/cuda/include}"
CUDA_LIB="${CUDA_LIB:-$D/../third_party/cuda/lib}"
CUDART_INC="${CUDART_INC:-$CUDA_INC}"
CUDART_LIB="${CUDART_LIB:-$CUDA_LIB}"
OUT="${OUT:-$D/libfebio_cudss.so}"
for f in "$FEBIO_SRC/FECore/sdk.h" "$FEBIO_LIB/libfecore.so" "$CUDA_INC/cudss.h" "$CUDART_INC/cuda_runtime_api.h"; do
  [ -e "$f" ] || { echo "missing: $f" >&2; exit 1; }
done
if   [ -e "$CUDA_LIB/libcudss.so" ];   then CUDSS_L=-lcudss
elif [ -e "$CUDA_LIB/libcudss.so.0" ]; then CUDSS_L=-l:libcudss.so.0
else echo "missing: $CUDA_LIB/libcudss.so[.0]" >&2; exit 1; fi
if   [ -e "$CUDART_LIB/libcudart.so" ];    then CUDART_L=-lcudart
elif [ -e "$CUDART_LIB/libcudart.so.12" ]; then CUDART_L=-l:libcudart.so.12
else echo "missing: $CUDART_LIB/libcudart.so[.12]" >&2; exit 1; fi
g++ -O3 -fPIC -shared -std=gnu++17 -DLINUX -w \
  -I"$FEBIO_SRC" -I"$CUDA_INC" -I"$CUDART_INC" ${EXTRA_INC:+-I"$EXTRA_INC"} "$D/CuDSSSolver.cpp" -o "$OUT" \
  -L"$FEBIO_LIB" -lfecore -L"$CUDA_LIB" $CUDSS_L -L"$CUDART_LIB" $CUDART_L \
  -Wl,-rpath,"$CUDA_LIB" -Wl,-rpath,"$CUDART_LIB" -Wl,-rpath,"$FEBIO_LIB"
echo "built $OUT"

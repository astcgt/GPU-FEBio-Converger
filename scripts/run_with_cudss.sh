#!/bin/bash
# Run a FEBio model on the GPU with the cuDSS plugin.
#   bash scripts/run_with_cudss.sh model.feb [gpu_index] [cpu_threads]
# The plugin always uses CUDA device 0 of the process, so the GPU is chosen with CUDA_VISIBLE_DEVICES.
# The CPU threads are used by FEBio's element assembly (OpenMP) and by any remaining MKL calls.
set -e
HERE="$(cd "$(dirname "$0")/.." && pwd)"
FEB="${1:?usage: run_with_cudss.sh model.feb [gpu_index] [cpu_threads]}"
GPU="${2:-0}"; THREADS="${3:-8}"
FEBIO="${FEBIO:-$HERE/third_party/FEBio/cbuild/bin/febio4}"
CNF="${CNF:-$HERE/plugin/febio_cudss.xml}"
[ -f "$CNF" ] || { echo "copy plugin/febio_cudss.xml.example to plugin/febio_cudss.xml and set the plugin path" >&2; exit 1; }
export CUDA_VISIBLE_DEVICES="$GPU" OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS="$THREADS"
# optional: FEBIO_CUDSS_HYBRID=1 keeps part of the factors in host memory (untested at scale, see README)
exec "$FEBIO" -cnf "$CNF" -i "$FEB"

# GPU-FEBio-Converger

**English** | [繁體中文](README.zh-TW.md)

**FEBio 4.13 with a cuDSS GPU sparse direct solver, convergence fixes, and a fix for the artificial creep of frictional
contact.** Source patches, a drop-in linear-solver plugin, build scripts, and the validation evidence.

[FEBio](https://febio.org) is the open-source (MIT) finite-element solver for biomechanics. This repository is an
unofficial set of improvements, written for a cervical spine / interbody cage study, that other FEBio users may want:

| Problem in stock FEBio 4.13 | What this repository adds | Evidence |
|---|---|---|
| The Pardiso CPU solver dominates the wall time of large nonlinear runs. | **`plugin/`: a linear-solver plugin backed by [NVIDIA cuDSS](https://developer.nvidia.com/cudss)** (`<linear_solver type="cudss"/>`). Same matrix formats as Pardiso, no change to assembly. | 2.2x end-to-end (2.7x in the solver) on a 218k-equation contact model; 3.8x on a 202k-equation linear elasticity solve; results equal to the CPU solver to 1e-11 on a model without frictional contact and to 0.33 % on tied-contact metrics. |
| Runs **stall** in a line-search loop with a converged residual, or **crash** on a NaN spring length. | **Patches 1-2**: a zero line step is accepted once the residual has dropped by 1e6; NaN in a load curve lookup throws FEBio's own retry exception instead of segfaulting. | Converged results unchanged to 5e-8 mm; a C0-C7 spine extension that stopped at 99.9 % load now finishes. |
| A body held in **Coulomb stick creeps** by a fixed amount per increment: the result depends on the number of time steps. | **Patch 6-7 "stick memory"** for `sliding-elastic` contact: stick anchors survive the increment, slipped points are return-mapped onto the friction cone (switch: `BIOCAGE_STICK_MEMORY=1`). | Block test: drift 0.076 -> 0.604 mm as increments go 10 -> 80 with the stock contact law; < 2e-6 mm in all 24 runs with stick memory. Cage hold drift 0.04-0.30 mm -> 0.0001-0.002 mm. |
| Restart (`febio4 -r`) segfaults when plotting rigid-domain data; the uncoupled prestrain wrapper cannot change volume; a 2.5-format rigid moment loses its `type` attribute. | **Patches 4, 5, 8** | One-hex prestrain test z 0.800 (was 0.862); kill-and-resume equal to the uninterrupted run to 4e-7. |

Details of every patch: [`patches/PATCHES.md`](patches/PATCHES.md). Validation process, tables and limits:
[`validation/VALIDATION.md`](validation/VALIDATION.md).

![overview](docs/figures/overview.png)

## What was overcome, in pictures

**Artificial creep of a sticking body.** FEBio's sliding-elastic contact moves the stick anchor to the current position at the
start of every increment, so the elastic offset that holds the body is reset and rebuilt by a small slip each time. The patch
keeps the anchor.

![stick memory](docs/figures/stick_memory.png)

The block test shows it directly: same load history, more increments, more drift with the stock law; a flat hold with
stick memory (`validation/stick_creep_test.py`, results in `validation/results/`).

![block time history](validation/figures/block_time_history.png)

![stick creep](validation/figures/stick_creep.png)

On the cage models the same fix takes the drift during a 0.5 s hold from 0.035-0.30 mm down to 0.0001-0.002 mm
(two designs, two directions, values from the study log).

![cage hold drift](validation/figures/cage_hold_drift.png)

**Stall in the line search.** The quasi-Newton loop rejected a converged state because the line search returned a zero step.

![line search flow](docs/figures/line_search_flow.png)

**GPU linear solver.** Only factorise-and-solve moves to the GPU; FEBio's assembly, contact search and Newton loop are untouched.

![plugin architecture](docs/figures/plugin_architecture.png)

![speed](validation/figures/speed.png)

**Does the GPU solver give the same answer?** Equal to round-off without friction, within 0.33 % with tied contact. With
real friction the read-out is path dependent: two GPU runs of the same deck differ as much as GPU and CPU do, so those
rows are marked not equivalent rather than hidden.

![gpu vs cpu](validation/figures/gpu_vs_cpu_agreement.png)

## Contents

```
plugin/      CuDSSSolver.cpp (141 lines), build.sh, febio_cudss.xml.example   - the GPU linear solver plugin
patches/     febio-4.13-core.patch, febio-4.13-friction-stick-memory.patch, febio-4.13-all.patch, PATCHES.md
scripts/     build_febio.sh (clone 4.13, apply, cmake with MKL), run_with_cudss.sh
validation/  VALIDATION.md, stick_creep_test.py (self-contained block test), compare_runs.py (CPU vs GPU check),
             plot_stick_creep.py, plot_evidence.py, results/ (JSON, CSV, Markdown tables), figures/
docs/        make_schematics.py and the schematic figures used above
```

Not included, by licence or size: FEBio itself (cloned by the build script), Intel oneMKL, the CUDA runtime and cuDSS
(install from NVIDIA or `pip install nvidia-cudss-cu12`), and the spine / cage models of the study.

## Quick start

```bash
git clone https://github.com/astcgt/GPU-FEBio-Converger.git
cd GPU-FEBio-Converger

# 1. FEBio 4.13 + patches, CPU (Pardiso) solver. Needs cmake, g++ >= 9, Intel oneMKL (MKLROOT), zlib.
MKLROOT=/opt/intel/oneapi/mkl/latest bash scripts/build_febio.sh all      # 'core' = without the friction set

# 2. cuDSS plugin. Needs the CUDA 12 runtime and cuDSS (headers + libraries); the NVIDIA pip wheels are enough:
#    pip install nvidia-cudss-cu12 nvidia-cuda-runtime-cu12 nvidia-cuda-nvcc-cu12   (recipe in plugin/build.sh)
FEBIO_SRC=third_party/FEBio CUDA_INC=/path/cuda/include CUDA_LIB=/path/cuda/lib bash plugin/build.sh
cp plugin/febio_cudss.xml.example plugin/febio_cudss.xml      # then set the absolute path of libfebio_cudss.so

# 3. Run a model on GPU 0 with 8 CPU threads for assembly.
LD_LIBRARY_PATH=$MKLROOT/lib bash scripts/run_with_cudss.sh model.feb 0 8

# 4. Frictional stick memory (patched 'all' build only; off by default).
BIOCAGE_STICK_MEMORY=1 third_party/FEBio/cbuild/bin/febio4 -i model.feb
```

Alternatively, in the `.feb` file: `<Control><solver><linear_solver type="cudss"/></solver></Control>` and
`febio4 -import plugin/libfebio_cudss.so -i model.feb`.

Plugin options: `ir_steps` (iterative refinement steps, default 1, as Pardiso in FEBio); environment
`FEBIO_CUDSS_HYBRID=1` turns on cuDSS hybrid host/device memory for factors larger than the GPU (see limits).
The plugin uses CUDA device 0 of the process: select the GPU with `CUDA_VISIBLE_DEVICES`.

## How the pieces work

**cuDSS plugin.** FEBio's `LinearSolver` interface asks for a sparse matrix object, then calls `PreProcess` (pattern known),
`Factor` (values known) and `BackSolve`. The plugin hands FEBio its own `CompactSymmMatrix` (symmetric: upper triangle in
CSR, 1-based, exactly what Pardiso gets) or `CRSSparseMatrix` (unsymmetric, needed for frictional contact), uploads
pattern and values, runs cuDSS analysis once per pattern, refactors on every Newton reform and solves on the device.
Nothing in FEBio's assembly or Newton loop changes, so the plugin is a pure linear-algebra swap. As an analogy:
the factory line stays the same; only its slowest machine is replaced by a faster one.

**Line-search stall (patch 2).** FEBio's quasi-Newton loop treats a line-search step below `lsmin` as a failed
iteration. With frictional contact the solver often reaches a state where the residual has fallen by six or more
orders of magnitude and the line search then finds nothing to improve, returns step 0, and the converged state is rejected
until the iteration limit. The patch accepts the zero step when `|R| < 1e-6 |R0|`.

**Stick memory (patch 6-7).** In `sliding-elastic` contact the tangential traction of a sticking point is `eps * (x - x_anchor)`.
Stock FEBio moves the anchor to the current projection at the start of every increment, so the elastic offset, and
with it the traction that holds the body, is reset each increment and rebuilt by a small slip. The result is a drift
proportional to the increment count. As an analogy: a person stands on a slope, and every second the soles of
the shoes are set flat again, so each time the person slides down a little. The patch keeps the anchor of a sticking point across increments and, for a point
that slipped, puts the anchor on the friction cone (classical return mapping) so the next trial traction starts from the
slip traction instead of zero. Slip direction and stiffness follow the elastoplastic Coulomb formulation. The switch is an
environment variable so restart dumps of stock 4.13 stay loadable.

## Limits, stated plainly

- **Frictional problems are path dependent.** Two runs of the same frictional cage model differ by up to 33 % in cage slip,
  GPU against CPU and GPU against GPU alike, because threaded sparse solvers are not bit-reproducible and the adaptive
  stepper amplifies last-digit differences into different retry sequences. The GPU solver is not the cause; the problem
  is. Use replicate runs. Tied-contact models agree to 0.33 %, a model without frictional contact to 1e-11.
- **Speed numbers are single logged runs** on a shared node (AMD EPYC 7742, NVIDIA A100 40 GB), not a benchmark suite.
- **Stick memory near the friction limit** (0.9 x mu x Fn) did not converge with fixed steps in 3 of 4 block cases; with
  FEBio's automatic stepper 3 of 4 converged. Stock FEBio "converges" there only because it lets the body creep.
- **Memory.** A 1.55 M-equation model exceeded the 40 GB device memory, and the hybrid host/device mode then exceeded the
  64 GB host memory of the account; the hybrid mode has no successful large run. Up to about 220k equations with
  frictional contact fits comfortably on a 40 GB A100.
- **A full GPU** (memory taken by other processes) makes `cudssCreate` fail with status 4; the run then stops at once.
- **Platform.** Built and used on Linux x86-64 only (Ubuntu 22.04, gcc 11.4, CUDA 12.1 runtime, cuDSS 0.5.0). The cuDSS 0.8
  pip-wheel build compiles and links but has never been run. `scripts/build_febio.sh` was run end to end from a fresh clone
  (fetch from GitHub, patch, configure, full build with 4 jobs); that build reproduced all 32 runs of the stick-creep table
  exactly, and the plugin compiled and linked against it (`validation/results/clean_checkout_build.json`). This was done on
  the development server, not on a second machine. FEBio 4.13 commit `32ae206`; the FEBio `develop` branch has moved on,
  check before porting a patch.

## Reproduce

```bash
export LD_LIBRARY_PATH=$MKLROOT/lib
python validation/stick_creep_test.py --stock /path/stock/febio4 --patched /path/patched/febio4 --n 10,20,40,80 --auto --off
python validation/plot_stick_creep.py stick_creep_runs/stick_creep.json
python validation/plot_evidence.py          # the evidence figures, from validation/results/ only
python docs/make_schematics.py              # the schematics
python validation/compare_runs.py run_cpu/ run_gpu/ --threshold 1e-4     # your own model, two runs
```

The block test takes a few minutes on one CPU core and needs only Python 3 (matplotlib for the figure). The `--stock`
binary in the shipped results is the core-patched build (the core set does not touch the sliding-elastic contact code);
`--off` runs the friction-patched binary with the switch unset and reproduces it, which is the default-off check.

## Keywords

FEBio, FEBio 4, FEBio GPU, FEBio cuDSS, FEBio plugin, FEBio linear solver, FEBio Pardiso alternative, FEBio convergence,
FEBio line search, FEBio sliding-elastic contact, FEBio friction creep, Coulomb stick-slip finite element, return mapping
friction, GPU sparse direct solver, cuDSS, CUDA finite element, biomechanics finite element, spine finite element,
interbody cage simulation, nonlinear FEM contact convergence.

## Citing

See [`CITATION.cff`](CITATION.cff). Please also cite FEBio: Maas SA, Ellis BJ, Ateshian GA, Weiss JA. *FEBio: Finite
Elements for Biomechanics.* J Biomech Eng 134(1):011005, 2012.

## Licence

MIT (see [`LICENSE`](LICENSE)). The patches modify FEBio source code, which is MIT-licensed by the University of Utah, Columbia
University and others; this project is not affiliated with the FEBio project. cuDSS and the CUDA runtime are NVIDIA software
under their own licence and are not redistributed here.


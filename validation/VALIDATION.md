# Validation: process and evidence

Three questions, each with its own test, its own file in `results/` and a stated limit.

1. Do the patches change a result that the stock build already computes correctly? (regression)
2. Does the cuDSS GPU solver give the same answer as the Pardiso CPU solver? (solver equivalence)
3. Does the stick-memory patch remove the artificial creep, and what does it cost? (frictional contact)

The models come from a human cervical spine study (C3-C4 segment with an interbody cage; the model data are not
redistributed). Where a number is read from the study's decision log and the raw run files are not in this repository,
the table says so. Every number is from a deterministic finite-element run: the spread describes the tested cases, not a
population, and does not extend to models outside the tested set.

## 1. Regression: patched build against the stock / earlier build

**Test.** The same input file is run on both builds; nodal displacement histories of the tracked nodes are compared at the
final time: `rel = max |a - b| / max |a|`. Threshold `1e-4`.

| Case | Build pair | Cases | Worst rel. difference | File |
|---|---|---|---|---|
| Intact C3-C4 segment (facet contact without friction), deformable bone, 1.5 N m, six load directions, CPU (Pardiso) | core patch set, build of 2026-11-03, vs the build of 2026-10-21 | 6 | 4.8e-12 | `results/patch_regression_fsu_c0c7.json` (`fsu/*`) |
| Same, GPU (cuDSS) | same | 6 | 7.9e-12 | same (`fsu_gpu/*`) |
| C0-C7 cervical spine with frictional facet contact, flexion | same | 1 | 1.1e-4 (0.004 mm) | same (`c0c7/flex_pos_y`) |
| C0-C7, extension | same | 1 | 2.1e-2 (0.12 mm on a 5.6 mm displacement) | same (`c0c7/flex_neg_y`) |
| Intact C3-C4 segment, six directions | patches 1-2 vs stock 4.13 (2026-10-22) | 6 | identical step sequence (25 steps), final displacements within 5e-8 mm | decision log, raw files not included |
| C0-C7 flexion | patches 1-2 vs stock | 1 | 2e-5 at the final state; the patched build skips some step cut-backs, so intermediate time points differ | decision log |
| C0-C7 extension | patches 1-2 vs stock | 1 | stock build stops at 99.9 % of the load (line-search stall), patched build completes 100 %; at the stock build's last time the C0 rotation differs by 0.12 % | decision log |
| One-hex prestrain test (patch 5) | patched vs stock | 1 | stock: target z 0.80 gives z 0.862, x = y 1.077; patched: z 0.800, x = y = 1.000 | decision log |
| Checkpoint / resume (patch 4) | killed-and-resumed vs uninterrupted | 1 | 4e-7 | decision log |

**Reading.** On the segment without frictional contact the patches are inactive and the builds agree to round-off. On the frictional
C0-C7 model the two builds take different adaptive step sequences (46 vs 56 attempted steps in extension); the end state
differs at the 1e-4 to 2e-2 level, which is the path dependence of frictional contact with an adaptive stepper, not a
patch effect on a converged state. The extension case was accepted earlier at 99.9 % load on the stock build; with
patch 2 it finishes.

## 2. Solver equivalence: cuDSS (GPU) against Pardiso (CPU)

**Test.** Byte-identical input files, one run with `<linear_solver type="pardiso">` on 16 CPU cores, one with the cuDSS
plugin on one A100. Compared at the evaluation state. `e = (GPU - CPU) / |CPU|`; for repeat runs without a natural
reference `|a - b| / mean`. One-sided equivalence t test against a pre-registered margin, Holm-adjusted; "equivalent" = adjusted
p < 0.05 and every case inside the margin. Full table with the per-case errors: `results/gpu_vs_cpu_equivalence.csv`.

| Quantity | n | Margin | Max abs. error | Verdict |
|---|---|---|---|---|
| Intact segment (no frictional contact), nodal displacement, GPU vs CPU of the same binary, six directions | 6 | 1e-4 | 7.9e-12 | equivalent |
| Cage with TIED contact: squeeze-out friction coefficient | 15 | 2 % | 0.33 % | equivalent at 2 %, not at 0.01 % |
| Cage with tied contact: one-face slip bound | 15 | 2 % | 0.20 % | equivalent at 2 %, not at 0.01 % |
| Cage with tied contact: total normal force | 15 | 2 % | 0.043 % | equivalent at 2 %, not at 0.01 % |
| Cage with tied contact: peak soft-phase compression | 15 | 2 % | 0.17 % | equivalent at 2 %, not at 0.01 % |
| Cage with FRICTIONAL contact (mu 0.35): horizontal cage slip, GPU vs CPU | 3 | 5 % | 26 % | not equivalent |
| Same, two GPU runs of the same deck | 7 | 5 % | 33 % | not equivalent |
| Frictional interface shear, repeat runs | 9 | 5 % | 20 % | not equivalent |

**Reading.** Without frictional contact the two linear solvers agree to 1e-11. With tied contact and an
adaptive time stepper, the last-digit differences of the two solvers lead to slightly different step sequences; the
read-outs still agree to a few tenths of a percent. With real frictional contact the read-out is path dependent and
run-to-run differences of tens of percent occur **between two GPU runs as well**: this is a property of the problem
(threaded reductions in Pardiso and cuDSS are not bit-reproducible, and the adaptive stepper amplifies the difference
into a different retry sequence), not a GPU solver error. For such problems, compare designs with replicate runs.

**Speed** (single runs, 2026-10, one shared node, not a controlled benchmark):

| Model | CPU: Pardiso, 16 cores of an AMD EPYC 7742 | GPU: cuDSS on one NVIDIA A100-SXM4-40GB + the same 16 cores | Ratio |
|---|---|---|---|
| 3-D linear elasticity, 201,720 equations, one factorisation + solve | 7.9 s | 2.1 s | 3.8x |
| Cage insertion model, about 218,000 equations, full nonlinear run, same deck | 41.6 min (34.4 min in the linear solver) | 18.7 min (12.9 min in the linear solver) | 2.2x end to end, 2.7x in the solver |

Thread scaling of the CPU path on the small segment (188 identical iterations): 16 cores 54 s, 8 cores 59 s, 4 cores 76 s.
The 3.8x and the 2.7x are different models and different measurements (one factorisation + solve against a whole nonlinear
run); the rest of the 218k-equation run is assembly and contact search on the CPU.

![gpu vs cpu](figures/gpu_vs_cpu_agreement.png)

![speed](figures/speed.png)

## 3. Frictional contact: stick memory

### 3a. Block test (included, reproducible in seconds on a CPU)

`stick_creep_test.py` builds a two-block deck (upper block E 10 or 400 MPa on a clamped E 400 MPa block, sliding-elastic
contact, mu 0.3, auto penalty). A rigid plate presses with 4 N and then pushes sideways with 0.5 x mu x 4 N (half the
friction limit). From t 0.5 to 1.0 every load is constant. Coulomb's law: the block is in stick and must not move. The
same 1 s history is run with 10, 20, 40 and 80 increments.

Run on 2026-12-02. 'stock' = the core-patched 4.13 build (the core set does not touch the sliding-elastic contact code, so
this is the stock contact law; a pristine 4.13 binary was not kept), 'patched' = the friction-patched build with
`BIOCAGE_STICK_MEMORY=1`, 'patched_off' = the same binary with the variable unset (must equal 'stock'), 'patched_auto' =
'patched' with FEBio's automatic stepper. Fixed steps otherwise. Files: `results/stick_creep_ratio0.5.{json,md}`, figure
`figures/stick_creep.png`.

| E (MPa) | increments | stock contact law: drift in the hold (mm) | stick memory: drift (mm) | stick memory, auto stepper (mm) |
|---|---|---|---|---|
| 10 | 10 | +0.0755 | -2.0e-7 | -2.0e-7 |
| 10 | 20 | +0.151 | +6.3e-8 | +1.8e-6 |
| 10 | 40 | +0.302 | -2.5e-7 | -1.6e-7 |
| 10 | 80 | +0.604 | -3.0e-7 | +1.2e-7 |
| 400 | 10 | +0.00188 | +1.0e-7 | +1.0e-7 |
| 400 | 20 | +0.00376 | +9.1e-8 | +9.1e-8 |
| 400 | 40 | +0.00751 | +8.8e-8 | -1.2e-8 |
| 400 | 80 | +0.0150 | -1.6e-8 | +9.1e-8 |

![stick creep](figures/stick_creep.png)

![block time history](figures/block_time_history.png)

The time histories (`plot_evidence.py`, from the `history` field of the JSON) show the drift building up linearly through the
hold with the stock law and the flat hold with stick memory.

**Reading.** The 'patched_off' arm reproduces the 'stock' arm digit for digit in every case (default off). The stock drift is exactly proportional to the increment count (0.0755 mm per 10 increments at E 10 MPa): it is
the re-anchoring per increment, not physics. With stick memory the drift is below 2e-6 mm in all 24 runs, which is the
solver's convergence noise (`dtol 1e-6`).

**Limit (0.9 of the friction limit, `results/stick_creep_ratio0.9.md`).** With the tangential force at 0.9 x mu x Fn the
stock build "converges" and creeps 0.15-0.60 mm (E 10) / 0.0035-0.014 mm (E 400); the patched build with fixed steps did
not converge in 3 of 4 cases (it stops at the end of the normal-load ramp, t 0.4-0.475, before the tangential load is applied) and
converged in 1; with the automatic stepper it converged in 3 of 4 with drift 1e-7 to 3e-5 mm. A sticking body at 0.9 of
the limit is a stiff problem for the return map; the stock build only looks better because it does not hold the stick
constraint. Use an automatic stepper, and validate on your own model.

### 3b. Cage-level hold (from the study, raw files not included)

Two cage designs, two load directions, same checkpoint, a 0.5 s hold under a constant 100 N follower load and 1.5 N m
moment. Drift of the cage relative to the lower vertebra during the hold (linear-fit slope x 0.5 s, decision log 2026-11-18):

| Window | Stock contact law (per 0.5 s hold) | Stick memory (per 0.5 s hold) |
|---|---|---|
| design A, extension | +0.035 mm | +0.0007 mm |
| design B, extension | +0.119 mm | +0.0022 mm |
| design A, flexion | -0.165 mm | +0.0001 mm |
| design B, flexion | -0.298 mm | +0.0006 mm |

The stock drift was earlier shown to be proportional to the increment count at a fixed angle (0.05-0.46 mm across the
designs). Data file: `results/cage_hold_drift.json`.

![cage hold drift](figures/cage_hold_drift.png) With stick memory the hold shows no monotone drift (up / down steps about equal; peak-to-peak 0.0016-0.0035 mm).

### 3c. Convergence cost

In the four hold windows of 3b (two designs, two directions) the stick-memory law converged with 0 retries. It did not
rescue two other designs whose windows fail for material reasons within the first increments under both laws (soft-phase
locking of the cage under the load, BFGS and full Newton alike). No broader convergence statistics were collected. Patch 7 (c) found and
removed one hang that was specific to stick memory (anchor element outside the sparse profile).

## How to reproduce what is in this repository

```bash
# 1. stock and patched binaries (see scripts/build_febio.sh); the patched 'all' build is the stock build when the env var is unset
export LD_LIBRARY_PATH=$MKLROOT/lib
python validation/stick_creep_test.py --stock /path/stock/febio4 --patched /path/patched/febio4 --n 10,20,40,80 --auto --off
python validation/plot_stick_creep.py stick_creep_runs/stick_creep.json

# 2. CPU vs GPU on your own model: run it twice, then
python validation/compare_runs.py run_cpu/ run_gpu/ --threshold 1e-4
```

## What was not done

- No fresh GPU run was made for this repository; the GPU numbers above are the study's logged runs (2026-10 to 2026-11).
- No benchmark script for the 201,720-equation timing exists; the number is a logged single run.
- The hybrid cuDSS memory mode (`FEBIO_CUDSS_HYBRID=1`) has no successful large run: a 1.55 M-equation model exceeded both
  the 40 GB device memory and the 64 GB host memory cap of the account.
- The patched build has been used on Linux x86-64 (Ubuntu 22.04, gcc 11.4, CUDA 12.1 runtime, cuDSS 0.5.0, Intel oneMKL, AMD EPYC 7742 + NVIDIA A100 40 GB) only.

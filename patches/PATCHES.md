# The FEBio 4.13 patches

Base: FEBio v4.13, commit `32ae206ff4881dfb54f62296cd1558e58ed9fcc6` ("Prepared version 4.13 release", the `master` head at the
time of writing). Every patch is a few lines of C++ in the FEBio source tree. Apply with

```bash
git -C third_party/FEBio checkout 32ae206
git -C third_party/FEBio apply patches/febio-4.13-all.patch      # or febio-4.13-core.patch
```

`febio-4.13-all.patch` = `febio-4.13-core.patch` + `febio-4.13-friction-stick-memory.patch`. The combined patch is generated
from the validated source tree with `git diff`; applying it to a clean 32ae206 checkout reproduces that tree byte for byte
(15 files, 239 insertions, 10 deletions; checked 2026-12-02).

Every change is marked in the source with a `BIOCAGE patch` comment (the name of the study the fixes were written for).

## Core set (`febio-4.13-core.patch`) - convergence, crashes, restart

| # | File(s) | What it fixes | Default behaviour change? |
|---|---|---|---|
| 1 | `FECore/PointCurve.cpp` | `binarySearch` on a NaN argument (a spring length that became NaN in a diverging line search) wrapped a `size_t` index and read out of bounds: segfault. It now throws `NANInSolutionDetected`, FEBio's own path for NaN, so the step is retried with a smaller increment. | Only when the stock build would have crashed. |
| 2 | `FEBioMech/FESolidSolver2.cpp` | A zero line-search step (`s < lsmin`) was treated as "not converged" even when the residual had already dropped by a factor of 1e6 or more. With frictional contact the solver sat in a converged state, rejected it, reformed, and repeated this until the iteration limit: a stall. The zero step is no longer a failure once `|R| < 1e-6 |R0|`. | Only when the stock build would have stalled. Converged results are unchanged (see validation). |
| 3 | `FEBioMech/FETiedElasticInterface.*` | New tied-elastic parameter `init_time`: the tie is formed at that time in the current configuration instead of at activation. Needed to tie surfaces after an insertion step. | No (`init_time` default -1 = stock behaviour). |
| 4 | `FEBioMech/FERigidSolidDomain.cpp`, `FEBioMech/FEBioMechPlot.cpp` | Rigid domains did not save their material pointer in restart dumps, so plotting element data after `febio4 -r` dereferenced a null pointer: segfault. The pointer is now serialised and the stress plot has a null guard. Required for checkpoint / resume (`-dump=1`, `febio4 -r case.dmp`). | No. |
| 5 | `FEBioMech/FEPreStrainUncoupledElastic.*`, `FEBioMech/FEConstPrestrain.h` | The uncoupled prestrain wrapper applied the prestrain gradient to the deviatoric part only, so a prestrain with det != 1 changed shape but never volume (target z 0.80 gave z 0.862 and x, y +7.7 % on a single hex). `U / UJ / UJJ` now use `J * Jp`, with `Jp` taken from the gradient's current ramp. | Only for prestrain with det != 1 (one-hex test now gives z 0.800, x = y = 1.000). |
| 5c | `FEBioMech/FEGenericRigidJoint.cpp` | Output only: the generic rigid joint never stored the force and moment it applies, so `rigid_connector_data` (RCFx..RCMz) reported 0 for a rotation-driven joint. | No (output only). |

## Friction set (`febio-4.13-friction-stick-memory.patch`) - artificial creep in sliding-elastic contact

| # | File(s) | What it fixes | Default behaviour change? |
|---|---|---|---|
| 6 | `FEBioMech/FESlidingElasticInterface.*` | **Stick memory.** Stock FEBio copies the fresh projection into the stick anchor (`m_rsp`, `m_pmep`) at the start of every increment (`InitSlidingSurface`). A point that is in STICK therefore loses its elastic tangential offset every increment and the body drifts by about `t_s / eps` per increment under a constant load: creep proportional to the number of increments, with nothing physical behind it. With `BIOCAGE_STICK_MEMORY=1`: (a) a point that ended the last converged increment in stick keeps its anchor; (b) a point that slipped is re-anchored on the friction cone (return mapping, Wriggers 2006 ch. 5), so the next trial traction starts from the slip traction instead of zero; (c) the slip direction is the trial tangential traction direction (the kinematic incremental direction is noise at a hold and made Newton chatter); (d) a return-mapped slipping point uses the elastoplastic Coulomb tangent in the stiffness. The friction law itself (Coulomb return map in `ContactTraction`) is unchanged. | No. Off unless `BIOCAGE_STICK_MEMORY=1` is in the environment. Applied to frictional interfaces (`fric_coeff > 0`) only. |
| 7 | same files, `FECore/CompactUnSymmMatrix.cpp` | (a) The switch is an environment variable, not an input-file parameter, so the sliding-elastic parameter list and the restart-dump layout stay identical to stock 4.13 (FEBio refuses a dump whose parameter count differs). `BIOCAGE_CAGE_LAUGON=<tol>[,<maxaug>]` switches the frictional interfaces to augmented Lagrangian enforcement the same way. (b) With stick memory the anchor element can differ from the current element; the frozen-status branch of `ContactTraction` used to swap them, which wrote contact stiffness outside the sparse profile, and `BuildMatrixProfile` now adds the anchor element's couplings. (c) `CRSSparseMatrix::add` for a column that is absent from the row's profile bisected for ever (stock FEBio hangs there); it now reports the entry on stderr and drops it. (d) The settings in effect are written to the run's own log at the first contact update (`BIOCAGE patch 7: interface '<name>': stick_memory = 1, ...`), so every run carries its own evidence. | No, except that a profile miss produces a stderr line instead of a hang. |
| 8 | `FEBioXML/FEBioBoundarySection.cpp`, `FEBioXML/FEBioConstraintsSection.cpp` | The FEBio 2.5-format reader passed the `type` attribute (`load_type`, e.g. `type="ramp"`) to rigid forces but not to rigid moments, so `<force bc="Ry" type="ramp">0</force>` was a plain zero moment instead of "ramp the current reaction to the value". One line per reader. FEBio 4-format decks were never affected. | Only for 2.5-format decks that use `type=` on a rigid moment. |

## What the patches do NOT do

- They do not change FEBio's contact formulation, material models or time stepping.
- Patch 2 is a hard-coded criterion (`1e-6` residual drop). It is a pragmatic stall-breaker, not a general convergence theory.
- Stick memory removes the artificial creep of a sticking body. Near the friction limit (0.9 of `mu * Fn`) the fixed-step block test
  did not converge with the patch in 3 of 4 cases while the stock build "converged" by creeping; FEBio's automatic time stepper
  finished 3 of 4. Treat stick memory as an option to validate on your own model, not as a free upgrade.
- The patches are written and tested against 4.13 only. The FEBio `develop` branch has moved on; check whether a fix is still
  needed before porting.

# Validation: process and evidence
English first; the complete Chinese version follows below. ／ 前面是英文；後面是內容相同的完整中文版。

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

---

# 驗證：流程與證據（中文版，與上面英文版內容相同）

三個問題，每個都有自己的測試、自己在 `results/` 中的檔案，以及明確寫出的限制。

1. 對於原版建置本來就算對的結果，補丁會改變它嗎？（迴歸（regression））
2. cuDSS GPU 求解器給的答案，和 Pardiso CPU 求解器一樣嗎？（求解器等價）
3. 黏著記憶補丁能消除人工蠕變嗎？代價是什麼？（摩擦接觸）

模型來自一項人體頸椎研究（C3-C4 節段加椎間融合器；模型資料不重新散布）。凡是數字取自研究的決策紀錄、而原始執行檔不在這個倉庫裡的，表格都會註明。每個數字都來自確定性的有限元素執行：離散程度描述的是被測試的案例，不是母體，也不能延伸到測試集以外的模型。

## 1. 迴歸：有補丁的建置對原版／較早的建置

**測試。** 同一個輸入檔在兩個建置上各跑一次；在最終時間比較被追蹤節點的位移歷程：`rel = max |a - b| / max |a|`。門檻 `1e-4`。

| 案例 | 建置組合 | 案例數 | 最差相對差異 | 檔案 |
|---|---|---|---|---|
| 完整 C3-C4 節段（無摩擦的小面接觸），可變形骨，1.5 N m，六個載荷方向，CPU（Pardiso） | 核心補丁組，2026-11-03 的建置，對 2026-10-21 的建置 | 6 | 4.8e-12 | `results/patch_regression_fsu_c0c7.json`（`fsu/*`） |
| 同上，GPU（cuDSS） | 同上 | 6 | 7.9e-12 | 同上（`fsu_gpu/*`） |
| C0-C7 頸椎，有摩擦的小面接觸，屈曲 | 同上 | 1 | 1.1e-4（0.004 mm） | 同上（`c0c7/flex_pos_y`） |
| C0-C7，伸展 | 同上 | 1 | 2.1e-2（在 5.6 mm 位移上差 0.12 mm） | 同上（`c0c7/flex_neg_y`） |
| 完整 C3-C4 節段，六個方向 | 補丁 1-2 對原版 4.13（2026-10-22） | 6 | 步序完全相同（25 步），最終位移差在 5e-8 mm 內 | 決策紀錄，不附原始檔 |
| C0-C7 屈曲 | 補丁 1-2 對原版 | 1 | 最終狀態差 2e-5；有補丁的建置會略過一些步長回退，所以中間時間點不同 | 決策紀錄 |
| C0-C7 伸展 | 補丁 1-2 對原版 | 1 | 原版建置在 99.9 % 載荷停住（線搜尋卡住），有補丁的建置完成 100 %；在原版建置的最後時間，C0 旋轉相差 0.12 % | 決策紀錄 |
| 單一六面體預應變測試（補丁 5） | 有補丁對原版 | 1 | 原版：目標 z 0.80 得到 z 0.862，x = y 1.077；有補丁：z 0.800，x = y = 1.000 | 決策紀錄 |
| 檢查點／續跑（補丁 4） | 中斷後續跑對不中斷 | 1 | 4e-7 | 決策紀錄 |

**解讀。** 在沒有摩擦接觸的節段上，補丁不作用，兩個建置一致到捨入誤差。在有摩擦的 C0-C7 模型上，兩個建置走的自適應步序不同（伸展時嘗試步數 46 對 56）；最終狀態差在 1e-4 到 2e-2 的等級，這是有摩擦接觸搭配自適應步進器的路徑相依性，不是補丁對已收斂狀態的影響。伸展案例在原版建置上，較早是在 99.9 % 載荷被接受；有補丁 2 就能跑完。

## 2. 求解器等價：cuDSS（GPU）對 Pardiso（CPU）

**測試。** 輸入檔逐位元組相同，一次用 16 個 CPU 核心跑 `<linear_solver type="pardiso">`，一次用一張 A100 跑 cuDSS 外掛。在評估狀態比較。`e = (GPU - CPU) / |CPU|`；沒有自然參照的重複執行，用 `|a - b| / mean`。對事先登記的容許範圍（margin）做單邊等價 t 檢定，並做 Holm 校正；「等價」= 校正後 p < 0.05，且每個案例都在容許範圍內。含每個案例誤差的完整表格：`results/gpu_vs_cpu_equivalence.csv`。

| 量 | n | 容許範圍 | 最大絕對誤差 | 判定 |
|---|---|---|---|---|
| 完整節段（無摩擦接觸），節點位移，同一個執行檔的 GPU 對 CPU，六個方向 | 6 | 1e-4 | 7.9e-12 | 等價 |
| 綁定（TIED）接觸的融合器：擠出摩擦係數 | 15 | 2 % | 0.33 % | 在 2 % 等價，在 0.01 % 不等價 |
| 綁定接觸的融合器：單面滑移界限 | 15 | 2 % | 0.20 % | 在 2 % 等價，在 0.01 % 不等價 |
| 綁定接觸的融合器：總法向力 | 15 | 2 % | 0.043 % | 在 2 % 等價，在 0.01 % 不等價 |
| 綁定接觸的融合器：軟相壓縮峰值 | 15 | 2 % | 0.17 % | 在 2 % 等價，在 0.01 % 不等價 |
| 有摩擦（FRICTIONAL）接觸的融合器（mu 0.35）：融合器水平滑移，GPU 對 CPU | 3 | 5 % | 26 % | 不等價 |
| 同上，同一個輸入檔的兩次 GPU 執行 | 7 | 5 % | 33 % | 不等價 |
| 有摩擦介面的剪力，重複執行 | 9 | 5 % | 20 % | 不等價 |

**解讀。** 沒有摩擦接觸時，兩個線性求解器一致到 1e-11。綁定接觸搭配自適應時間步進器時，兩個求解器最後一位數的差異，會導致略有不同的步序；讀值仍然一致到千分之幾。有真實摩擦接觸時，讀值有路徑相依性，**連兩次 GPU 執行之間**也會出現幾十個百分點的差異：這是問題本身的性質（Pardiso 與 cuDSS 的多執行緒歸約（reduction）不是位元級可重現的，自適應步進器又把差異放大成不同的重試序列），不是 GPU 求解器的誤差。對這類問題，請用重複執行來比較設計。

**速度**（單次執行，2026-10，一個共用節點，不是受控的基準測試）：

| 模型 | CPU：Pardiso，AMD EPYC 7742 的 16 個核心 | GPU：一張 NVIDIA A100-SXM4-40GB 上的 cuDSS + 同樣的 16 個核心 | 比值 |
|---|---|---|---|
| 三維線彈性，201,720 個方程式，一次分解 + 求解 | 7.9 s | 2.1 s | 3.8x |
| 融合器插入模型，約 218,000 個方程式，完整非線性執行，同一個輸入檔 | 41.6 min（其中 34.4 min 在線性求解器） | 18.7 min（其中 12.9 min 在線性求解器） | 整體 2.2x，求解器 2.7x |

CPU 路徑在小節段上的執行緒擴展（188 次相同的迭代）：16 核 54 s，8 核 59 s，4 核 76 s。3.8x 與 2.7x 是不同的模型、不同的量測（一次分解 + 求解，對整個非線性執行）；218k 方程式執行的其餘部分，是在 CPU 上的組裝與接觸搜尋。

![gpu vs cpu](figures/gpu_vs_cpu_agreement.png)

![speed](figures/speed.png)

## 3. 摩擦接觸：黏著記憶

### 3a. 方塊測試（已附上，在 CPU 上幾秒就能重現）

`stick_creep_test.py` 建立一個雙方塊輸入檔（上方方塊 E 10 或 400 MPa，放在固定的 E 400 MPa 方塊上，sliding-elastic 接觸，mu 0.3，自動罰則（penalty））。一塊剛體板先用 4 N 下壓，再用 0.5 x mu x 4 N（摩擦極限的一半）往側向推。從 t 0.5 到 1.0，所有載荷都固定。依 Coulomb 定律：方塊處於黏著，不應該移動。同樣的 1 s 歷程，分別用 10、20、40、80 個增量執行。

執行日期 2026-12-02。'stock' = 套了核心補丁的 4.13 建置（核心組不碰 sliding-elastic 接觸程式碼，所以這就是原版接觸法則；沒有保留未動過的 4.13 執行檔），'patched' = 有摩擦補丁、設了 `BIOCAGE_STICK_MEMORY=1` 的建置，'patched_off' = 同一個執行檔、不設該變數（必須等於 'stock'），'patched_auto' = 用 FEBio 自動步進器的 'patched'。其餘皆為固定步長。檔案：`results/stick_creep_ratio0.5.{json,md}`，圖 `figures/stick_creep.png`。

| E (MPa) | 增量數 | 原版接觸法則：保持段漂移 (mm) | 黏著記憶：漂移 (mm) | 黏著記憶，自動步進器 (mm) |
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

時間歷程圖（`plot_evidence.py`，取自 JSON 的 `history` 欄位）顯示：原版法則下，漂移在整個保持段中線性累積；有黏著記憶時，保持段是平的。

**解讀。** 'patched_off' 組在每個案例都逐位數重現 'stock' 組（預設關閉）。原版的漂移與增量數剛好成正比（E 10 MPa 時每 10 個增量 0.0755 mm）：這是每個增量重新定錨造成的，不是物理。有黏著記憶時，24 次執行的漂移全部低於 2e-6 mm，這就是求解器的收斂雜訊（`dtol 1e-6`）。

**限制（摩擦極限的 0.9，`results/stick_creep_ratio0.9.md`）。** 當切向力為 0.9 x mu x Fn 時，原版建置「收斂」並蠕變 0.15-0.60 mm（E 10）／0.0035-0.014 mm（E 400）；有補丁、固定步長的建置，4 個案例中有 3 個不收斂（在法向載荷斜坡結束處停住，t 0.4-0.475，此時還沒施加切向載荷），1 個收斂；用自動步進器時 4 個中有 3 個收斂，漂移 1e-7 到 3e-5 mm。處於極限 0.9 的黏著物體，對回映來說是剛性（stiff）問題；原版建置只是看起來比較好，因為它沒有守住黏著約束。請使用自動步進器，並在自己的模型上驗證。

### 3b. 融合器層級的保持段（取自研究，不附原始檔）

兩種融合器設計，兩個載荷方向，同一個檢查點，在固定的 100 N 隨動載荷與 1.5 N m 力矩下保持 0.5 s。保持段內融合器相對下方椎體的漂移（線性擬合斜率 x 0.5 s，決策紀錄 2026-11-18）：

| 視窗 | 原版接觸法則（每 0.5 s 保持段） | 黏著記憶（每 0.5 s 保持段） |
|---|---|---|
| 設計 A，伸展 | +0.035 mm | +0.0007 mm |
| 設計 B，伸展 | +0.119 mm | +0.0022 mm |
| 設計 A，屈曲 | -0.165 mm | +0.0001 mm |
| 設計 B，屈曲 | -0.298 mm | +0.0006 mm |

先前已經顯示，在固定角度下，原版的漂移與增量數成正比（各設計間為 0.05-0.46 mm）。資料檔：`results/cage_hold_drift.json`。

![cage hold drift](figures/cage_hold_drift.png) 有黏著記憶時，保持段沒有單調漂移（上下步幅大致相等；峰對峰 0.0016-0.0035 mm）。

### 3c. 收斂的代價

在 3b 的四個保持視窗（兩種設計、兩個方向）中，黏著記憶法則都以 0 次重試收斂。對另外兩種設計，它沒能救回來：這兩種設計的視窗在最初幾個增量內，就因材料因素而失敗，兩種法則都一樣（融合器在載荷下的軟相鎖死，BFGS 與完整牛頓法皆然）。沒有收集更廣泛的收斂統計。補丁 7 (c) 找到並移除了一個只出現在黏著記憶下的卡死問題（錨點單元在稀疏輪廓之外）。

## 如何重現這個倉庫裡的內容

```bash
# 1. stock and patched binaries (see scripts/build_febio.sh); the patched 'all' build is the stock build when the env var is unset
export LD_LIBRARY_PATH=$MKLROOT/lib
python validation/stick_creep_test.py --stock /path/stock/febio4 --patched /path/patched/febio4 --n 10,20,40,80 --auto --off
python validation/plot_stick_creep.py stick_creep_runs/stick_creep.json

# 2. CPU vs GPU on your own model: run it twice, then
python validation/compare_runs.py run_cpu/ run_gpu/ --threshold 1e-4
```

## 沒有做的事

- 沒有為這個倉庫重新做 GPU 執行；上面的 GPU 數字是研究紀錄下來的執行（2026-10 到 2026-11）。
- 201,720 個方程式的計時，沒有基準測試腳本；那個數字是紀錄下來的單次執行。
- 混合式 cuDSS 記憶體模式（`FEBIO_CUDSS_HYBRID=1`）沒有成功的大型執行：一個 155 萬方程式的模型，同時超過 40 GB 的裝置記憶體與帳號 64 GB 的主機記憶體上限。
- 有補丁的建置只在 Linux x86-64（Ubuntu 22.04、gcc 11.4、CUDA 12.1 執行環境、cuDSS 0.5.0、Intel oneMKL、AMD EPYC 7742 + NVIDIA A100 40 GB）上用過。

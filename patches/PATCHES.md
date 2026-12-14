# The FEBio 4.13 patches
English first; the complete Chinese version follows below. ／ 前面是英文；後面是內容相同的完整中文版。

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

---

# FEBio 4.13 補丁（中文版，與上面英文版內容相同）

基準：FEBio v4.13，commit `32ae206ff4881dfb54f62296cd1558e58ed9fcc6`（"Prepared version 4.13 release"，撰寫時的 `master` 最新版）。每個補丁都只是 FEBio 原始碼樹裡的幾行 C++。套用方式如下

```bash
git -C third_party/FEBio checkout 32ae206
git -C third_party/FEBio apply patches/febio-4.13-all.patch      # or febio-4.13-core.patch
```

`febio-4.13-all.patch` = `febio-4.13-core.patch` + `febio-4.13-friction-stick-memory.patch`。合併補丁是用 `git diff` 從已驗證的原始碼樹產生的；套用到乾淨的 32ae206 checkout 上，會逐位元組重現那棵原始碼樹（15 個檔案，新增 239 行，刪除 10 行；2026-12-02 檢查）。

原始碼中每一處修改都有 `BIOCAGE patch` 註解標記（這是這些修正所屬研究的名稱）。

## 核心組（`febio-4.13-core.patch`）- 收斂、當機、重啟

| # | 檔案 | 修正什麼 | 是否改變預設行為？ |
|---|---|---|---|
| 1 | `FECore/PointCurve.cpp` | 對 NaN 引數呼叫 `binarySearch`（在發散的線搜尋（line search）中，彈簧長度變成 NaN）時，`size_t` 索引會溢位並讀到邊界外：造成記憶體存取錯誤（segfault）。現在它會丟出 `NANInSolutionDetected`，這是 FEBio 自己處理 NaN 的路徑，所以該步會以較小的增量（increment）重試。 | 只在原版建置本來會當機時才有差別。 |
| 2 | `FEBioMech/FESolidSolver2.cpp` | 零線搜尋步（`s < lsmin`）原本被視為「未收斂」，即使殘差（residual）已經下降 1e6 倍以上。有摩擦接觸時，求解器停在已收斂的狀態，卻拒絕它、重組矩陣，再重複，一直到迭代上限：造成卡住（stall）。現在只要 `|R| < 1e-6 |R0|`，零步就不再算失敗。 | 只在原版建置本來會卡住時才有差別。已收斂的結果不變（見驗證）。 |
| 3 | `FEBioMech/FETiedElasticInterface.*` | 新增綁定彈性（tied-elastic）參數 `init_time`：在該時間點，依當時的構形建立綁定，而不是在啟動時建立。要在插入步驟之後綁定表面時需要。 | 否（`init_time` 預設 -1 = 原版行為）。 |
| 4 | `FEBioMech/FERigidSolidDomain.cpp`、`FEBioMech/FEBioMechPlot.cpp` | 剛體區域（rigid domain）沒有把材料指標存進重啟檔（restart dump），所以在 `febio4 -r` 之後繪出單元資料時會解參考空指標：造成 segfault。現在指標會被序列化，應力繪圖也加了空指標保護。檢查點／續跑（`-dump=1`、`febio4 -r case.dmp`）需要它。 | 否。 |
| 5 | `FEBioMech/FEPreStrainUncoupledElastic.*`、`FEBioMech/FEConstPrestrain.h` | 非耦合（uncoupled）預應變包裝器只把預應變梯度套在偏量（deviatoric）部分，所以 det != 1 的預應變只會改變形狀，不會改變體積（單一六面體上，目標 z 0.80 得到 z 0.862，x、y 增加 7.7 %）。現在 `U / UJ / UJJ` 改用 `J * Jp`，其中 `Jp` 取自梯度目前的斜坡（ramp）值。 | 只影響 det != 1 的預應變（單一六面體測試現在得到 z 0.800、x = y = 1.000）。 |
| 5c | `FEBioMech/FEGenericRigidJoint.cpp` | 只影響輸出：一般剛體接頭（generic rigid joint）從未儲存它施加的力與力矩，所以對旋轉驅動的接頭，`rigid_connector_data`（RCFx..RCMz）回報 0。 | 否（只影響輸出）。 |

## 摩擦組（`febio-4.13-friction-stick-memory.patch`）- 滑動彈性接觸的人工蠕變

| # | 檔案 | 修正什麼 | 是否改變預設行為？ |
|---|---|---|---|
| 6 | `FEBioMech/FESlidingElasticInterface.*` | **黏著記憶（stick memory）。** 原版 FEBio 在每個增量開始時（`InitSlidingSurface`），把新的投影值複製到黏著錨點（`m_rsp`、`m_pmep`）。所以處於黏著（STICK）的點，每個增量都會失去它的彈性切向偏移，物體在固定載荷下每個增量會漂移約 `t_s / eps`：蠕變量與增量數成正比，背後沒有任何物理原因。在 `BIOCAGE_STICK_MEMORY=1` 時：(a) 上一個已收斂的增量結束時處於黏著的點，保留它的錨點；(b) 滑動過的點，在摩擦錐（friction cone）上重新定錨（回映（return mapping），Wriggers 2006 第 5 章），所以下一步的試探切向力從滑動力開始，而不是從零開始；(c) 滑動方向取試探切向力的方向（運動學上的增量方向在保持段只是雜訊，會讓牛頓法（Newton）來回震盪）；(d) 回映後仍在滑動的點，在勁度（stiffness）中使用彈塑性 Coulomb 切線。摩擦法則本身（`ContactTraction` 中的 Coulomb 回映）不變。 | 否。除非環境中有 `BIOCAGE_STICK_MEMORY=1`，否則關閉。只套用在有摩擦的介面（`fric_coeff > 0`）。 |
| 7 | 同上檔案，`FECore/CompactUnSymmMatrix.cpp` | (a) 開關是環境變數，不是輸入檔參數，所以 sliding-elastic 的參數清單與重啟檔的版面都與原版 4.13 完全相同（FEBio 會拒絕參數數量不同的重啟檔）。`BIOCAGE_CAGE_LAUGON=<tol>[,<maxaug>]` 以同樣方式，把有摩擦的介面切換成擴增拉格朗日（augmented Lagrangian）強制法。(b) 有黏著記憶時，錨點單元可能與目前單元不同；`ContactTraction` 的凍結狀態分支過去會把兩者對調，導致接觸勁度寫到稀疏輪廓（sparse profile）之外，現在 `BuildMatrixProfile` 會加入錨點單元的耦合。(c) `CRSSparseMatrix::add` 遇到列輪廓中不存在的欄時，會永遠做二分搜尋（原版 FEBio 會卡在這裡）；現在它會把該項目回報到 stderr 並丟棄。(d) 實際生效的設定，會在第一次接觸更新時寫進該次執行自己的紀錄檔（`BIOCAGE patch 7: interface '<name>': stick_memory = 1, ...`），所以每次執行都帶著自己的證據。 | 否，除了輪廓遺漏現在會產生一行 stderr 訊息，而不是卡住。 |
| 8 | `FEBioXML/FEBioBoundarySection.cpp`、`FEBioXML/FEBioConstraintsSection.cpp` | FEBio 2.5 格式的讀取器，把 `type` 屬性（`load_type`，例如 `type="ramp"`）傳給剛體力，卻沒有傳給剛體力矩，所以 `<force bc="Ry" type="ramp">0</force>` 只是一個零力矩，而不是「把目前的反力斜坡到該值」。每個讀取器改一行。FEBio 4 格式的輸入檔從未受影響。 | 只影響在剛體力矩上使用 `type=` 的 2.5 格式輸入檔。 |

## 這些補丁「不做」什麼

- 它們不改變 FEBio 的接觸公式、材料模型或時間步進。
- 補丁 2 是寫死的判準（殘差下降 `1e-6`）。它是務實的卡住終結器，不是通用的收斂理論。
- 黏著記憶消除了黏著物體的人工蠕變。在接近摩擦極限（`mu * Fn` 的 0.9）時，固定步長的方塊測試在有補丁時 4 個案例中有 3 個不收斂，而原版建置因為靠蠕變而「收斂」；FEBio 的自動時間步進器完成了 4 個中的 3 個。請把黏著記憶當成一個要在自己的模型上驗證的選項，不要當成免費的升級。
- 這些補丁只針對 4.13 撰寫與測試。FEBio 的 `develop` 分支已經往前走；移植之前，請先確認該修正是否仍然需要。

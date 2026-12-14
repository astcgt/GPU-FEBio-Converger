# GPU-FEBio-Converger

[English](README.md) | **繁體中文**

**FEBio 4.13 加上 cuDSS GPU 稀疏直接求解器、收斂修正，以及摩擦接觸「人工蠕變」的修正。** 內含原始碼補丁、可直接載入的線性求解器外掛、建置腳本與驗證證據。

[FEBio](https://febio.org) 是生物力學領域的開源（MIT）有限元素求解器。這個倉庫是為一項頸椎 C3-C4 椎間融合器（cage）研究寫的非官方改進，其他 FEBio 使用者也用得上：

| 原版 FEBio 4.13 的問題 | 這個倉庫提供什麼 | 證據 |
|---|---|---|
| 大型非線性分析的時間幾乎都花在 Pardiso CPU 線性求解器上。 | **`plugin/`：以 [NVIDIA cuDSS](https://developer.nvidia.com/cudss) 為後端的線性求解器外掛**（`<linear_solver type="cudss"/>`）。矩陣格式與 Pardiso 相同，組裝（assembly）完全不改。 | 21.8 萬方程式的接觸模型整體快 2.2 倍（線性求解部分 2.7 倍）；20.2 萬方程式的線彈性單次求解快 3.8 倍；無摩擦接觸模型的結果與 CPU 一致到 1e-11，綁定接觸（tied contact）指標一致到 0.33 %。 |
| 分析在殘差已收斂時**卡在線搜尋（line search）迴圈**，或因彈簧長度變成 NaN 而**當掉**。 | **補丁 1-2**：殘差已下降 1e6 倍時接受零線搜尋步；載荷曲線查表遇到 NaN 時丟出 FEBio 自己的重試例外，而不是記憶體越界。 | 已收斂的結果不變（5e-8 mm 內）；原本停在 99.9 % 載荷的 C0-C7 頸椎伸展分析現在跑完。 |
| **Coulomb 黏著（stick）狀態下的物體每個增量步都會滑一點**：結果取決於時間步數。 | **補丁 6-7「stick memory（黏著記憶）」**，用於 `sliding-elastic` 接觸：黏著錨點跨增量步保留，滑動過的點以回映（return mapping）放回摩擦錐上。開關：`BIOCAGE_STICK_MEMORY=1`。 | 方塊測試：原版接觸法則的漂移隨步數 10 → 80 從 0.076 mm 增到 0.604 mm；開黏著記憶後 24 次執行全部小於 2e-6 mm。融合器保持段漂移 0.04-0.30 mm → 0.0001-0.002 mm。 |
| 重啟（`febio4 -r`）時繪出剛體區域資料會當掉；uncoupled prestrain 無法改變體積；2.5 格式的剛體力矩掉了 `type` 屬性。 | **補丁 4、5、8** | 單一六面體預應變測試 z 0.800（原本 0.862）；中斷再續跑與不中斷的結果一致到 4e-7。 |

每個補丁的細節：[`patches/PATCHES.md`](patches/PATCHES.md)。驗證流程、表格與限制：[`validation/VALIDATION.md`](validation/VALIDATION.md)。

![overview](docs/figures/overview.png)

## 我們克服了什麼（圖解）

**黏著物體的人工蠕變。** FEBio 的 sliding-elastic 接觸在每個增量步開始時把黏著錨點移到目前位置，撐住物體的彈性偏移因此被歸零，再靠一小段滑動重建。補丁把錨點保留下來。

![stick memory](docs/figures/stick_memory.png)

方塊測試直接看得到：同一段載荷歷程，步數越多、原版法則漂移越多；開黏著記憶後保持段是平的（`validation/stick_creep_test.py`，結果在 `validation/results/`）。

![block time history](validation/figures/block_time_history.png)

![stick creep](validation/figures/stick_creep.png)

在融合器模型上，同一個修正把 0.5 秒保持段的漂移從 0.035-0.30 mm 降到 0.0001-0.002 mm（兩個設計、兩個方向，數值取自研究紀錄）。

![cage hold drift](validation/figures/cage_hold_drift.png)

**線搜尋卡住。** 準牛頓迴圈因為線搜尋回傳零步長而把已收斂的狀態判成失敗。

![line search flow](docs/figures/line_search_flow.png)

**GPU 線性求解器。** 只有「分解＋求解」搬到 GPU；FEBio 的組裝、接觸搜尋與牛頓迴圈完全不動。

![plugin architecture](docs/figures/plugin_architecture.png)

![speed](validation/figures/speed.png)

**GPU 求解器給的答案一樣嗎？** 無摩擦時一致到捨入誤差，綁定接觸一致到 0.33 %。有真實摩擦時結果有路徑相依性：同一個模型跑兩次 GPU 的差異和 GPU 對 CPU 一樣大，所以這幾列照實標為「不等價」而不是藏起來。

![gpu vs cpu](validation/figures/gpu_vs_cpu_agreement.png)

## 內容

```
plugin/      CuDSSSolver.cpp（141 行）、build.sh、febio_cudss.xml.example   - GPU 線性求解器外掛
patches/     febio-4.13-core.patch、febio-4.13-friction-stick-memory.patch、febio-4.13-all.patch、PATCHES.md
scripts/     build_febio.sh（下載 4.13、套補丁、用 MKL 設定 cmake）、run_with_cudss.sh
validation/  VALIDATION.md、stick_creep_test.py（獨立的方塊測試）、compare_runs.py（CPU 對 GPU 比對）、
             plot_stick_creep.py、plot_evidence.py、results/（JSON、CSV、Markdown 表）、figures/
docs/        make_schematics.py 與上面用到的示意圖
```

因授權或大小而不收錄：FEBio 本身（建置腳本會自動下載）、Intel oneMKL、CUDA 執行環境與 cuDSS（向 NVIDIA 取得，或 `pip install nvidia-cudss-cu12`），以及研究用的脊椎／融合器模型。

## 快速開始

```bash
git clone https://github.com/astcgt/GPU-FEBio-Converger.git
cd GPU-FEBio-Converger

# 1. FEBio 4.13 + 補丁，CPU（Pardiso）求解器。需要 cmake、g++ >= 9、Intel oneMKL（MKLROOT）、zlib。
MKLROOT=/opt/intel/oneapi/mkl/latest bash scripts/build_febio.sh all      # 'core' = 不含摩擦補丁組

# 2. cuDSS 外掛。需要 CUDA 12 執行環境與 cuDSS（標頭檔 + 函式庫）；用 NVIDIA 的 pip wheel 就夠：
#    pip install nvidia-cudss-cu12 nvidia-cuda-runtime-cu12 nvidia-cuda-nvcc-cu12   （做法寫在 plugin/build.sh）
FEBIO_SRC=third_party/FEBio CUDA_INC=/path/cuda/include CUDA_LIB=/path/cuda/lib bash plugin/build.sh
cp plugin/febio_cudss.xml.example plugin/febio_cudss.xml      # 填入 libfebio_cudss.so 的絕對路徑

# 3. 在 GPU 0 上跑模型，組裝用 8 條 CPU 執行緒。
LD_LIBRARY_PATH=$MKLROOT/lib bash scripts/run_with_cudss.sh model.feb 0 8

# 4. 摩擦黏著記憶（只有 'all' 建置有，預設關閉）。
BIOCAGE_STICK_MEMORY=1 third_party/FEBio/cbuild/bin/febio4 -i model.feb
```

也可以在 `.feb` 檔內寫 `<Control><solver><linear_solver type="cudss"/></solver></Control>`，再用
`febio4 -import plugin/libfebio_cudss.so -i model.feb` 執行。

外掛選項：`ir_steps`（迭代修正步數，預設 1，與 FEBio 的 Pardiso 相同）；環境變數 `FEBIO_CUDSS_HYBRID=1` 開啟 cuDSS 的主機／裝置混合記憶體模式（見限制）。外掛固定使用行程的 CUDA 裝置 0，請用 `CUDA_VISIBLE_DEVICES` 選卡。

## 原理（白話）

**cuDSS 外掛。** FEBio 的 `LinearSolver` 介面先要一個稀疏矩陣物件，再依序呼叫 `PreProcess`（已知稀疏樣式）、`Factor`（已知數值）、`BackSolve`。外掛交給 FEBio 它自己的 `CompactSymmMatrix`（對稱：上三角 CSR、1-based，和 Pardiso 拿到的一模一樣）或 `CRSSparseMatrix`（非對稱，摩擦接觸需要），把樣式和數值上傳到 GPU，每個樣式做一次 cuDSS 分析，每次牛頓重組（reform）重新分解、在裝置上求解。FEBio 的組裝與牛頓迴圈完全不動，所以這只是把線性代數換掉。打個比方：工廠的生產線不變，只是把最慢的那台機器換成快的。

**線搜尋卡住（補丁 2）。** FEBio 的準牛頓迴圈把線搜尋步長小於 `lsmin` 視為該次迭代失敗。有摩擦接觸時，求解器常常已經把殘差降了六個數量級以上，線搜尋卻找不到能再改善的方向，回傳步長 0，於是「已收斂的狀態被判定為失敗」，一直重來到迭代上限。補丁在 `|R| < 1e-6 |R0|` 時接受零步長。

**黏著記憶（補丁 6-7）。** 在 `sliding-elastic` 接觸裡，黏著點的切向力是 `eps * (x - x_錨點)`。原版 FEBio 在每個增量步開始時把錨點移到目前投影位置，所以撐住物體的彈性偏移每步被歸零、再靠一點點滑動重建：漂移量正比於增量步數。打個比方：像一個人站在斜坡上，每隔一秒鞋底都被重新「放平」一次，每次都會往下滑一小段。補丁讓黏著點的錨點跨增量步保留；滑動過的點把錨點放回摩擦錐上（經典回映），下一步的試探切向力從滑動力開始而不是從零開始。滑動方向與勁度採彈塑性 Coulomb 公式。開關採環境變數，讓原版 4.13 的重啟檔仍可載入。

## 限制（照實說）

- **摩擦問題有路徑相依性。** 同一個摩擦融合器模型跑兩次，融合器滑移量可差到 33 %，GPU 對 CPU、GPU 對 GPU 都一樣：多執行緒稀疏求解器不是位元級可重現的，自動步進器把最後幾位數的差異放大成不同的重試序列。原因在問題本身，不是 GPU 求解器。請用重複執行。綁定接觸模型一致到 0.33 %，無摩擦接觸模型一致到 1e-11。
- **速度數字是單次紀錄**，在共用節點上（AMD EPYC 7742、NVIDIA A100 40 GB），不是正式基準測試。
- **接近摩擦極限的黏著記憶**（0.9 × mu × Fn）：固定步長時 4 個方塊案例有 3 個不收斂；用 FEBio 自動步進器 4 個有 3 個收斂。原版 FEBio 在那裡「收斂」只是因為它讓物體偷偷滑掉。
- **記憶體。** 155 萬方程式的模型超過 40 GB 顯存；混合模式又超過帳號 64 GB 主記憶體上限，所以混合模式沒有成功的大型案例。約 22 萬方程式含摩擦接觸在 40 GB A100 上很從容。
- **顯存被占滿**（其他行程）時 `cudssCreate` 回傳 status 4，執行立即停止。
- **平台。** 只在 Linux x86-64 建置與使用過（Ubuntu 22.04、gcc 11.4、CUDA 12.1 執行環境、cuDSS 0.5.0）。cuDSS 0.8 的 pip wheel 版本能編譯連結，但從未實際執行過。`scripts/build_febio.sh` 已從全新的 clone 完整跑過一次（從 GitHub 下載、套補丁、設定、用 4 個工作完整建置）；這份建置重現了黏著蠕變（stick-creep）表的全部 32 次運算（數值完全相同），外掛也能對它編譯與連結（`validation/results/clean_checkout_build.json`）。這是在開發用的伺服器上做的，還沒有在第二台機器上試過。FEBio 4.13 commit `32ae206`；FEBio `develop` 分支已往前走，移植前先確認問題還在。

## 重現

```bash
export LD_LIBRARY_PATH=$MKLROOT/lib
python validation/stick_creep_test.py --stock /path/stock/febio4 --patched /path/patched/febio4 --n 10,20,40,80 --auto --off
python validation/plot_stick_creep.py stick_creep_runs/stick_creep.json
python validation/plot_evidence.py          # 證據圖，只讀 validation/results/
python docs/make_schematics.py              # 示意圖
python validation/compare_runs.py run_cpu/ run_gpu/ --threshold 1e-4     # 自己的模型跑兩次再比
```

方塊測試在一顆 CPU 核心上幾分鐘，只需要 Python 3（畫圖需要 matplotlib）。隨附結果裡的 `--stock` 二進位是「核心補丁」建置（核心補丁不碰 sliding-elastic 接觸程式碼）；`--off` 用摩擦補丁建置但不設開關，結果與它相同，這就是「預設關閉」的檢查。

## 關鍵字

FEBio, FEBio 4, FEBio GPU, FEBio cuDSS, FEBio plugin, FEBio linear solver, FEBio Pardiso alternative, FEBio convergence,
FEBio line search, FEBio sliding-elastic contact, FEBio friction creep, Coulomb stick-slip finite element, return mapping
friction, GPU sparse direct solver, cuDSS, CUDA finite element, biomechanics finite element, spine finite element,
interbody cage simulation, nonlinear FEM contact convergence.

## 引用

見 [`CITATION.cff`](CITATION.cff)。也請引用 FEBio：Maas SA, Ellis BJ, Ateshian GA, Weiss JA. *FEBio: Finite Elements for Biomechanics.* J Biomech Eng 134(1):011005, 2012.

## 授權

MIT（見 [`LICENSE`](LICENSE)）。補丁修改的是 FEBio 原始碼，其著作權屬 University of Utah、Columbia University 等並採 MIT 授權；本專案與 FEBio 官方無關。cuDSS 與 CUDA 執行環境是 NVIDIA 軟體，依其授權條款，不在此重新散布。


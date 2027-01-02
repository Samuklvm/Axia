<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%BD%93%E5%89%8D-D97757?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**基于 `0-MUL` 算术、SSA 中间表示、形式化溯源与声明式 UI 的认知编程语言——以及 100% 由 Axia 构建的本地优先自主桌面生态 Mako Studio，集成零丢弃编解码器 `Axia-ZL0` 与 `Mako Omni-Evolution G3.5`。**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.5.md"><img src="https://img.shields.io/badge/Release-v0.7.5-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.5"></a>
  <a href="experimentos/EXP-074-axia-zl0-wreath-lifting/resultados/run_01/resultado_exp074_run_01.json"><img src="https://img.shields.io/badge/EXP--074..081-8%2F8%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-074..081 8/8 PASS"></a>
  <a href="experimentos/EXP-061-hyperforge-zerodequant-60x/resultados/run_01/resultado_exp061_run_01.json"><img src="https://img.shields.io/badge/Hyper--Forge-EXP--061..065-22c55e?style=flat-square&labelColor=141413" alt="Hyper-Forge EXP-061..065"></a>
  <img src="https://img.shields.io/badge/Tests-446%20Passed%20%C2%B7%20111%20Files-22c55e?style=flat-square&labelColor=141413" alt="446 Passed">
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Axia%20%E6%9B%B4%E6%96%B0-%E8%AF%AD%E8%A8%80%E4%B8%8E%E5%BC%95%E6%93%8E%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Axia Updates"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Mako%20%E6%9B%B4%E6%96%B0-Mako%20Studio%20%E4%B8%8E%20G3.5%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Mako Updates"></a>
</p>

</div>

## Axia Core · 适用于 Linux 和 Windows 的独立编译器（x64 和 ARM64）

<div align="center">

**Axia Core 0.26.0-dev · 列表、概率与编译器内存**

[EXP-113](experimentos/EXP-113-listas/README.md#axia-zh) · [EXP-114](experimentos/EXP-114-softmax/README.md#axia-zh) · [EXP-115](experimentos/EXP-115-origem/README.md#axia-zh) · [API](axia/matematica/README.md#axia-zh) · [结果](experimentos/EXP-113-listas/conclusao.md) · [Windows x64](axia/bin/windows-x64/axia.exe)

</div>

在单独测试中，含 4,092 个整数的列表扩容时无需复制元素，内存区预留字节数减少 49.74%。两个交错扩容的列表没有节省。Core 还新增了 softmax 和对数指数和计算，并将源文件路径改为每次读取只存一次。

**Axia Core 0.25.0-dev · f64 精确求和与直接尾递归** · [EXP-109](experimentos/EXP-109-soma/README.md#axia-zh) · [EXP-110](experimentos/EXP-110-literais/README.md#axia-zh) · [EXP-111](experimentos/EXP-111-utf16/README.md#axia-zh) · [EXP-112](experimentos/EXP-112-cauda/README.md#axia-zh)

对 `2^53, 1, 1, −2^53` 求和时，即使逐步舍入会丢掉两个 1，新函数仍返回 2。5,155 个测试用例均通过了有理数参考验证。编译器还会为直接尾递归复用栈帧，一次性合并文本片段，并在 Windows 上精确计算 UTF-16 路径缓冲区大小。

**Axia Core 0.24.0-dev · 完整排序与 L1 过滤器预处理** · [EXP-107](experimentos/EXP-107-ordem/README.md#axia-zh) · [EXP-108](experimentos/EXP-108-filtro/README.md#axia-zh)

在四个测试系统上，针对 4,096 行打乱顺序的数据，返回所有 ID 的时间比 0.23 版缩短了 83.65% 至 94.69%。性能取决于输入顺序。三轮报告保留了短列表和接近有序列表上的性能回退。

**Axia Core 0.23.0-dev · 从首批查询开始复用结果** · [EXP-105](experimentos/EXP-105-arranque/README.md#axia-zh) · [EXP-106](experimentos/EXP-106-lotes/README.md#axia-zh)

在四种签名反复出现的 1,024 个不同查询中，每批 64 条时，选择器将搜索次数从 68 次降至 4 次。在 61 组冲突测试中，备用表将每批搜索次数从 55 次降至 17 次，工作区大小不变。两项收益均取决于数据。

**Axia Core 0.22.0-dev · 重复信号何时会误导 L1 选择器** · [EXP-104](experimentos/EXP-104-sonda/README.md#axia-zh)

在 1,024 次查询的碰撞测试中，Axia 避免了构建零命中的映射。四种签名重复时，每批 64 条仍只需搜索 68 次，逐条调用则为 19 次。探测区仍占 64 字节。其他分布仍可能导致代价较高的决策。

**Axia Core 0.21.0-dev · 何时使用 L1 签名** · [EXP-103](experimentos/EXP-103-selecao/README.md#axia-zh)

两组各 1,024 条查询的前 64 条相同。若复用持续，Axia 选择器只做 68 次完整搜索。若复用停止，选择器沿用固定方案，不构建映射。该功能可选。预测错误可能增加耗时，缓存仅在完整键精确匹配后才返回 ID。

**Axia Core 0.20.0-dev · L1 检索的精确签名** · [EXP-102](experimentos/EXP-102-assinaturas/README.md#axia-zh)

在含 1,024 个向量的结构化索引上，Axia 将 32 维缩减为 16 维。1,024 个不同的内部查询只触发了四次搜索。即使逐条调用，十个近邻的顺序也完全一致。收益取决于列的结构及签名的重复程度。 这条路径按需启用。每个新签名仍需一次搜索。准备阶段需要扫描所有不同的向量，开销可能超过复用所节省的时间。

**编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。 [PT ↔ EN](experimentos/EXP-102-assinaturas/conclusao.md#axia-zh)

**Core 0.19.0-dev** 可以逐批判断是否使用 L1 查询缓存。可选的 `CacheL1` 对每批的首尾进行采样。对于大型索引，只有发现重复投影后才计算完整边界。命中率过低时，最多暂停使用缓存三个批次。 [Axia 示例](axia/matematica/README.md#seleção-automática-do-cache-l1) · [EXP-101](experimentos/EXP-101-cache/conclusao.md#axia-zh)

**Core 0.18.0-dev** 可以在不同查询之间复用完全相同的 L1 近邻排序。可选缓存能跨批次保留四组结果。对于五个区域的循环访问，更换淘汰策略后，搜索次数从 1,536 次降至 388 次。 在 Windows 和 Linux 的 x64 环境中，查询恢复原有分布时，带保护机制的缓存比固定方案耗时减少了 59.85% 至 63.18%。缓存完全未命中时，耗时增加了 25.99% 至 28.06%。 每个平台的八份运行报告均保存在 CI 构建产物中。 [Axia 示例](axia/matematica/README.md#busca-l1-por-regiões) · [EXP-100](experimentos/EXP-100-regioes/conclusao.md)

**Core 0.17.0-dev** 能在近邻排序前计算 L1 分块可排除的行数。旧策略再次有效时，系统可以用 16 次试查确认是否恢复。如果证据不足，就执行完整比较。基准测试涵盖 224 批查询，每种方法核对 143,360 个 ID。[Axia 示例](axia/matematica/README.md#retomada-da-busca-por-blocos) · [EXP-099](experimentos/EXP-099-retomada/conclusao.md)

**Core 0.16.0-dev** 的 `FluxoL1` 会根据已完成的查询批次调整搜索策略。查询分布改变时，它可以暂停当前策略、测量其他方案的耗时并重新启用以前的策略。原计划仍可独立使用。实验比较了七种场景，包括固定计划更快的情况。[Axia 示例](axia/matematica/README.md#fluxo-de-busca-l1) · [EXP-098](experimentos/EXP-098-fluxo/conclusao.md)

**Core 0.15.0-dev** 根据历史查询样本、本机计时和预计批次数，在分块、字节过滤和标准搜索之间选择。在本地 Linux x64 上，32 批 Q16 查询的实测总耗时中位数从 4,508.5 微秒降至 2,290 微秒，已计入额外准备时间。查询分布变化时也可能变慢。[Axia 示例](axia/matematica/README.md#plano-de-busca-l1) · [EXP-097](experimentos/EXP-097-plano/conclusao.md)

**Core 0.14.0-dev** 为分散向量的精确 L1 搜索增加了可选的字节过滤器。在分块方法无法排除候选项的 Q16 测试中，过滤器在计算完整距离之前排除了 32,768 个候选项中的 28,578 个（87.21%）。所有 ID 和同距离排序均保持一致。该索引额外使用 16,448 字节，准备时间单独计量。[Axia 示例](axia/matematica/README.md#filtro-de-bytes) · [EXP-096](experimentos/EXP-096-filtro/conclusao.md)

**Core 0.13.0-dev** 可以在近邻排序前整块排除候选向量，每块包含 32 个向量。距离相同的结果仍按原始 ID 排列。在 2,048 行合成数据上，连续排列和交错排列都使 98.44% 的行无需参与排序。Q16 对照组沿用了标准搜索。目录建好后，CI 测得连续排列的查询速度为标准搜索的 3.86～8.73 倍，交错排列为 2.62～5.66 倍。 [Axia 示例](axia/matematica/README.md#busca-por-blocos) · [EXP-095](experimentos/EXP-095-blocos/conclusao.md)

**Core 0.12.0-dev** 即使在查询互不重复时，也能在处理 32 个坐标中的前 16 个后提前结束部分 L1 距离计算。基准测试记录省去的坐标数，并逐个核对返回的 ID。在四个 CI 环境中，64 次不重复查询的批处理耗时比 0.11 减少了 54.34% 至 70.44%。在 x64 上，网格前缀和每次迭代处理四个连续元素。 [EXP-094](experimentos/EXP-094-poda/conclusao.md)

**Core 0.11.0-dev** 在每次 L1 搜索中只压缩一次查询向量，批量查询可复用工作区。基准测试分别计量无重复查询和重复查询的耗时，并逐个对照标量搜索返回的 ID。在四个 CI 环境中，索引构建耗时比 0.10 减少了 50.70% 至 69.92%。当 64 次查询中只有 8 个不同的向量时，批量查询耗时比 0.11 逐次调用减少了 84.93% 至 86.10%。没有重复时，耗时差异不到 1%。 [EXP-093](experimentos/EXP-093-lotes/conclusao.md)

**Core 0.10.0-dev** 加快了水平条带处理策略的选择。基准测试会检查 69 个计时序列，对波动较大的组重复测量一次，并保留全部样本。使用 `--confirmar` 可复测全部 20 组。在四个原生 CI 环境中，与 0.9 相比，64 × 1 水平条带自动处理的耗时中位数降低了 37.10% 至 42.55%，索引就绪后的 L1 查询耗时中位数降低了 14.73% 至 24.31%。 [方法和结果](experimentos/EXP-092-medicoes/conclusao.md)

**Core 0.9.0-dev** 可以选择 L1 搜索策略，并支持在本机校准。在 Windows 和 Linux 的 x64 和 ARM64 平台上，使用两组数据测试时，索引就绪后执行 64 次查询的耗时中位数比 0.8.1 降低了 78.16% 至 87.67%。新版本还支持可逆整数变换和读取外部累计能耗计数器。[测量结果和适用范围](experimentos/EXP-091-adaptativo/conclusao.md) · [Windows x64 基准测试](axia/bin/windows-x64/bancada.exe)

**Core 0.8.1-dev** 在选择 X 方向差分时批量处理矩形边界。在 Linux x64 上，更新四批 64 × 1 的水平条带所需时间的中位数从 73 µs 降至 47 µs，包含方案选择和网格重建。直接累加耗时 79 µs。在 CI 的 Windows x64 上，自动方案的中位数从 114 µs 降至 66 µs，新版在全部 40 轮中都快于直接累加。[测量结果和对照条件](experimentos/EXP-090-faixas/conclusao.md) · [Windows x64 基准测试](axia/bin/windows-x64/bancada.exe)

**Core 0.8.0-dev** 可直接运行[原有的 L1 搜索示例](axia_lang/examples/cortex_indice_l1.ax)，并按原顺序还原所有编码后的行。在 512 行中有 384 个不同向量时，索引占用 57,368 字节。没有重复行时，索引比连续存放的 i32 矩阵更大。[实测结果与限制](experimentos/EXP-089-cortex/conclusao.md) · [Q16 指南](axia/matematica/README.md#córtex-q16-e-busca-l1)

**Core 0.7.0-dev** 可在每次更新矩形区域后计算加权和，并在一次调用中返回完整的读数序列和最终网格。在 Linux x64 上计算 1,025 个读数时，新函数的耗时中位数为 70.5 微秒，手写相同公式则为 107 微秒。如果只需要初始值和最终值，重新扫描网格的耗时与新函数接近。[示例程序](axia/matematica/projecoes.ax) · [实验结果与适用范围](experimentos/EXP-088-projecoes/conclusao.md) · [四个平台的实测数据](experimentos/EXP-088-projecoes/conclusao.md#medições-nativas-no-github)

**Core 0.6.0-dev** 支持原地进行泽塔变换与莫比乌斯反演。批量更新矩形区域时，运行库会计算包括还原网格在内的写入次数，从四种方法中选择一种。[四个平台的实测结果](experimentos/EXP-087-incidencia/conclusao.md) · [示例程序](axia/matematica/incidencia.ax)

按照 [Core 使用指南](axia/README.md)，只需 Axia 和操作系统即可编译控制台程序并重新构建编译器本身。预览版包含初始可执行文件、`.ax` 源码和[性能测试数据](axia/MEDIDAS.md)。Mako Studio、界面、训练和传感器仍使用下文的兼容工具链。

---

## 🚀 v0.7.5 核心亮点 — 29/29 审计清零、Axia `v0.8–v0.9.5`、`Axia-ZL0` 与 `Mako Omni-Evolution G3.5`

> **完整四语发布说明：** [`docs/RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md) · **统一实验运行器：** [`scripts/run_exp074_081.py`](scripts/run_exp074_081.py)

| 模块 | `v0.7.5` 核心交付 | 实测审计结果 |
| :--- | :--- | :--- |
| **Mako Studio 29/29 & 零 Zig** | 14 个预编译原生 DLL + [`.sha256` 清单](axia_native/native_dll_manifest.json)（[`dll_loader.py`](axia_native/dll_loader.py)）；阻断回退 Shell 注入（`A01`）；真无痕零落盘（`C04`）；`proj_axia` 自动初始化与多项目编排（`C02`）；UMA 内存滑块至 `1536 MiB`（`A03`）；移动/平板响应式（`A08`）。 | 嵌入式 Python 无头 Chromium CDP（`has_ziglang=false`）：**`0` `pageerror`**、**`0` HTTP 500**、`13/13` 设置页通过、`390×844`（`94%`）/ `768×1024`（`86%`） |
| **Axia 语言 `v0.8–v0.9.5`** | 葡/英双语语法、完备 `enum`/`match`、精化区间类型、`?`、`@SoA` 64 B、[`Axia-IR` SSA](axia_lang/ir_ssa.py) 与 `@no_mul` 形式化检查、`O(1)` Arena、`f32`/`f64`、[`std.win32`](axia_native/stdlib/win32_sys.c)、`axia build --release` 签名构建与 [`PolyΔ Q24.8`](axia_lang/polydelta_layout.py)。 | [`test_axia_evolution_v08_v095.py`](axia_lang/tests/test_axia_evolution_v08_v095.py) + [`test_axia_native_nexo_and_g2_fix.py`](mako/tests/test_axia_native_nexo_and_g2_fix.py) **100% 通过** · 100 万次迭代零泄漏 |
| **零丢弃 `Axia-ZL0` (`EXP-074..077`)** | C99/AVX2 [`axia_zl0_codec.c`](axia_forge/csrc/axia_zl0_codec.c)（`phi4` 16/16、`ulpack_phi16` 65,536/65,536、`[RWH]_4`、`givens_lift_fwd/inv`、`wavelet53`、`split1 >= 1` 修复）、[`g35_memory_budget.py`](axia_engine/g35_memory_budget.py)、Vega 7 [`shannonic_tans_rwh4_vega7.wgsl`](axia_engine/shaders/shannonic_tans_rwh4_vega7.wgsl) 与 `.axed75`。 | `.s` 中 **`0` MUL/DIV** · **`0` 权重丢弃（`SHA-256` 完全一致）** · `1,511 MiB` 预算含 `207 MiB` 常驻 KDA（`0 B` 交换）· `.axed75` 平均 **`47.64 KiB`**（`MDM-OC diff = 0`） |
| **`Mako Omni-Evolution G3.5` (`EXP-078..081`)** | [`omni_orchestrator_g35.py`](mako_lab/omni_orchestrator_g35.py) 覆盖全部 **10 个认知领域**、`RLCR Brier+Log`、防御型 `CyberGym-E2E`、`ProRubric+ArenaRL`、Top-4 `0-MUL` 路由、`Share` 蒸馏与 `EEVEE` 门控（接入 `/api/lab/omni`）。 | **4/4 PASS (`EXP-078..081`)** · `10/10` 领域晋升 · 原子回滚验证通过 · 峰值 **`112.7 MiB`** |

---

## 🧭 系统架构

```mermaid
flowchart LR
    subgraph LANG["Axia 语言 (.ax · v0.8–v0.9.5)"]
        FE["双语解析 · 两阶段类型检查<br/>enum/match · 溯源 · @no_mul"]
        IR["Axia-IR SSA · 常量折叠 · DCE<br/>O(1) Arena · @SoA 64B · PolyDelta"]
        NAT["C99/AVX2 后端 · std.win32<br/>14 个签名 DLL (.sha256)"]
        FE --> IR --> NAT
    end

    subgraph STUDIO["Mako Studio v0.7.5 · 100% Axia (.ax)"]
        UI["mako_studio.ax · Portal DBSP<br/>零 Zig · 响应式 · 一键更新"]
        CORE["agente_mako.ax · Threads · Duet<br/>Browser HUD · GameSense · Mesh"]
        LAB["Mako Lab G3.5<br/>10 个 .axed75 · Top-4 · EEVEE"]
        UI <--> CORE
        CORE <--> LAB
    end

    subgraph FORGE["Hyper-Forge 与 Axia-ZL0 (零丢弃)"]
        HF["Zero-Dequant AVX2 + Vega 7<br/>Zero-Temp IORING · BitNest"]
        ZL0["Axia-ZL0 0-MUL (SHA-256 精确)<br/>Wreath MDL · [RWH]4 · tANS"]
        HF --> ZL0
    end

    subgraph ENGINE["Mako Overdrive G2 / G3.5 (1,511 MiB)"]
        KDA["69 层 KDA 全常驻内存 (207 MiB)<br/>0 B Swap · Gate-Clamping"]
        VEGA["Vega 7 WGSL 0-MUL<br/>PQ-LUT-16 分块 + Shannonic tANS"]
        IO["4-SSD 条带化 (4.47 GiB/s)<br/>Kimi-K3.1 · MX4 · GGUF"]
        IO --> VEGA --> KDA
    end

    NAT --> STUDIO
    ZL0 --> IO
    CORE <--> KDA
```

---

## ⚡ 快速开始

```powershell
pip install -e ".[desktop]"
mako app
axia build examples/nexo_sensor_daemon.ax --release
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>
python scripts/run_exp074_081.py
python scripts/run_all_tests.py
```

---

## 📊 科学审计与版本历史

- **`v0.7.5`**（[`RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md)）：29/29 UI 审计修复（零 Zig 14 DLL、CDP 0 报错）、Axia `v0.8–v0.9.5`、`Axia-ZL0`（`EXP-074..077`，原始分片诚实实测 `4.2981 bpw` / 对齐 `R5` `0.3469 bpw`、`1,511 MiB`）与 `Mako Omni-Evolution G3.5`（`EXP-078..081`）。完整测试套件：**111 个文件、446 通过、0 失败**。
- **`v0.7.4`**（[`RELEASE_NOTES_v0.7.4.md`](docs/RELEASE_NOTES_v0.7.4.md)）：界面内一键自动更新、100% `mako/` 统一、`Hyper-Forge`（`EXP-061..065`）与 `Overdrive G2`（`EXP-052`）。
- **`v0.7.3`**（[`RELEASE_NOTES_v0.7.3.md`](docs/RELEASE_NOTES_v0.7.3.md)）、**`v0.7.2`**（[`RELEASE_NOTES_v0.7.2.md`](docs/RELEASE_NOTES_v0.7.2.md)）、**`v0.7.1`**（[`RELEASE_NOTES_v0.7.1.md`](docs/RELEASE_NOTES_v0.7.1.md)，`EXP-039` 3/3）、**`v0.7.0`**（[`RELEASE_NOTES_v0.7.0.md`](docs/RELEASE_NOTES_v0.7.0.md)，`EXP-038` 3/3）。
- **`v0.6.7`**（[`RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md)，`EXP-037` 3/3）、**`v0.6.6`**（[`RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md)，`EXP-036` 3/3）、**`v0.6.5`**（[`RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md)，`EXP-035` 8/8）、**`v0.6.4`**（[`RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md)）、**`v0.6.3`**（[`RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md)）、**`v0.6.2`**（[`RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md)）。

> 全部原始实验数据与历史 `EXP-001..065/resultados/`（`SHA-256` 完好无损）位于 [`experimentos/`](experimentos/README.md)。

---

## 🧱 障碍 —— 控制与验证

[`axia_barriers/`](axia_barriers/README.md#axia-zh) 管理 `Barreiras pra quebrar.txt` 的全部 **5,663** 项（`B-0001`…`B-5663`）。只有 `audit_barrier.py` 运行并通过全部 **7 层**且原始证据保存在磁盘后，条目才会变为 `VERIFIED`（L1 规格、L2 符号 SymPy/Z3、L3 100 位 mpmath + 区间、L4 对抗 ≥1000 个固定种子用例、L5 真实 Axia 实现、L6 基准、L7 全局回归）。

| 障碍 | 状态 | 证明 |
| :--- | :--- | :--- |
| `B-0001` — 兰道尔原理 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0001/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0001/REPORT.md#axia-zh) |
| `B-0002` — 热力学第二定律（物理熵） | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0002/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0002/REPORT.md#axia-zh) |
| `B-0003` — 库米极限（能效 × 兰道尔） | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0003/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0003/REPORT.md#axia-zh) |
| `B-0004` — 热屏障（暗硅） | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0004/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0004/REPORT.md#axia-zh) |
| `B-0005` — 香农熵 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0005/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0005/REPORT.md#axia-zh) |
| `B-0006` — 香农-哈特利定理 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0006/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0006/REPORT.md#axia-zh) |
| `B-0007` — 冯·诺依曼熵 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0007/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0007/REPORT.md#axia-zh) |
| `B-0008` — Holevo 界 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0008/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0008/REPORT.md#axia-zh) |
| `B-0009` — Bremermann 极限 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0009/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0009/REPORT.md#axia-zh) |
| 其余 | `PENDING`（5,654） | — |

- **进度：** `9 / 5,663`（0.1589%）。旧目录的历史证据（`modelo`/`parcial`/`piloto`）不计为 `VERIFIED`。
- **Axia 机制（B-0001）：** `@reversivel(4)` 在编译期证明可逆擦除 `(x,m) → (m, x⊕m)` 是双射；没有记忆的擦除会因碰撞被拒绝。[`axia/testes/landauer.ax`](axia/testes/landauer.ax) 已加入 Core 测试套件。
- **B 类基准**（依赖实际耗时/硬件）在电脑繁忙时进入 [`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) 队列；A 类（精确计数器）始终运行。

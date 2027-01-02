<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-ACTIVE-D97757?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**A `0-MUL` cognitive programming language with typed SSA IR, formal provenance, and declarative UI — and Mako Studio, its local-first autonomous desktop ecosystem written 100% in Axia with the zero-discard `Axia-ZL0` codec and `Mako Omni-Evolution G3.5`.**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.5.md"><img src="https://img.shields.io/badge/Release-v0.7.5-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.5"></a>
  <a href="experimentos/EXP-074-axia-zl0-wreath-lifting/resultados/run_01/resultado_exp074_run_01.json"><img src="https://img.shields.io/badge/EXP--074..081-8%2F8%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-074..081 8/8 PASS"></a>
  <a href="experimentos/EXP-061-hyperforge-zerodequant-60x/resultados/run_01/resultado_exp061_run_01.json"><img src="https://img.shields.io/badge/Hyper--Forge-EXP--061..065-22c55e?style=flat-square&labelColor=141413" alt="Hyper-Forge EXP-061..065"></a>
  <img src="https://img.shields.io/badge/Tests-446%20Passed%20%C2%B7%20111%20Files-22c55e?style=flat-square&labelColor=141413" alt="446 Passed">
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
  <img src="https://img.shields.io/badge/RAM%20G3.5-1%2C511%20MiB%20UMA-6CB8C6?style=flat-square&labelColor=141413" alt="RAM 1,511 MiB UMA">
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Axia%20Updates-Language%2C%20IR%20SSA%20%26%20ZL0%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Axia Updates"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Mako%20Updates-Mako%20Studio%20%26%20G3.5%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Mako Updates"></a>
</p>

</div>

## Axia Core · standalone compiler for Linux and Windows on x64 and ARM64

<div align="center">

**Axia Core 0.26.0-dev · Lists, probabilities and compiler memory**

[EXP-113](experimentos/EXP-113-listas/README.md#axia-en) · [EXP-114](experimentos/EXP-114-softmax/README.md#axia-en) · [EXP-115](experimentos/EXP-115-origem/README.md#axia-en) · [API](axia/matematica/README.md#axia-en) · [Results](experimentos/EXP-113-listas/conclusao.md) · [Windows x64](axia/bin/windows-x64/axia.exe)

</div>

A list of 4,092 integers grew without copying its elements in the isolated test and used 49.74% fewer arena bytes. Two interleaved lists saw no improvement. The Core also adds softmax and log-sum-exp and stores the source path once per file read.

**Axia Core 0.25.0-dev · Exact f64 sums and direct tail recursion** · [EXP-109](experimentos/EXP-109-soma/README.md#axia-en) · [EXP-110](experimentos/EXP-110-literais/README.md#axia-en) · [EXP-111](experimentos/EXP-111-utf16/README.md#axia-en) · [EXP-112](experimentos/EXP-112-cauda/README.md#axia-en)

The new sum of `2^53, 1, 1, −2^53` returns 2 even when intermediate rounding would lose both units. It passed 5,155 tests against rational arithmetic. The compiler also reuses the stack frame for direct tail recursion, joins strings in a single final copy and sizes UTF-16 path buffers precisely on Windows.

**Axia Core 0.24.0-dev · Full ranking and L1 filter preparation** · [EXP-107](experimentos/EXP-107-ordem/README.md#axia-en) · [EXP-108](experimentos/EXP-108-filtro/README.md#axia-en)

With 4,096 permuted rows, returning every ID took 83.65% to 94.69% less time than in 0.23 across the four systems. Input order matters. The three runs include regressions on short and nearly sorted lists.

**Axia Core 0.23.0-dev · Reusing results from the first batch** · [EXP-105](experimentos/EXP-105-arranque/README.md#axia-en) · [EXP-106](experimentos/EXP-106-lotes/README.md#axia-en)

For 1,024 distinct queries with four recurring signatures, the selector cut searches from 68 to 4 in batches of 64. In 61 collision cases, a secondary table cut searches from 55 to 17 per batch using the same workspace. Both reductions depend on the data.

**Axia Core 0.22.0-dev · When repetition misleads the L1 selector** · [EXP-104](experimentos/EXP-104-sonda/README.md#axia-en)

Across 1,024 queries in the collision test, Axia skipped a map that would have produced zero hits. With four recurring signatures it retained 68 searches in batches of 64 and 19 in single calls. The probe still uses 64 bytes. Other distributions can still trigger costly decisions.

**Axia Core 0.21.0-dev · When to use L1 signatures** · [EXP-103](experimentos/EXP-103-selecao/README.md#axia-en)

Two streams of 1,024 queries share their first 64 inputs. When reuse continues, the Axia selector performs 68 full searches. When it ends, the selector keeps the fixed plan and skips the map. This is opt-in. A bad forecast can cost time. The cache only returns IDs after checking the exact key.

**Axia Core 0.20.0-dev · Exact signatures for L1 search** · [EXP-102](experimentos/EXP-102-assinaturas/README.md#axia-en)

On a structured index of 1,024 vectors, Axia reduced 32 coordinates to 16 and answered 1,024 distinct interior queries with four searches. All ten neighbors stayed in order, even across single calls. The benefit depends on the columns and on repeated signatures. This path is opt-in. Every new signature still needs a search. Scanning the distinct vectors during setup can cost more than reuse saves.

**Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list. [PT ↔ EN](experimentos/EXP-102-assinaturas/conclusao.md#axia-en)

**Core 0.19.0-dev** can decide when to reuse L1 answers. The optional `CacheL1` samples both ends of each batch and defers scanning large indexes for exact bounds until it sees repeated projections. If too few answers survive until reuse, it skips the cache for up to three batches. [Axia example](axia/matematica/README.md#seleção-automática-do-cache-l1) · [EXP-101](experimentos/EXP-101-cache/conclusao.md#axia-en)

**Core 0.18.0-dev** can reuse an exact L1 ranking across distinct queries. An optional four-entry cache keeps answers across batches. Changing its eviction policy cut searches from 1,536 to 388 in a five-region cycle. On Windows and Linux x64, the protected cache cut elapsed time by 59.85% to 63.18% against the fixed plan in the return scenario. With no hits, it added 25.99% to 28.06% on those two systems. CI artifacts include all eight process reports for each platform. [Axia example](axia/matematica/README.md#busca-l1-por-regiões) · [EXP-100](experimentos/EXP-100-regioes/conclusao.md)

**Core 0.17.0-dev** can count rows excluded by L1 blocks before ranking any neighbors. When a strategy becomes useful again, the stream can confirm it with 16 trial searches. Ambiguous results trigger the full comparison. The benchmark now checks 143,360 IDs per method across 224 batches. [Axia example](axia/matematica/README.md#retomada-da-busca-por-blocos) · [EXP-099](experimentos/EXP-099-retomada/conclusao.md)

**Core 0.16.0-dev** learns from completed query batches. When the workload changes, `FluxoL1` can suspend a search strategy, time an alternative and resume a previous strategy. The original plan stays available. Seven scenarios measure where adaptation helps and where the fixed plan wins. [Axia example](axia/matematica/README.md#fluxo-de-busca-l1) · [EXP-098](experimentos/EXP-098-fluxo/conclusao.md)

**Core 0.15.0-dev** chooses an exact neighbor search using an earlier query sample, local timing and the expected batch count. It can select blocks, the byte filter or the standard search. Across 32 Q16 batches on local Linux x64, median cycle time fell from 4,508.5 to 2,290 µs including extra setup. A distribution shift can erase the gain. [Axia example](axia/matematica/README.md#plano-de-busca-l1) · [EXP-097](experimentos/EXP-097-plano/conclusao.md)

**Core 0.14.0-dev** adds an optional byte filter for exact L1 search on scattered vectors. On the Q16 workload where blocks skipped no rows, it rejected 28,578 of 32,768 candidates (87.21%) before full distance evaluation. All IDs and ties were preserved. This index used 16,448 extra bytes. Preparation time is reported separately. [Axia example](axia/matematica/README.md#filtro-de-bytes) · [EXP-096](experimentos/EXP-096-filtro/conclusao.md)

**Core 0.13.0-dev** can exclude entire blocks of 32 vectors before ranking neighbors. Ties preserve the original ID order. On two synthetic workloads with 2,048 rows, the filter excluded 98.44% of rows from ranking in both contiguous and interleaved layouts. The Q16 control kept the standard search. With the directory prepared, CI measured 3.86–8.73× speedups for grouped rows and 2.62–5.66× for interleaved rows. [Axia example](axia/matematica/README.md#busca-por-blocos) · [EXP-095](experimentos/EXP-095-blocos/conclusao.md)

**Core 0.12.0-dev** can stop evaluating an L1 distance after 16 of 32 coordinates, even for unique queries. The benchmark counts skipped coordinates and checks every ID. Across four CI runners, the 64-query batch without repeats took 54.34–70.44% less time than in 0.11. The x64 grid code now processes four consecutive prefix sums per iteration. [EXP-094](experimentos/EXP-094-poda/conclusao.md)

**Core 0.11.0-dev** packs L1 queries once per search and adds reusable batch buffers. The benchmark checks every ID against a scalar search and measures both unique and repeated queries. Across four CI runners, index preparation took 50.70–69.92% less time than in 0.10. With eight distinct queries in a batch of 64, elapsed time fell by 84.93–86.10% compared with individual calls in 0.11. With no repeats, the difference stayed below 1%. [EXP-093](experimentos/EXP-093-lotes/conclusao.md)

**Core 0.10.0-dev** speeds up plan selection for horizontal strips. The benchmark checks 69 timing series, repeats noisy groups once and keeps every sample. Use `--confirmar` to repeat all 20 groups. Across four native CI platforms, median time fell by 37.10–42.55% for automatic 64 × 1 strips and 14.73–24.31% for indexed L1 queries compared with 0.9. [Method and results](experimentos/EXP-092-medicoes/conclusao.md)

**Core 0.9.0-dev** selects an L1 search strategy and offers optional calibration on the local machine. Across the two datasets on Windows and Linux (x64 and ARM64), median time for 64 queries with the index ready fell by 78.16% to 87.67% compared with 0.8.1. The Core adds reversible integer transforms and accepts an external energy counter. [Measurements and limits](experimentos/EXP-091-adaptativo/conclusao.md) · [Windows x64 benchmark](axia/bin/windows-x64/bancada.exe)

**Core 0.8.1-dev** processes rectangle boundaries in a single pass when the grid planner selects X differences. On Linux x64, four batches of 64 × 1 strips took a median of 47 µs, down from 73 µs, including plan selection and reconstruction. Direct updates took 79 µs. On Windows x64 in CI, the automatic method went from 114 to 66 µs and beat direct updates in all 40 rounds of the new version. [Measurements and controls](experimentos/EXP-090-faixas/conclusao.md) · [Windows x64 benchmark](axia/bin/windows-x64/bancada.exe)

**Core 0.8.0-dev** runs the [original L1 search example](axia_lang/examples/cortex_indice_l1.ax) unchanged. Its index reconstructs every encoded row in order. It took 57,368 bytes for 512 rows with 384 distinct vectors. Without duplicates it used more space than a contiguous i32 matrix. [Measurements and limits](experimentos/EXP-089-cortex/conclusao.md) · [Q16 guide](axia/matematica/README.md#córtex-q16-e-busca-l1)

**Core 0.7.0-dev** computes a weighted sum after each rectangle update and returns the final grid in the same call. For 1,025 readings on Linux x64, the median was 70.5 µs with the new function and 107 µs with the same formula written by hand. For just the initial and final readings, rescanning was competitive. [Example](axia/matematica/projecoes.ax) · [Experiment and limitations](experimentos/EXP-088-projecoes/conclusao.md) · [Measurements on all four platforms](experimentos/EXP-088-projecoes/conclusao.md#medições-nativas-no-github)

**Core 0.6.0-dev** adds in-place zeta and Möbius transforms. For a batch of rectangle additions, the runtime selects one of four methods by counting grid writes, including reconstruction. [EXP-087](experimentos/EXP-087-incidencia/README.md) compares the methods. [Native results](experimentos/EXP-087-incidencia/conclusao.md) cover all four targets, from individual points to 64 × 48 blocks. [Try the example](axia/matematica/incidencia.ax).

[Start with Core](axia/README.md) to compile console programs and rebuild the compiler itself using only Axia and the operating system. This preview includes native seeds, `.ax` sources and [benchmark data](axia/MEDIDAS.md). Mako Studio, the UI, training and sensors still use the compatibility toolchain below.

---

## 🚀 Spotlight — v0.7.5: 29/29 UI Audit Resolved, Axia `v0.8–v0.9.5`, `Axia-ZL0` & `Mako Omni-Evolution G3.5`

> **Full 4-language release notes:** [`docs/RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md) · **Unified scientific runner:** [`scripts/run_exp074_081.py`](scripts/run_exp074_081.py)

| Track | Key Deliverables (`v0.7.5`) | Real Measured Evidence |
| :--- | :--- | :--- |
| **Mako Studio 29/29 & Zero-Zig** | 14 precompiled native DLLs + [`.sha256` manifest](axia_native/native_dll_manifest.json) ([`dll_loader.py`](axia_native/dll_loader.py)); fallback shell-injection blocked (`A01`); true zero-disk Incognito (`C04`); `proj_axia` auto-seed + multi-project Orchestrator (`C02`); UMA RAM slider up to `1536 MiB` (`A03`); mobile/tablet responsiveness (`A08`). | Headless Chromium CDP on embedded Python (`has_ziglang=false`): **`0` `pageerror`**, **`0` HTTP 500**, `13/13` Settings sections OK, `390×844` (`94%` composer), `768×1024` (`86%`) |
| **Axia Language `v0.8–v0.9.5`** | 1-to-1 PT-BR ↔ EN syntax, exhaustive `enum`/`match`, refined range types, `?`, `@SoA` 64 B, typed [`Axia-IR` SSA](axia_lang/ir_ssa.py) with formal pre-C99 `@no_mul` check, `O(1)` Arenas, `f32`/`f64`, [`std.win32`](axia_native/stdlib/win32_sys.c) + [`nexo_sensor_daemon.ax`](examples/nexo_sensor_daemon.ax), stamped `axia build --release`, and [`PolyΔ Q24.8`](axia_lang/polydelta_layout.py). | [`test_axia_evolution_v08_v095.py`](axia_lang/tests/test_axia_evolution_v08_v095.py) + [`test_axia_native_nexo_and_g2_fix.py`](mako/tests/test_axia_native_nexo_and_g2_fix.py) **100% PASS** · zero leak across 1M iterations |
| **Zero-Discard `Axia-ZL0` (`EXP-074..077`)** | C99/AVX2 [`axia_zl0_codec.c`](axia_forge/csrc/axia_zl0_codec.c) (`phi4` 16/16, `ulpack_phi16` 65,536/65,536, `[RWH]_4`, `givens_lift_fwd/inv`, `wavelet53`, `split1 >= 1` fix), [`g35_memory_budget.py`](axia_engine/g35_memory_budget.py), Vega 7 [`shannonic_tans_rwh4_vega7.wgsl`](axia_engine/shaders/shannonic_tans_rwh4_vega7.wgsl), and `.axed75` cartridges. | **`0` MUL/DIV** in `.s` · **`0` discarded weights (`SHA-256` exact)** · `1,511 MiB` RAM with `207 MiB` resident KDA (`0 B` swap) · `.axed75` **`47.64 KiB`** mean (`MDM-OC diff = 0`) |
| **`Mako Omni-Evolution G3.5` (`EXP-078..081`)** | [`omni_orchestrator_g35.py`](mako_lab/omni_orchestrator_g35.py) across **all 10 cognitive domains** (`01_code_prod`..`10_long_context_1m`), `RLCR Brier+Log`, defensive `CyberGym-E2E`, `ProRubric+ArenaRL`, Top-4 `0-MUL` router, `Share` distillation, and `EEVEE` gate wired to `/api/lab/omni`. | **4/4 PASS (`EXP-078..081`)** · `10/10` domains promoted · atomic rollback verified · **`112.7 MiB`** peak RSS |

---

## 🧭 Architecture

```mermaid
flowchart LR
    subgraph LANG["Axia Language (.ax · v0.8–v0.9.5)"]
        FE["PT/EN Parser · 2-Pass Typechecker<br/>enum/match · Provenance · @no_mul"]
        IR["Axia-IR SSA · Const Fold · DCE<br/>O(1) Arenas · @SoA 64B · PolyDelta Q24.8"]
        NAT["C99/AVX2 Emitter · std.win32<br/>14 Stamped DLLs (.sha256)"]
        FE --> IR --> NAT
    end

    subgraph STUDIO["Mako Studio v0.7.5 · 100% Axia (.ax)"]
        UI["mako_studio.ax · Portal DBSP<br/>Zero-Zig · Responsive · 1-Click Update"]
        CORE["agente_mako.ax · Threads · Duet<br/>Browser HUD · GameSense · Mesh"]
        LAB["Mako Lab Omni-Evolution G3.5<br/>10 .axed75 Cartridges · Top-4 · EEVEE"]
        UI <--> CORE
        CORE <--> LAB
    end

    subgraph FORGE["Hyper-Forge & Axia-ZL0 (Zero-Discard)"]
        HF["Zero-Dequant AVX2 + Vega 7<br/>Zero-Temp IORING · BitNest Tri-Plane"]
        ZL0["Axia-ZL0 0-MUL (Exact SHA-256)<br/>Wreath MDL · [RWH]4 · Givens · tANS"]
        HF --> ZL0
    end

    subgraph ENGINE["Mako Overdrive G2 / G3.5 (1,511 MiB UMA)"]
        KDA["69 Resident KDA Layers (207 MiB)<br/>0 B Swap · Gate-Clamping tau=4096"]
        VEGA["Vega 7 WGSL 0-MUL<br/>Tiled PQ-LUT-16 + Shannonic tANS"]
        IO["4-SSD Striping (4.47 GiB/s)<br/>Kimi-K3.1 · MX4 · GGUF"]
        IO --> VEGA --> KDA
    end

    NAT --> STUDIO
    ZL0 --> IO
    CORE <--> KDA
```

---

## ⚡ Quickstart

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

## 📊 Audited Scoreboard & Release History

- **`v0.7.5`** ([`RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md)): 29/29 Studio audit fixes (Zero-Zig 14 stamped DLLs, CDP verified), Axia `v0.8–v0.9.5` SSA IR, `Axia-ZL0` zero-discard (`EXP-074..077`: `0` MUL, `1,511 MiB` with `207 MiB` resident KDA, honest raw `4.2981 bpw` vs. aligned `R5` `0.3469 bpw`, `.axed75` `47.64 KiB`), and `Mako Omni-Evolution G3.5` (`EXP-078..081`: 10 domains + EEVEE). Full suite: **446 passed, 0 failed across 111 files**.
- **`v0.7.4`** ([`RELEASE_NOTES_v0.7.4.md`](docs/RELEASE_NOTES_v0.7.4.md)): 1-click in-app auto-updater (`SHA-256`), 100% `mako/` unification, `Axia Hyper-Forge` (`EXP-061..065`) & `Mako Overdrive G2` (`EXP-052`).
- **`v0.7.3`** ([`RELEASE_NOTES_v0.7.3.md`](docs/RELEASE_NOTES_v0.7.3.md)), **`v0.7.2`** ([`RELEASE_NOTES_v0.7.2.md`](docs/RELEASE_NOTES_v0.7.2.md)), **`v0.7.1`** ([`RELEASE_NOTES_v0.7.1.md`](docs/RELEASE_NOTES_v0.7.1.md), `EXP-039` 3/3), **`v0.7.0`** ([`RELEASE_NOTES_v0.7.0.md`](docs/RELEASE_NOTES_v0.7.0.md), `EXP-038` 3/3).
- **`v0.6.7`** ([`RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md), `EXP-037` 3/3), **`v0.6.6`** ([`RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md), `EXP-036` 3/3), **`v0.6.5`** ([`RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md), `EXP-035` 8/8), **`v0.6.4`** ([`RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md), `EXP-034`), **`v0.6.3`** ([`RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md), `EXP-032`/`EXP-033`), **`v0.6.2`** ([`RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md)).

> All raw artifacts and historical `EXP-001..065/resultados/` (SHA-256 verified intact) live under [`experimentos/`](experimentos/README.md).

---

## 🧱 Barriers — Control & Verification

[`axia_barriers/`](axia_barriers/README.md#axia-en) tracks all **5,663** items of `Barreiras pra quebrar.txt` (`B-0001`…`B-5663`). An item only becomes `VERIFIED` after `audit_barrier.py` runs and approves all **7 layers** with raw evidence on disk (L1 spec, L2 symbolic SymPy/Z3, L3 100-digit mpmath + interval, L4 adversarial ≥1000 seeded cases, L5 real Axia implementation, L6 benchmark, L7 global regression).

| Barrier | Status | Proof |
| :--- | :--- | :--- |
| `B-0001` — Landauer's principle | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0001/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0001/REPORT.md#axia-en) |
| `B-0002` — Second Law of Thermodynamics (Physical Entropy) | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0002/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0002/REPORT.md#axia-en) |
| `B-0003` — Koomey's Limit (energy efficiency × Landauer) | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0003/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0003/REPORT.md#axia-en) |
| `B-0004` — Thermal Barrier (Dark Silicon) | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0004/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0004/REPORT.md#axia-en) |
| `B-0005` — Shannon Entropy | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0005/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0005/REPORT.md#axia-en) |
| `B-0006` — Shannon-Hartley Theorem | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0006/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0006/REPORT.md#axia-en) |
| `B-0007` — Von Neumann Entropy | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0007/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0007/REPORT.md#axia-en) |
| `B-0008` — Holevo Bound | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0008/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0008/REPORT.md#axia-en) |
| `B-0009` — Bremermann's Limit | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0009/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0009/REPORT.md#axia-en) |
| Remaining | `PENDING` (5,654) | — |

- **Progress:** `9 / 5,663` (0.1589%). Legacy catalog evidence (`modelo`/`parcial`/`piloto`) does not count as `VERIFIED`.
- **Axia mechanism (B-0001):** `@reversivel(4)` proves at compile time that the reversible erasure `(x,m) → (m, x⊕m)` is a bijection; erasure without memory is rejected with a collision. [`axia/testes/landauer.ax`](axia/testes/landauer.ax) is in the Core test suite.
- **Type B benchmarks** (wall-clock/hardware sensitive) are queued in [`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) when the PC is busy; Type A (exact counters) always runs.

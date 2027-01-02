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

[`axia_barriers/`](axia_barriers/README.md#axia-en) tracks the **811** items of `Barreiras_Axia_Filtradas.txt` (`B-0001`…`B-0811`) across 8 sections and 7 priorities (P1 Sections 1–2 → P2 Section 5 → P3 Section 6 → P4 Section 3 → P5 Section 4 → P6 Section 8 → P7 Section 7). An item only becomes `VERIFIED_BROKEN`, `VERIFIED_PARADIGM_SHIFT` or `VERIFIED_FRONTIER_LIMIT` after `audit_barrier.py` runs and approves all **7 layers** with raw evidence on disk (L1 spec, L2 symbolic SymPy/Z3, L3 100-digit mpmath + interval + dual path, L4 adversarial ≥1,000 seeded cases, L5 real Axia core implementation, L6 Type A/B benchmark, L7 global regression). Official rules in [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md) and [`AGENTS.md`](AGENTS.md).

| Barrier | Status | Proof |
| :--- | :--- | :--- |
| `B-0001` — Limite de Koomey | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0001/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0001/REPORT.md#axia-en) |
| `B-0002` — Barreira Térmica (Dark Silicon) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0002/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0002/REPORT.md#axia-en) |
| `B-0003` — Limite de Bremermann (enunciado clássico vs Margolus-Levitin) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0003/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0003/REPORT.md#axia-en) |
| `B-0004` — Gargalo de Von Neumann (Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0004/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0004/REPORT.md#axia-en) |
| `B-0005` — Lei de Amdahl | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0005/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0005/REPORT.md#axia-en) |
| `B-0006` — Lei de Gustafson | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0006/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0006/REPORT.md#axia-en) |
| `B-0007` — Lei de Amdahl Estendida para Sistemas Assimétricos / Heterogêneos (Hill-Marty) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0007/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0007/REPORT.md#axia-en) |
| `B-0008` — Lei de Amdahl Térmica (Esmaeilzadeh et al.) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0008/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0008/REPORT.md#axia-en) |
| `B-0009` — Fim da Escala de Dennard | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0009/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0009/REPORT.md#axia-en) |
| `B-0010` — Aritmética de Ponto Flutuante (Padrão IEEE 754) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0010/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0010/REPORT.md#axia-en) |
| `B-0011` — Teoria do Caos e Sensibilidade às Condições Iniciais (amplificação por erro de ponto flutuante) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0011/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0011/REPORT.md#axia-en) |
| `B-0012` — Fadiga de Escrita (Write Endurance) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0012/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0012/REPORT.md#axia-en) |
| `B-0013` — Rowhammer (Interferência Eletromagnética em DRAM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0013/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0013/REPORT.md#axia-en) |
| `B-0014` — Escassez de Dados Humanos de Alta Qualidade (Data Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0014/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0014/REPORT.md#axia-en) |
| `B-0015` — Limite de Potência e Rede Elétrica (Power Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0015/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0015/REPORT.md#axia-en) |
| `B-0016` — Barreira de Intensidade Aritmética em Batch-Size 1 (Inferência Local Limitada por Banda) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0016/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0016/REPORT.md#axia-en) |
| `B-0017` — Teto de Largura de Banda Single-Channel vs Dual-Channel DRAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0017/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0017/REPORT.md#axia-en) |
| `B-0018` — Contenção do Controlador de Memória Integrado em APUs (IMC Arbitration Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0018/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0018/REPORT.md#axia-en) |
| `B-0019` — Sobrecarga de Alocação e Paginação GTT / Carve-Out em Memória Compartilhada CPU-iGPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0019/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0019/REPORT.md#axia-en) |
| `B-0020` — Orçamento Térmico e de Potência Compartilhado CPU-iGPU no Mesmo Die (Shared Package Power Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0020/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0020/REPORT.md#axia-en) |
| `B-0021` — Gargalo de Barramento Chipset-CPU (DMI / FCH Link Saturation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0021/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0021/REPORT.md#axia-en) |
| `B-0022` — Estrangulamento por Largura de Faixas PCIe x4 / x8 em Placas de Entrada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0022/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0022/REPORT.md#axia-en) |
| `B-0023` — Parede de Velocidade e Fila Única de SSDs SATA III (Limite AHCI ~550 MB/s / QD32) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0023/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0023/REPORT.md#axia-en) |
| `B-0024` — Penhasco de Desempenho Pós-Cache pSLC em SSDs TLC / QLC Econômicos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0024/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0024/REPORT.md#axia-en) |
| `B-0025` — Thrashing de Tabela L2P em SSDs DRAM-Less sob Leitura Aleatória de Pesos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0025/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0025/REPORT.md#axia-en) |
| `B-0026` — Penhasco de Capacidade de Cache L3 Reduzido em APUs e CPUs de Entrada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0026/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0026/REPORT.md#axia-en) |
| `B-0027` — Imposto de Emulação em Software de AVX-512 / AMX / VNNI / BF16 / FP8 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0027/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0027/REPORT.md#axia-en) |
| `B-0028` — Teto FMA Escalar/Vetorial na Ausência de Tensor / Matrix Cores Dedicados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0028/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0028/REPORT.md#axia-en) |
| `B-0029` — Gargalo de Largura de Barramento de Memória Estreito (64-bit / 128-bit Bus Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0029/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0029/REPORT.md#axia-en) |
| `B-0030` — Penhasco de Latência de Swap em Disco (Major Page Fault Storm / Swap Thrashing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0030/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0030/REPORT.md#axia-en) |
| `B-0031` — Desgaste Prematuro de TBW em SSDs sob Offloading e Swapping Contínuo de IA | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0031/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0031/REPORT.md#axia-en) |
| `B-0032` — Starvation de CPU por Compressão de Memória em Hardware Fraco (zRAM CPU Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0032/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0032/REPORT.md#axia-en) |
| `B-0033` — Expulsão de Page Cache do SO por Streaming de Arquivos Maiores que a RAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0033/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0033/REPORT.md#axia-en) |
| `B-0034` — Amplificação de Leitura de Setor 4 KiB em Acessos Esparsos a Pesos Out-of-Core | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0034/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0034/REPORT.md#axia-en) |
| `B-0035` — Penhasco de Troca de Especialistas em MoE Out-of-Core (Expert Thrashing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0035/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0035/REPORT.md#axia-en) |
| `B-0036` — Lei de Zipf no Carregamento de Especialistas MoE (Long-Tail Disk I/O Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0036/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0036/REPORT.md#axia-en) |
| `B-0037` — Latência de Carregamento a Frio de Modelos Multi-Gigabyte do Disco (Cold Load Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0037/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0037/REPORT.md#axia-en) |
| `B-0038` — Overhead de Duplo Buffering na RAM em Prefetch Assíncrono de Camadas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0038/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0038/REPORT.md#axia-en) |
| `B-0039` — Saturação de CPU de Baixo IPC na Descompressão em Tempo Real (Zstd / LZ4 / Oodle Decode Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0039/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0039/REPORT.md#axia-en) |
| `B-0040` — Dependência Serial de Fluxo de Bits em Decodificação Huffman / ANS sob SIMD | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0040/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0040/REPORT.md#axia-en) |
| `B-0041` — Gargalo de Instruções Gather em Lookup Tables para Aritmética 0-MUL / Quantização Vetorial | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0041/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0041/REPORT.md#axia-en) |
| `B-0042` — Thrashing de Cache L1D por Tabelas de Busca (LUT Footprint Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0042/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0042/REPORT.md#axia-en) |
| `B-0043` — Imposto de Desempacotamento de Bits Sub-Byte (Sub-Byte Bit-Unpacking Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0043/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0043/REPORT.md#axia-en) |
| `B-0044` — Sobrecarga de Desquantização Dinâmica em Tempo de Execução (Dequantization Compute Tax) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0044/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0044/REPORT.md#axia-en) |
| `B-0045` — Tradeoff Tamanho de Grupo vs Overhead de Metadados de Escala em Quantização Sub-4-Bit | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0045/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0045/REPORT.md#axia-en) |
| `B-0046` — Parede de Precisão do Acumulador em GEMV/GEMM de Baixíssima Precisão (INT2 / INT4) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0046/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0046/REPORT.md#axia-en) |
| `B-0047` — Degradação de Emulação de Ray Tracing em Software Sem RT Cores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0047/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0047/REPORT.md#axia-en) |
| `B-0048` — Imposto de Tradução de APIs Gráficas (DXVK / VKD3D / MoltenVK / ANGLE Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0048/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0048/REPORT.md#axia-en) |
| `B-0049` — Overhead de Tradução Binária de ISA (x86-para-ARM / Rosetta / Box64 / QEMU Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0049/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0049/REPORT.md#axia-en) |
| `B-0050` — Overhead de Virtualização e Tradução OpenGL-Vulkan em Emuladores Android no Desktop | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0050/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0050/REPORT.md#axia-en) |
| `B-0051` — Bloat Multi-Processo de Aplicativos Electron / Chromium / WebView | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0051/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0051/REPORT.md#axia-en) |
| `B-0052` — Serialização na Thread Principal de UI e Motores de Jogos (Main-Thread Bottleneck) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0052/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0052/REPORT.md#axia-en) |
| `B-0053` — Penalidade de Memória de Segurança Baseada em Virtualização (VBS / HVCI Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0053/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0053/REPORT.md#axia-en) |
| `B-0054` — Latência DPC / ISR e Conflito de Interrupções em Drivers de Áudio e Vídeo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0054/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0054/REPORT.md#axia-en) |
| `B-0055` — Imposto de I/O de Drivers de Minifiltro e Antivírus em Tempo Real | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0055/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0055/REPORT.md#axia-en) |
| `B-0056` — Sobrecarga de Cópia de Buffer em Compositores de Janelas (DWM / Wayland) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0056/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0056/REPORT.md#axia-en) |
| `B-0057` — Latência de Despertar de Estados de Economia de Barramento (ASPM / L1 Substates) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0057/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0057/REPORT.md#axia-en) |
| `B-0058` — Estouro de Buffer de Tiles On-Chip em GPUs Tile-Based (TBDR Spill to DRAM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0058/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0058/REPORT.md#axia-en) |
| `B-0059` — Penhasco de Overdraw de Transparências em iGPUs e GPUs Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0059/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0059/REPORT.md#axia-en) |
| `B-0060` — Pop-In e Fallback de Mipmaps sob Pouca VRAM (VRAM Eviction Thrashing) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0060/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0060/REPORT.md#axia-en) |
| `B-0061` — Penalidade de Transferência de Texturas via Memória Compartilhada Sem Resizable BAR | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0061/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0061/REPORT.md#axia-en) |
| `B-0062` — Explosão de Memória de Cache de Shaders Descomprimidos em RAM e Disco | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0062/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0062/REPORT.md#axia-en) |
| `B-0063` — Travamentos por Coleta de Lixo em Motores Gerenciados (Micro-Stutter de GC em C#/Script) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0063/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0063/REPORT.md#axia-en) |
| `B-0064` — Parede de Memória de Entidades em Mundos Abertos Densos (Entity Memory Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0064/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0064/REPORT.md#axia-en) |
| `B-0065` — Degradação de Estabilidade Física sob Baixa Taxa de Sub-Steps em CPUs Lentas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0065/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0065/REPORT.md#axia-en) |
| `B-0066` — Limite de Heap de 4 GB em WASM32 e Runtimes de Navegador | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0066/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0066/REPORT.md#axia-en) |
| `B-0067` — Overhead de Validação de Shaders e Cópias de Buffer em WebGPU / WebGL | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0067/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0067/REPORT.md#axia-en) |
| `B-0068` — Encerramento por Falta de Memória em Sistemas Móveis (LMK / Jetsam Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0068/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0068/REPORT.md#axia-en) |
| `B-0069` — Fallback de Operadores Não-Suportados de NPUs de Borda para CPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0069/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0069/REPORT.md#axia-en) |
| `B-0070` — Imposto de Transposição de Layout de Tensores (NCHW vs NHWC / Blocked Layout) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0070/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0070/REPORT.md#axia-en) |
| `B-0071` — Fragmentação de Buffers de Ativação sob Comprimentos Dinâmicos | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0071/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0071/REPORT.md#axia-en) |
| `B-0072` — Falhas de Guarda e Recompilação de Grafos Dinâmicos (torch.compile Guard Misses) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0072/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0072/REPORT.md#axia-en) |
| `B-0073` — Drenagem Exponencial de Bateria e Thermal Soak em Inferência Móvel Contínua | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0073/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0073/REPORT.md#axia-en) |
| `B-0074` — Saturação de Malha Interconnect de SoC (AXI / ACE / CHI Fabric Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0074/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0074/REPORT.md#axia-en) |
| `B-0075` — Penalidade de Coerência em Software Sem Snooping de Hardware em DMA | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0075/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0075/REPORT.md#axia-en) |
| `B-0076` — Limite de Janela em Núcleos In-Order (Cortex-A5x / Atom Stall Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0076/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0076/REPORT.md#axia-en) |
| `B-0077` — Imposto de Emulação Soft-Float e Divisão Sem Unidade Dedicada | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0077/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0077/REPORT.md#axia-en) |
| `B-0078` — Teto de Capacidade de SRAM Scratchpad / TCM em NPUs e DSPs | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0078/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0078/REPORT.md#axia-en) |
| `B-0079` — Latência de Despacho e Troca de Contexto em Aceleradores Locais (NPU/DSP Dispatch Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0079/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0079/REPORT.md#axia-en) |
| `B-0080` — Sobrecarga de Descritores em Scatter-Gather DMA Não-Contíguo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0080/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0080/REPORT.md#axia-en) |
| `B-0081` — Desperdício de Alinhamento de Página de 4 KiB em mmap de Arquivos Fracionados | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0081/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0081/REPORT.md#axia-en) |
| `B-0082` — Imposto de Cópia Dupla em I/O Buffered vs O_DIRECT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0082/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0082/REPORT.md#axia-en) |
| `B-0083` — Latência de Saída de Estados APST em SSDs NVMe | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0083/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0083/REPORT.md#axia-en) |
| `B-0084` — Overhead de Encapsulamento de Protocolo USB (BOT / UASP Bandwidth Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0084/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0084/REPORT.md#axia-en) |
| `B-0085` — Parede de Decodificação de Vídeo em Software (AV1 / VVC Sem Decodificador Dedicado) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0085/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0085/REPORT.md#axia-en) |
| `B-0086` — Custo de Conversão de Espaço de Cor YUV-para-RGB em CPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0086/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0086/REPORT.md#axia-en) |
| `B-0087` — Gargalo de Escalonamento HiDPI e Blitting 4K em iGPUs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0087/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0087/REPORT.md#axia-en) |
| `B-0088` — Imposto de Fill-Rate em Desfoque e Transparência de Janelas (Backdrop Filter Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0088/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0088/REPORT.md#axia-en) |
| `B-0089` — Layout Thrashing por Reflow e Repaint Síncrono em Árvores DOM | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0089/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0089/REPORT.md#axia-en) |
| `B-0090` — Parede de Parsing e Hidratação de Bundles JavaScript na Thread Principal | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0090/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0090/REPORT.md#axia-en) |
| `B-0091` — Overhead de IPC e Serialização entre Processos em Motores Web (Mojo / Chromium) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0091/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0091/REPORT.md#axia-en) |
| `B-0092` — Desperdício de Memória UTF-16 vs UTF-8 em Runtimes Gerenciados | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0092/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0092/REPORT.md#axia-en) |
| `B-0093` — Barreira de Busca em Arquivos Sólidos Comprimidos (Solid Archive Seek Wall — 7z/tar.xz) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0093/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0093/REPORT.md#axia-en) |
| `B-0094` — Amplificação de Descompressão em Blocos Grandes sob Leituras Pontuais | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0094/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0094/REPORT.md#axia-en) |
| `B-0095` — Falha de Cache de Dicionários de Compressão Compartilhados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0095/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0095/REPORT.md#axia-en) |
| `B-0096` — Imposto de Verificação Criptográfica e Assinatura na Carga de Binários | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0096/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0096/REPORT.md#axia-en) |
| `B-0097` — Sobrecarga de Troca de Contexto em Sistemas de Arquivos FUSE e OverlayFS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0097/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0097/REPORT.md#axia-en) |
| `B-0098` — Contenção de Lock Global de Heap em Threads de Streaming de Ativos | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0098/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0098/REPORT.md#axia-en) |
| `B-0099` — Expansão para RGBA8 na Ausência de Suporte de Hardware a ASTC/ETC2/BCn | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0099/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0099/REPORT.md#axia-en) |
| `B-0100` — Parede de Atlas de Glifos e Fontes CJK (MSDF / SDF Texture Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0100/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0100/REPORT.md#axia-en) |
| `B-0101` — Gargalo de Tesselação Vetorial de UI 2D em CPU | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0101/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0101/REPORT.md#axia-en) |
| `B-0102` — Penhasco de Precisão em Z-Buffer de 16 Bits em Dispositivos Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0102/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0102/REPORT.md#axia-en) |
| `B-0103` — Parede de Banda no Resolve de MSAA Fora de Memória On-Tile | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0103/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0103/REPORT.md#axia-en) |
| `B-0104` — Sangramento de Bordas em Filtragem Bilinear de Texture Atlases (Texture Bleeding) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0104/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0104/REPORT.md#axia-en) |
| `B-0105` — Colapso de Fill-Rate por Overdraw de Partículas Volumétricas em Câmera Próxima | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0105/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0105/REPORT.md#axia-en) |
| `B-0106` — Custo de Skinning Acima de 4 Ossos por Vértice | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0106/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0106/REPORT.md#axia-en) |
| `B-0107` — Quebra de Instancing por Divergência de Materiais e Estados de Pipeline | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0107/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0107/REPORT.md#axia-en) |
| `B-0108` — Stall de Sincronização GPU-para-CPU em Queries de Oclusão Dinâmica | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0108/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0108/REPORT.md#axia-en) |
| `B-0109` — Latência de Fila de Quadros Pré-Renderizados em Drivers Gráficos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0109/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0109/REPORT.md#axia-en) |
| `B-0110` — Instabilidade de Precisão mediump (FP16) em Shaders Móveis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0110/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0110/REPORT.md#axia-en) |
| `B-0111` — Emulação Custosa de Geometry/Tessellation Shaders em Arquiteturas Sem Hardware Dedicado | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0111/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0111/REPORT.md#axia-en) |
| `B-0112` — Falha de Adormecimento de Ilhas Físicas em Colisões Contínuas (Physics Island Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0112/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0112/REPORT.md#axia-en) |
| `B-0113` — Imposto de Reamostragem em Misturadores de Áudio em Software (WASAPI / PipeWire) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0113/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0113/REPORT.md#axia-en) |
| `B-0114` — Degradação de Desempenho em RAM Assimétrica (Modo Flex Dual/Single-Channel) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0114/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0114/REPORT.md#axia-en) |
| `B-0115` — Contenção de Interrupções MSI-X em CPUs com Poucos Núcleos Físicos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0115/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0115/REPORT.md#axia-en) |
| `B-0116` — Limite de Profundidade de Pilha de Chamadas em Shaders de Compute Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0116/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0116/REPORT.md#axia-en) |
| `B-0117` — Bloat de Memória de Bibliotecas Dinâmicas Não-Paginadas e Relocações PIC/PLT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0117/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0117/REPORT.md#axia-en) |
| `B-0118` — Overhead de Emulação de Camadas de Compatibilidade (Wine / Proton / WSL2 Memory Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0118/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0118/REPORT.md#axia-en) |
| `B-0505` — Maldição da Dimensionalidade (em dados reais com variedade intrínseca de baixa dimensão) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0505/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0505/REPORT.md#axia-en) |
| `B-0506` — Dilema Viés-Variância (Bias-Variance Tradeoff) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0506/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0506/REPORT.md#axia-en) |
| `B-0507` — Descida Dupla (Double Descent) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0507/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0507/REPORT.md#axia-en) |
| `B-0508` — Fenômeno de Grokking | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0508/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0508/REPORT.md#axia-en) |
| `B-0509` — Colapso Neural (Neural Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0509/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0509/REPORT.md#axia-en) |
| `B-0510` — Gargalo de Informação (Information Bottleneck) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0510/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0510/REPORT.md#axia-en) |
| `B-0511` — Colapso de Modelo (Model Collapse) / Maldição da Recursão / Habsburg AI | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0511/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0511/REPORT.md#axia-en) |
| `B-0512` — Colapso de Generalização sob Contaminação de Dados Sintéticos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0512/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0512/REPORT.md#axia-en) |
| `B-0513` — Leis de Escala Empíricas (Chinchilla / Kaplan / Hestness / Henighan / Bahri / Sharma-Kaplan / Maloney / Bordelon / Kumar / Dettmers-Zettlemoyer / Snell / Clark-Ludziejewski MoE / Sardana-Frankle / Dohmatob / Broken Neural Scaling Laws / Epoch Degradation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0513/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0513/REPORT.md#axia-en) |
| `B-0514` — Catastrophic Forgetting (Esquecimento Catastrófico) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0514/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0514/REPORT.md#axia-en) |
| `B-0515` — Dilema Estabilidade-Plasticidade e Interferência Retroativa/Proativa | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0515/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0515/REPORT.md#axia-en) |
| `B-0516` — Perda de Plasticidade Contínua (Primacy Bias / Dormant Neurons / Shrink-and-Perturb) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0516/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0516/REPORT.md#axia-en) |
| `B-0517` — Dilema Transferência Para Frente vs Transferência Reversa | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0517/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0517/REPORT.md#axia-en) |
| `B-0518` — Deriva de Representação em Replay de Memória Finita | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0518/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0518/REPORT.md#axia-en) |
| `B-0519` — Quebra de Aproximação da Matriz de Fisher em EWC / SI | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0519/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0519/REPORT.md#axia-en) |
| `B-0520` — Parede de Crescimento de Parâmetros em Redes Dinâmicas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0520/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0520/REPORT.md#axia-en) |
| `B-0521` — Complexidade Quadrática da Autoatenção (O(N^2)) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0521/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0521/REPORT.md#axia-en) |
| `B-0522` — Gargalo de KV Cache (KV Cache Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0522/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0522/REPORT.md#axia-en) |
| `B-0523` — Penhasco de Evicção em Compressão de KV Cache (H2O / Scissorhands) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0523/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0523/REPORT.md#axia-en) |
| `B-0524` — Fragmentação de Blocos em PagedAttention | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0524/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0524/REPORT.md#axia-en) |
| `B-0525` — Parede Prefill vs Decode em KV Cache Offloading | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0525/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0525/REPORT.md#axia-en) |
| `B-0526` — Barreira de Recomputação de Prefill em Contexto Infinito Sem Cache Persistente | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0526/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0526/REPORT.md#axia-en) |
| `B-0527` — Colisão de Chaves na Quantização de KV Cache e Distorção de Outliers INT2/INT4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0527/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0527/REPORT.md#axia-en) |
| `B-0528` — Incompatibilidade de FlashAttention com Esparsidade Dinâmica Arbitrária | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0528/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0528/REPORT.md#axia-en) |
| `B-0529` — Acúmulo de Erro Numérico em FlashAttention FP8 / INT8 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0529/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0529/REPORT.md#axia-en) |
| `B-0530` — Limite Inferior de Atenção Esparsa em Acesso Aleatório | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0530/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0530/REPORT.md#axia-en) |
| `B-0531` — Razão Comunicação-Computação em Ring Attention | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0531/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0531/REPORT.md#axia-en) |
| `B-0532` — Desequilíbrio de Carga de Máscara Causal em Context Parallelism | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0532/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0532/REPORT.md#axia-en) |
| `B-0533` — Lost in the Middle (Perda no Meio do Contexto) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0533/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0533/REPORT.md#axia-en) |
| `B-0534` — Dispersão / Colapso de Entropia de Atenção (Attention Entropy Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0534/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0534/REPORT.md#axia-en) |
| `B-0535` — Sumidouros de Atenção (Attention Sinks) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0535/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0535/REPORT.md#axia-en) |
| `B-0536` — Problema do Polítopo de Atenção e Diluição 1/N em Softmax | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0536/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0536/REPORT.md#axia-en) |
| `B-0537` — Congelamento de Entropia de Atenção por Escala de Temperatura | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0537/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0537/REPORT.md#axia-en) |
| `B-0538` — Explosão de Logits QK e Underflow de Softmax em Contexto Extremo | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0538/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0538/REPORT.md#axia-en) |
| `B-0539` — Redundância de Cabeças de Atenção (Head Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0539/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0539/REPORT.md#axia-en) |
| `B-0540` — Degeneração de Atenção por Saturação de Norma de Chaves e Consultas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0540/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0540/REPORT.md#axia-en) |
| `B-0541` — Erro de Arredondamento em Atenção com Mantissa Inferior a log N Bits | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0541/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0541/REPORT.md#axia-en) |
| `B-0542` — Gargalo de Softmax (Softmax Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0542/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0542/REPORT.md#axia-en) |
| `B-0543` — Falha de Generalização de Comprimento (Length Extrapolation Failure) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0543/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0543/REPORT.md#axia-en) |
| `B-0544` — Extrapolação de Frequência em RoPE (NTK / YaRN / theta-Ceiling / Interpolação Linear / Oscilações) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0544/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0544/REPORT.md#axia-en) |
| `B-0545` — Saturação de Extrapolação de Viés Posicional (ALiBi / T5 Bias) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0545/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0545/REPORT.md#axia-en) |
| `B-0546` — Perda de Sensibilidade Posicional Absoluta em NoPE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0546/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0546/REPORT.md#axia-en) |
| `B-0547` — Dependência Estrutural de Tokens Delimitadores e BOS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0547/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0547/REPORT.md#axia-en) |
| `B-0548` — Colapso de Variância em MQA / GQA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0548/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0548/REPORT.md#axia-en) |
| `B-0549` — Gargalo de Compressão Latente em MLA (Multi-Head Latent Attention Rank Limit) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0549/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0549/REPORT.md#axia-en) |
| `B-0550` — Piso de Aproximação em Atenção de Baixo Posto (Linformer / Performer Floor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0550/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0550/REPORT.md#axia-en) |
| `B-0551` — Cegueira de Horizonte em Atenção de Janela Deslizante | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0551/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0551/REPORT.md#axia-en) |
| `B-0552` — Perda de Granularidade Fina em Pooling Hierárquico de Tokens | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0552/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0552/REPORT.md#axia-en) |
| `B-0553` — Limite de Memória de Estado Fixo (Recurrent / SSM State Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0553/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0553/REPORT.md#axia-en) |
| `B-0554` — Colisão de Capacidade de Estado em SSMs (Mamba / RWKV / RetNet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0554/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0554/REPORT.md#axia-en) |
| `B-0555` — Barreira de Recuperação Associativa Multi-Consulta (MQAR) em SSMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0555/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0555/REPORT.md#axia-en) |
| `B-0556` — Limite de Retenção de Estado em HiPPO / S4 / S5 | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0556/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0556/REPORT.md#axia-en) |
| `B-0557` — Limite de Memória Associativa em Atenção Linear (DeltaNet / Fast Weight Programmers) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0557/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0557/REPORT.md#axia-en) |
| `B-0558` — Teto de Capacidade de Estado Recorrente Matricial (O(d^2) State Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0558/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0558/REPORT.md#axia-en) |
| `B-0559` — Limite de Horizonte Efetivo em Modelos Híbridos Atenção-SSM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0559/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0559/REPORT.md#axia-en) |
| `B-0560` — Barreira de Paralelismo Temporal em RNNs Não-Lineares (O(T)) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0560/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0560/REPORT.md#axia-en) |
| `B-0561` — Saturação de Slots em Neural Turing Machines / DNC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0561/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0561/REPORT.md#axia-en) |
| `B-0562` — Interferência de Endereçamento por Conteúdo em Memórias Diferenciáveis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0562/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0562/REPORT.md#axia-en) |
| `B-0563` — Capacidade de Memória Associativa de Hopfield (0,138N) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0563/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0563/REPORT.md#axia-en) |
| `B-0564` — Teto de Recall Exact-Match em Memória Vetorial (RAG Recall Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0564/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0564/REPORT.md#axia-en) |
| `B-0565` — Limite de Posto de Produto Interno em Recuperação Densa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0565/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0565/REPORT.md#axia-en) |
| `B-0566` — Maldição de Hubness em Alta Dimensão e Efeito de Comprimento em Cosseno | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0566/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0566/REPORT.md#axia-en) |
| `B-0567` — Degradação de Precisão em Chunking de Documentos (Boundary Context Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0567/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0567/REPORT.md#axia-en) |
| `B-0568` — Desalinhamento Lexical vs Dense em Recuperação Híbrida | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0568/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0568/REPORT.md#axia-en) |
| `B-0569` — Barreira de Raciocínio Multi-Documento (Lost Across Documents) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0569/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0569/REPORT.md#axia-en) |
| `B-0570` — Deriva de Espaço Latente e Stale Key Drift em Memórias Vetoriais Externas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0570/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0570/REPORT.md#axia-en) |
| `B-0571` — Barreira de Atualização Atômica em Índices HNSW / IVF-PQ | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0571/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0571/REPORT.md#axia-en) |
| `B-0572` — Erro de Quantização por Produto (PQ / OPQ Recall Ceiling) e Fronteira Recall-Latência ANN | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0572/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0572/REPORT.md#axia-en) |
| `B-0573` — Perda em Cascata por Sumarização Recursiva de Histórico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0573/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0573/REPORT.md#axia-en) |
| `B-0574` — Limite de Fidelidade de Compressão de Contexto (ICAE / AutoCompressor / Soft Prompts / Gist Tokens) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0574/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0574/REPORT.md#axia-en) |
| `B-0575` — Penhasco Sintático em Compressão de Prompts por Perplexidade (LLMLingua Cliff) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0575/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0575/REPORT.md#axia-en) |
| `B-0576` — Desvanecimento de Sinais em Cross-Attention de Memória Externa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0576/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0576/REPORT.md#axia-en) |
| `B-0577` — Degradação Multi-Agulha em Contexto Longo (RULER / NoLiMa) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0577/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0577/REPORT.md#axia-en) |
| `B-0578` — Sensibilidade a Distratores Contextuais (GSM-IC) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0578/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0578/REPORT.md#axia-en) |
| `B-0579` — Conflito entre Conhecimento Paramétrico e Contextual | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0579/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0579/REPORT.md#axia-en) |
| `B-0580` — Apodrecimento de Contexto Multi-Turno (Context Rot) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0580/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0580/REPORT.md#axia-en) |
| `B-0581` — Decaimento de Rastreamento de Entidades em Narrativas Extensas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0581/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0581/REPORT.md#axia-en) |
| `B-0582` — Decaimento de Instruções de Sistema em Diálogos Multi-Turno (System Prompt Drift) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0582/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0582/REPORT.md#axia-en) |
| `B-0583` — Cascata de Autocondicionamento por Erros Próprios no Histórico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0583/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0583/REPORT.md#axia-en) |
| `B-0584` — Barreira de Resolução de Referência Anafórica em Documentos de Milhões de Tokens | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0584/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0584/REPORT.md#axia-en) |
| `B-0585` — Diluição de Gradiente em Contexto Longo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0585/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0585/REPORT.md#axia-en) |
| `B-0586` — Limite de Expressividade TC^0 / FO(M) em Transformers de Profundidade Fixa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0586/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0586/REPORT.md#axia-en) |
| `B-0587` — Barreira de Profundidade Fixa sem Chain-of-Thought | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0587/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0587/REPORT.md#axia-en) |
| `B-0588` — Barreira de Composição Multi-Salto (k-Hop) em Transformers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0588/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0588/REPORT.md#axia-en) |
| `B-0589` — Barreira de Contagem Modular, Paridade, Dyck-k e Grupos Não-Solúveis (A5) em Transformers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0589/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0589/REPORT.md#axia-en) |
| `B-0590` — Barreira de Linguagens Regulares Não-Aperiódicas, Sensíveis ao Contexto e Alcance em Grafos sem CoT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0590/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0590/REPORT.md#axia-en) |
| `B-0591` — Outliers de Ativação e Fenômeno de Ativações Massivas em LLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0591/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0591/REPORT.md#axia-en) |
| `B-0592` — Super-Weights em LLMs (Fragilidade de Pesos Únicos) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0592/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0592/REPORT.md#axia-en) |
| `B-0593` — Degradação de Cauda e Quantization Reasoning Cliff | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0593/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0593/REPORT.md#axia-en) |
| `B-0594` — Degradação Pós-Quantização por Overtraining | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0594/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0594/REPORT.md#axia-en) |
| `B-0595` — Teto de Sensibilidade da Hessiana em Quantização (OBQ / GPTQ / AWQ) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0595/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0595/REPORT.md#axia-en) |
| `B-0596` — Barreira de Capacidade de 1 Bit (BitNet), 1,58 Bit (Ternária), 2 Bits e 3,6 Bits por Parâmetro | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0596/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0596/REPORT.md#axia-en) |
| `B-0597` — Erro de Clamping de Cauda em Quantização Simétrica Uniforme | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0597/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0597/REPORT.md#axia-en) |
| `B-0598` — Viés de Calibração de Dados em Quantização Pós-Treino (PTQ Overfitting) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0598/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0598/REPORT.md#axia-en) |
| `B-0599` — Divergência de Treino em QAT Sub-4-Bit (Gradient Oscillation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0599/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0599/REPORT.md#axia-en) |
| `B-0600` — Sombreamento de Outliers em Microscaling (MXFP4 / MXFP6 Block Shadowing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0600/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0600/REPORT.md#axia-en) |
| `B-0601` — Barreira de Escala de Codebook em Quantização Vetorial Sub-1-Bit | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0601/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0601/REPORT.md#axia-en) |
| `B-0602` — Teto de Quantização de Reticulados (E8 / Leech — QuIP# / QTIP Floor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0602/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0602/REPORT.md#axia-en) |
| `B-0603` — Fragilidade de Embeddings e LM-Head sob Quantização Extrema | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0603/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0603/REPORT.md#axia-en) |
| `B-0604` — Piso de Aproximação em Redes Sem Multiplicação (AdderNet / ShiftAddNet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0604/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0604/REPORT.md#axia-en) |
| `B-0605` — Perda de Precisão em Pesos Comprimidos por Matrizes Estruturadas (Monarch / Butterfly / Kronecker) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0605/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0605/REPORT.md#axia-en) |
| `B-0606` — Perda de Cauda Espectral em Fatoração SVD / Nyström e Espectro de Posto Cheio em MLPs | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0606/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0606/REPORT.md#axia-en) |
| `B-0607` — Incompressibilidade de Mantissas de Pesos Treinados (Piso Entrópico de Zip de Pesos) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0607/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0607/REPORT.md#axia-en) |
| `B-0608` — Teto de Capacidade em Compartilhamento de Pesos (Weight Tying) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0608/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0608/REPORT.md#axia-en) |
| `B-0609` — Limite de Esparsidade de Poda (Lottery Ticket / Layer Collapse / Depth e Width Pruning / Recuperação Pós-Poda) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0609/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0609/REPORT.md#axia-en) |
| `B-0610` — Sobrecarga de Índices CSR/CSC em Esparsidade Não-Estruturada e Restrição 2:4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0610/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0610/REPORT.md#axia-en) |
| `B-0611` — Gargalo de Posto em LoRA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0611/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0611/REPORT.md#axia-en) |
| `B-0612` — Colapso de Roteamento e Load Imbalance em Mixture-of-Experts (MoE) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0612/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0612/REPORT.md#axia-en) |
| `B-0613` — Instabilidade de Router Flip em MoE Quantizado | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0613/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0613/REPORT.md#axia-en) |
| `B-0614` — Custo de Comunicação All-to-All em MoE Esparso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0614/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0614/REPORT.md#axia-en) |
| `B-0615` — Descarte de Tokens em MoE (Token Dropping / Capacity Factor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0615/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0615/REPORT.md#axia-en) |
| `B-0616` — Arrependimento de Roteamento Top-1 / Top-2 em MoE Esparso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0616/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0616/REPORT.md#axia-en) |
| `B-0617` — Parede de Memória de Parâmetros Totais vs Ativos em MoE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0617/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0617/REPORT.md#axia-en) |
| `B-0618` — Interferência Pós-Fusão em Especialistas MoE e Falha OOD em Roteadores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0618/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0618/REPORT.md#axia-en) |
| `B-0619` — Desvanecimento e Explosão de Gradiente e Platôs Estéreis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0619/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0619/REPORT.md#axia-en) |
| `B-0620` — Colapso de Posto (Rank Collapse) e Colapso de Representação (Dimensional Collapse) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0620/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0620/REPORT.md#axia-en) |
| `B-0621` — Degeneração de Representação (Anisotropia / Cone Effect em Embeddings) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0621/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0621/REPORT.md#axia-en) |
| `B-0622` — Quebra de Isometria Dinâmica em Redes Profundas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0622/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0622/REPORT.md#axia-en) |
| `B-0623` — Deriva de Estatísticas de Batch Normalization e Saturação de LayerNorm | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0623/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0623/REPORT.md#axia-en) |
| `B-0624` — Crescimento de Variância Pre-LN e Instabilidade de Gradiente Post-LN | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0624/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0624/REPORT.md#axia-en) |
| `B-0625` — Viés Espectral (Frequency Principle) e Regime Lazy / Barreira NTK | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0625/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0625/REPORT.md#axia-en) |
| `B-0626` — Colapso de Propagação de Sinal na Inicialização | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0626/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0626/REPORT.md#axia-en) |
| `B-0627` — Fenômeno Slingshot e Mecanismo de Catapulta | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0627/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0627/REPORT.md#axia-en) |
| `B-0628` — Viés de Simplicidade Extrema e Fenômeno de Dying ReLU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0628/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0628/REPORT.md#axia-en) |
| `B-0629` — Fome de Gradiente (Gradient Starvation), Co-Adaptação e Shattered Gradients | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0629/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0629/REPORT.md#axia-en) |
| `B-0630` — Instabilidade de Treinamento em Escala (Loss Spikes / Z-Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0630/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0630/REPORT.md#axia-en) |
| `B-0631` — Limite de Estabilidade de Taxa de Aprendizado (Edge of Stability) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0631/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0631/REPORT.md#axia-en) |
| `B-0632` — Estagnação de Gradiente em BFloat16 e Erro de Arredondamento FP4/FP8/INT4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0632/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0632/REPORT.md#axia-en) |
| `B-0633` — Overflow/Underflow de LogSumExp em Softmax Finito | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0633/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0633/REPORT.md#axia-en) |
| `B-0634` — Paisagem Não-Convexa, Mínimos Locais, Pontos de Sela e Mal-Condicionamento da Hessiana | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0634/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0634/REPORT.md#axia-en) |
| `B-0635` — Parede O(P^2)/O(P^3) de Otimização de Segunda Ordem e Instabilidade K-FAC / Shampoo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0635/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0635/REPORT.md#axia-en) |
| `B-0636` — Escalamento Dimensional O(d) em Otimização Zeroth-Order | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0636/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0636/REPORT.md#axia-en) |
| `B-0637` — Explosão Combinatória de Busca de Hiperparâmetros | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0637/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0637/REPORT.md#axia-en) |
| `B-0638` — Lacuna de Otimização SGD vs Adam sob Ruído de Cauda Pesada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0638/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0638/REPORT.md#axia-en) |
| `B-0639` — Limite de Paralelização de Batch Grande (Critical Batch Size) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0639/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0639/REPORT.md#axia-en) |
| `B-0640` — Stale Gradients em Treino Distribuído Assíncrono | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0640/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0640/REPORT.md#axia-en) |
| `B-0641` — Barreira de Sincronização de Pipeline Parallelism (Pipeline Bubble) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0641/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0641/REPORT.md#axia-en) |
| `B-0642` — Activation Checkpointing Compute-Memory Tradeoff | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0642/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0642/REPORT.md#axia-en) |
| `B-0643` — Gargalo de Comunicação em ZeRO / FSDP e All-Reduce em Tensor Parallelism | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0643/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0643/REPORT.md#axia-en) |
| `B-0644` — Bolha de Memória de Estados do Otimizador (AdamW 12–16 B/Parâmetro) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0644/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0644/REPORT.md#axia-en) |
| `B-0645` — Piso de Ruído em Otimizadores de Baixo Posto (GaLore / Adafactor) e Variância QSGD | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0645/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0645/REPORT.md#axia-en) |
| `B-0646` — Client Drift em Aprendizado Federado Heterogêneo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0646/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0646/REPORT.md#axia-en) |
| `B-0647` — Barreira de Decodificação Autoregressiva (Memory-Bandwidth Bound Generation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0647/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0647/REPORT.md#axia-en) |
| `B-0648` — Limite de Aceitação em Decodificação Especulativa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0648/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0648/REPORT.md#axia-en) |
| `B-0649` — Viés de Exposição e Autoregressive Drift | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0649/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0649/REPORT.md#axia-en) |
| `B-0650` — Viés de Degeneração em Amostragem (Top-p Repetition vs Incoherence) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0650/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0650/REPORT.md#axia-en) |
| `B-0651` — Problema da Inversão de Probabilidade em LLMs (Likelihood Trap) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0651/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0651/REPORT.md#axia-en) |
| `B-0652` — Overconfidence / Miscalibration em Redes Profundas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0652/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0652/REPORT.md#axia-en) |
| `B-0653` — Problema da Multimodalidade em Geração Paralela Não-Autoregressiva | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0653/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0653/REPORT.md#axia-en) |
| `B-0654` — Barreira de Coerência em Modelos de Linguagem por Difusão Discreta | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0654/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0654/REPORT.md#axia-en) |
| `B-0655` — Saturação de Destilação de Conhecimento (Capacity Gap / Perda de Emergência / Estilo vs Raciocínio) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0655/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0655/REPORT.md#axia-en) |
| `B-0656` — Assimetria Forward KL vs Reverse KL em Destilação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0656/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0656/REPORT.md#axia-en) |
| `B-0657` — Glitches de Tokenização BPE e Imposto de Tokenização em Idiomas de Baixo Recurso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0657/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0657/REPORT.md#axia-en) |
| `B-0658` — Maldição da Reversão (Reversal Curse) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0658/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0658/REPORT.md#axia-en) |
| `B-0659` — Aprendizado de Atalhos (Shortcut Learning / Efeito Clever Hans) e Subespecificação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0659/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0659/REPORT.md#axia-en) |
| `B-0660` — Desvio de Distribuição / Covariável / Conceitual | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0660/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0660/REPORT.md#axia-en) |
| `B-0661` — Limite de Generalização Composicional (SCAN) e Sistemática (CFQ) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0661/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0661/REPORT.md#axia-en) |
| `B-0662` — Lacuna de Generalização Fluida e Abstração (ARC-AGI) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0662/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0662/REPORT.md#axia-en) |
| `B-0663` — Fragilidade Simbólica sob Perturbações Irrelevantes (GSM-Symbolic) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0663/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0663/REPORT.md#axia-en) |
| `B-0664` — Falha de Extrapolação em Aritmética de N Dígitos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0664/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0664/REPORT.md#axia-en) |
| `B-0665` — Barreira de Planejamento Clássico em LLMs (PlanBench) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0665/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0665/REPORT.md#axia-en) |
| `B-0666` — Falha de Invariância Lógica e Belief Bias em LLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0666/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0666/REPORT.md#axia-en) |
| `B-0667` — Lacuna de Autoformalização (Informal vs Provadores Formais) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0667/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0667/REPORT.md#axia-en) |
| `B-0668` — Lacuna Gerador-Verificador e Limite de Autocorreção Intrínseca | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0668/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0668/REPORT.md#axia-en) |
| `B-0669` — Chain-of-Thought Infiel e Overthinking em Modelos de Raciocínio | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0669/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0669/REPORT.md#axia-en) |
| `B-0670` — Quebra de Coerência em Cadeias Longas de Planejamento (Error Snowballing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0670/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0670/REPORT.md#axia-en) |
| `B-0671` — Ciclos de Auto-Depuração Agêntica (Doom Loops) e Fixation | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0671/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0671/REPORT.md#axia-en) |
| `B-0672` — Falha de Gerenciamento de Estado em Long-Horizon Tool Use | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0672/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0672/REPORT.md#axia-en) |
| `B-0673` — Alucinação de Esquemas em Tool Use e Slopsquatting | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0673/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0673/REPORT.md#axia-en) |
| `B-0674` — Distração em Seleção de Ferramentas com Grandes Catálogos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0674/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0674/REPORT.md#axia-en) |
| `B-0675` — Decaimento por Densidade de Instruções Simultâneas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0675/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0675/REPORT.md#axia-en) |
| `B-0676` — Amplificação Composta de Erros em Sistemas Multiagente (p^n) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0676/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0676/REPORT.md#axia-en) |
| `B-0677` — Deriva de Grounding em Interfaces Gráficas (GUI Grounding Drift) e Latência Computer-Use | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0677/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0677/REPORT.md#axia-en) |
| `B-0678` — Injeção Direta e Indireta de Prompt e Conflito System vs User | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0678/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0678/REPORT.md#axia-en) |
| `B-0679` — Sufixos Adversariais Universais e Transferência de Jailbreak | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0679/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0679/REPORT.md#axia-en) |
| `B-0680` — Exemplos Esponja (Sponge Examples) e Envenenamento de Dados / LoRA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0680/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0680/REPORT.md#axia-en) |

- **Progress:** `294 / 811` (36.2515%). 240 `VERIFIED_BROKEN`, 54 `VERIFIED_PARADIGM_SHIFT`, 0 `VERIFIED_FRONTIER_LIMIT`, 517 `PENDING`.
- **Sections:** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32. **Priorities:** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25.
- **Type B benchmarks** (wall-clock/hardware sensitive) are queued in [`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) when the PC is busy; Type A (exact deterministic counters) always runs.

<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%BD%93%E5%89%8D-D97757?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Aria Studio

**基于 0-MUL 算术、形式化溯源与声明式 UI 的认知编程语言——以及 100% 由 Axia 构建的本地优先桌面生态。**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.6.7.md"><img src="https://img.shields.io/badge/Release-v0.6.7-D97757?style=flat-square&labelColor=141413" alt="Release v0.6.7"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
  <img src="https://img.shields.io/badge/Engine%20RSS-%E2%89%A4%20200%20MiB-6CB8C6?style=flat-square&labelColor=141413" alt="RSS <= 200 MiB">
  <img src="https://img.shields.io/badge/Hardware-13.89%20GiB%20UMA%20Ready-8b5cf6?style=flat-square&labelColor=141413" alt="UMA Ready">
</p>

</div>

---

## 🚀 v0.6.7 亮点 — 防崩溃锻造 + Kimi 混合推理引擎 (`EXP-037`)

> **完整四语发布说明：** [`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md) · **科学审计：** [`EXP-037 run_01`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md)

**v0.6.7** 专为 `13.89 GiB` 统一内存（UMA）的 Windows 11 宿主机打造，使 **Kimi-K3.1-Pro-OBLITERATED**（`.axpkg-v6.5` `72 GiB` NVMe+SATA 拆分）的流式锻造与推理彻底告别内存冻结，并无缝接入 Aria Studio：

| 核心模块 | v0.6.7 实现 | `EXP-037` 实测结果 |
| :--- | :--- | :--- |
| **零 mmap 流式读取** | [`StreamingSafetensorsReader`](axia_forge/hf_stream.py) 采用 `seek()` + `readinto()` 固定 `32 MiB` 复用缓冲 | `mmap_used = False` · 零系统工作集抖动 |
| **全局内存看门狗** | [`SystemRAMWatchdog`](axia_forge/ram_watchdog.py) 监控整机物理内存，超 `75%` 协作暂停，`<= 68%` 恢复 | 检查点完整保留并验证自动恢复 |
| **FP16 MoE &amp; ≤ 4 线程** | [`sc_slbf_delta.py`](axia_forge/sc_slbf_delta.py) + [`local_forge_k31.py`](axia_forge/local_forge_k31.py) 逐个解码 + `float16` 基向量 | Tier-0 `cos ≥ 0.9931` · `896/896` U8 MXFP4 专家全部路由 |
| **Kimi 混合引擎** | [`KimiV65HybridEngine`](axia_engine/kimi_v65_engine.py) (`kimi_k31_axpkg65`)：256 KiB 分页、`6 MiB` KDA、0-MUL `GatedDSATop2048` | 独立子进程峰值 **`50.86 MiB`** RSS (`≤ 200 MiB`) · `0` NaN/Inf |

---

## 🧭 系统架构

```mermaid
flowchart LR
    subgraph STUDIO["Aria Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · SSE"]
        CORE["agente_aria.ax + registro.ax<br/>Threads · Duet · Mesh · Connectors"]
        UI <--> CORE
    end

    subgraph FORGE["防崩溃 LocalForge (v0.6.7)"]
        STREAM["seek() + readinto()<br/>0 mmap · ≤ 4 Threads"]
        WD["RAMWatchdog ≤ 75%<br/>SC-SLBF-Delta FP16"]
        SPLIT[".axpkg-v6.5 Split<br/>Hot NVMe + Cold SATA"]
        STREAM --> WD --> SPLIT
    end

    subgraph ENGINE["混合引擎 (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65<br/>KDA 6 MiB · GatedDSA 0-MUL"]
        MX4["axia_mx4_0mul<br/>AVX2 + Vega 7 WGSL"]
        GGUF["llama_gguf<br/>Lazy System 2"]
    end

    SPLIT --> KIMI
    CORE <--> KIMI
    CORE <--> MX4
    CORE <--> GGUF
```

---

## ⚡ 快速开始

```powershell
pip install -e ".[desktop]"
aria app

# 规划或执行 72 GiB Split 防崩溃锻造（默认 --ablate off）
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>

# 静态验证与全量隔离测试
axia check aria/app/aria_desktop.ax
python scripts/run_all_tests.py
```

---

## 📊 审计实验与版本归档

| 实验 | 版本 | 核心指标 | 报告 |
| :--- | :---: | :--- | :--- |
| **`EXP-037`** | `v0.6.7` | **3/3 PASS** · 零 mmap · 75% RAM 看门狗 · RSS **`50.86 MiB`** | [`conclusao.md`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md) |
| **`EXP-036`** | `v0.6.6` | **3/3 PASS** · 真实流式 Safetensors · `MX4Engine ≤ 200 MiB` · `/api/status < 50 ms` | [`conclusao.md`](experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md) |
| **`EXP-035`** | `v0.6.5` | **8/8 PASS** · Split 72 GiB · MXFP6/T-CSD 0-MUL · 自由多 SSD 存储 | [`conclusao.md`](experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) |
| **`EXP-034`** | `v0.6.4` | DPAPI 保险库 · `12/12` 攻击拦截 · `0/10` 密钥泄漏 | [`conclusao.md`](experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md) |

<details>
<summary><b>历史发布说明（v0.6.6 → v0.4.0-alpha）</b></summary>

- **`v0.6.6`** ([`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md)): 全面硬化（`EXP-036`），`forge-local-k31` 兼容 `--layers 19-23` 与 `--storage-mode split`。
- **`v0.6.5`** ([`docs/RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md)): Axia-LocalForge-K3.1 Split 72 GiB 与自由存储（`EXP-035`）。
- **`v0.6.4`** ([`docs/RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md)) · **`v0.6.3`** ([`docs/RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md)) · **`v0.6.2`** ([`docs/RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md)) · **`v0.6.1`** ([`docs/RELEASE_NOTES_v0.6.1.md`](docs/RELEASE_NOTES_v0.6.1.md)) · [`docs/manifesto.md`](docs/manifesto.md) · [`experimentos/README.md`](experimentos/README.md).

</details>

<p align="center">
  <sub>Axia · Aria Studio · ΔΦ 演算 — 0-MUL、形式化溯源、本地优先工程与可复现科学。</sub>
</p>

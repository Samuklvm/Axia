<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-ACTIVE-D97757?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Aria Studio

**A 0-MUL cognitive programming language with formal provenance and declarative UI — and its local-first desktop ecosystem written 100% in Axia.**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.6.7.md"><img src="https://img.shields.io/badge/Release-v0.6.7-D97757?style=flat-square&labelColor=141413" alt="Release v0.6.7"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
  <img src="https://img.shields.io/badge/Engine%20RSS-%E2%89%A4%20200%20MiB-6CB8C6?style=flat-square&labelColor=141413" alt="RSS <= 200 MiB">
  <img src="https://img.shields.io/badge/Hardware-13.89%20GiB%20UMA%20Ready-8b5cf6?style=flat-square&labelColor=141413" alt="UMA Ready">
</p>

[Overview](#-the-ecosystem) · [What's New in v0.6.7](#-spotlight--v067-anti-crash-forge--hybrid-kimi-bridge) · [Architecture](#-architecture) · [Quickstart](#-quickstart) · [Scientific Scoreboard](#-audited-scientific-scoreboard) · [Repo Map](#-repository-map)

</div>

---

## ✦ The Ecosystem

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>⚡ Axia Language (<code>.ax</code> · ΔΦ Calculus)</h3>
      <p>Built from first principles for statically verified safety and extreme efficiency on consumer silicon:</p>
      <ul>
        <li><b>0-MUL / 0-DIV Arithmetic:</b> audited C/AVX2 and WGSL (Vega 7) kernels with zero multiply instructions in inference assembly.</li>
        <li><b>Type-Level Provenance:</b> <code>[untrusted] @ io.web</code> flows are rejected at compile time before touching <code>[trusted]</code> state or DOM (anti-XSS).</li>
        <li><b>Linear Capabilities:</b> state mutations require single-use <code>ProvaPortao</code> proofs and DPAPI-sealed <code>Segredo&lt;T&gt;</code> secrets.</li>
        <li><b>Portal DBSP:</b> declarative UI compiled to clean HTML+CSS+JS with incremental updates (<code>Δ == 0</code> skips re-rendering).</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🖥️ Aria Studio (100% in <code>.ax</code>)</h3>
      <p>The first real desktop application written in Axia, powered by native WebView2 with zero Electron or Node:</p>
      <ul>
        <li><b>Hybrid Local Engine:</b> seamlessly switches between <code>kimi_k31_axpkg65</code> (72 GiB NVMe+SATA Split), <code>axia_mx4_0mul</code>, and <code>llama_gguf</code>.</li>
        <li><b>Literal Memory + DBSP:</b> bitemporal <code>Verbatim-Δ</code> in 256 KiB blocks with BLAKE3-verified <code>ChronoBoot</code> time-travel rollback.</li>
        <li><b>Multi-Agent &amp; Engineering:</b> Sub-Aria Thread Orchestrator, Aria Duet, mandate-gated <code>RepoEngineer</code>, and <code>Axia-Mesh</code> MLS-Diode.</li>
        <li><b><code>@excelencia</code> Standard:</b> WCAG 2.1 AA contrast auditing, zero <code>transition: all</code>, zero visual slop.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🚀 Spotlight — v0.6.7: Anti-Crash Forge + Hybrid Kimi Bridge (`EXP-037`)

> **Full 4-language release notes:** [`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md) · **Audited proof:** [`EXP-037 run_01`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md)

**v0.6.7** makes streaming forgery and inference for **Kimi-K3.1-Pro-OBLITERATED** (`.axpkg-v6.5` `72 GiB` Split) safe on real Windows 11 machines with `13.89 GiB` unified RAM (UMA), eliminating memory freezes and wiring the hybrid engine straight into Aria Studio.

| Pillar | v0.6.7 Implementation | Audited Evidence (`EXP-037`) |
| :--- | :--- | :--- |
| **Zero-mmap Streaming** | [`StreamingSafetensorsReader`](axia_forge/hf_stream.py) rewritten with `seek()` + `readinto()` into a fixed reusable `32 MiB` buffer | `mmap_used = False` · zero Windows Working Set spikes |
| **Global RAM Watchdog** | [`SystemRAMWatchdog`](axia_forge/ram_watchdog.py) monitors total physical RAM (`psutil`), pauses above `75%`, resumes at `<= 68%` | Cooperative pause with intact checkpoint and verified resume |
| **FP16 MoE &amp; ≤ 4T Cap** | [`sc_slbf_delta.py`](axia_forge/sc_slbf_delta.py) + [`local_forge_k31.py`](axia_forge/local_forge_k31.py): `float16` bases, 1-by-1 decode, `MAX_THREADS = 4` | Tier-0 `cos ≥ 0.9931` (`>= 0.990`) · `896/896` U8 MXFP4 experts routed |
| **Hybrid Kimi Bridge** | [`KimiV65HybridEngine`](axia_engine/kimi_v65_engine.py) (`kimi_k31_axpkg65`) with 256 KiB paging, `KDAPagedState` (`6 MiB`), 0-MUL `GatedDSATop2048`, on-demand Top-K MoE | Isolated E2E subprocess **`50.86 MiB`** RSS (`≤ 200 MiB`) · `0` NaN/Inf · SSE chat |
| **Scientific Integrity** | Immutable archive across `EXP-001..036` | `3/3` `EXP-037` gates · **392/392** tests green (`run_all_tests.py`) |

---

## 🧭 Architecture

```mermaid
flowchart LR
    subgraph STUDIO["Aria Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · 2 Themes · SSE"]
        CORE["agente_aria.ax + registro.ax<br/>Threads · Duet · Mesh · Connectors"]
        UI <--> CORE
    end

    subgraph SAFETY["Formal Safety & Memory"]
        TG["TaintGuard<br/>[untrusted] @ io.web"]
        DB["Verbatim-Δ + DBSP<br/>ChronoBoot BLAKE3"]
        VAULT["Segredo&lt;T&gt;<br/>Windows DPAPI"]
    end

    subgraph FORGE["Anti-Crash LocalForge (v0.6.7)"]
        STREAM["seek() + readinto()<br/>0 mmap · ≤ 4 Threads"]
        WD["RAMWatchdog ≤ 75%<br/>SC-SLBF-Delta FP16"]
        SPLIT[".axpkg-v6.5 Split<br/>Hot NVMe + Cold SATA"]
        STREAM --> WD --> SPLIT
    end

    subgraph ENGINE["Hybrid Engines (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65<br/>KDA 6 MiB · GatedDSA 0-MUL<br/>On-Demand Top-K MoE"]
        MX4["axia_mx4_0mul<br/>AVX2 + Vega 7 WGSL"]
        GGUF["llama_gguf<br/>Lazy System 2"]
    end

    CORE --> TG --> DB
    CORE --> VAULT
    SPLIT --> KIMI
    CORE <--> KIMI
    CORE <--> MX4
    CORE <--> GGUF
```

---

## ⚡ Quickstart

```powershell
# 1. Editable install (Python 3.10+; Windows x64 for AVX2 + WebView2)
pip install -e ".[desktop]"

# 2. Launch Aria Studio Desktop App (100% .ax)
aria app

# 3. Plan or run the Anti-Crash Split Forge (NVMe+SATA 72 GiB, --ablate off)
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>

# 4. Run static verification and full isolated test suite
axia check aria/app/aria_desktop.ax
python scripts/run_all_tests.py
```

---

## 📊 Audited Scientific Scoreboard

> **Epistemic honesty:** raw artifacts (`JSON`/`CSV`/`PNG`) live in [`experimentos/`](experimentos/README.md). Partial and negative outcomes are reported with the same rigor as confirmed gates.

| Experiment | Release | Scope | Verified Outcome | Report |
| :--- | :---: | :--- | :--- | :--- |
| **`EXP-037`** | `v0.6.7` | Anti-Crash Forge (`seek/readinto`, `75%` RAM Watchdog, FP16, `≤4T`) + `kimi_k31_axpkg65` | **3/3 PASS** · RSS **`50.86 MiB`** · Tier-0 `cos ≥ 0.9931` · `896` experts | [`conclusao.md`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md) |
| **`EXP-036`** | `v0.6.6` | Total Hardening: real streaming forge, `MX4Engine ≤ 200 MiB`, `/api/status < 50 ms`, persistent DBSP, Mesh | **3/3 PASS** · `0` synthetic fallback · real CIM | [`conclusao.md`](experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md) |
| **`EXP-035`** | `v0.6.5` | LocalForge Split `72 GiB`, `MXFP6/T-CSD` 0-MUL AVX2+WGSL, `SC-SLBF-Delta`, `Full-NullAblate-CoT`, Free Storage | **8/8 PASS** · `0` divergent bits on resume · `0-MUL` | [`conclusao.md`](experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) |
| **`EXP-034`** | `v0.6.4` | Windows DPAPI Vault + `Segredo<T>` + GitHub/SonarCloud + `RepoEngineer` + Proactive Radar | **12/12** attacks blocked · **0/10** secret leaks | [`conclusao.md`](experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md) |
| **`EXP-002..006`** | Core | Gates 1–7 (`Q16.16` 0-MUL AVX2 `41.94M q/s`, `Verbatim-Δ` `100%`, `0.00%` silent hallucination, `1.35 GB` RAM) | **5/7 CONFIRMED** · Gates 1–2 partial/in-research | [`experimentos/`](experimentos/README.md) |

---

## 📁 Repository Map

| Path | Role |
| :--- | :--- |
| [`axia_lang/`](axia_lang/) | `.ax` compiler, static provenance/capability verifier, `Portal DBSP` compiler, runtime, and CLI (`axia`). |
| [`axia_forge/`](axia_forge/) | **Anti-Crash LocalForge:** `StreamingSafetensorsReader` (`seek/readinto`), `SystemRAMWatchdog`, FP16 `SC-SLBF-Delta`, 0-MUL `SurgicalTier0`, `Full-NullAblate-CoT`. |
| [`axia_engine/`](axia_engine/) | **0-MUL Engines:** `KimiV65HybridEngine` (`.axpkg-v6.5` Split), `MX4Engine`, AVX2 (`csrc/`) &amp; Vega 7 WGSL (`shaders/`), `StorageLayout`, `ChronoBoot`, `@excelencia`. |
| [`aria/`](aria/) | **Aria Studio (100% `.ax`):** [`aria_desktop.ax`](aria/app/aria_desktop.ax), [`aria_studio.ax`](aria/ui/aria_studio.ax), [`agente_aria.ax`](aria/core/agente_aria.ax), Threads, Duet, Mesh, `RepoEngineer`, plugins &amp; tests. |
| [`axia_connectors/`](axia_connectors/) | Windows DPAPI vault (`Segredo<T>`), GitHub, SonarCloud (`OraculoSARIF`), and pluggable registry. |
| [`axia_mesh/`](axia_mesh/) | `MLS-Diode` encrypted transport (X25519 + BLAKE3 + ChaCha20-Poly1305) with rate-limiting and persisted identity. |
| [`axia_native/`](axia_native/) | Self-hosting DDC compiler (`Stage1 == Stage2`, `EXP-030`) and `PolyΔ` Q24.8 (`EXP-031`). |
| [`docs/`](docs/manifesto.md) · [`scripts/`](scripts/) | Manifesto, formal theory (`01`–`12`), audit reports, Release Notes, [`run_all_tests.py`](scripts/run_all_tests.py), and [`check_readme_links.py`](scripts/check_readme_links.py). |

---

## 📜 Release Archive

<details>
<summary><b>v0.6.6 — Operation Total Hardening (<code>EXP-036</code>) · <code>docs/RELEASE_NOTES_v0.6.6.md</code></b></summary>

- Real streaming `Safetensors` forge (`weight_map`, BLAKE3 `--resume`, zero synthetic fallback, `--ablate off`), integrated `MX4Engine` (`axia_mx4_0mul`) ≤ 200 MiB, 0-MUL `GatedDSATop2048`, non-blocking Portal lock (`/api/status < 50 ms`), persistent DBSP, real `ChronoBoot` restore, real CIM NVMe/SATA, Mesh lockout.
- `forge-local-k31` supports `--layers 19-23` and `--storage-mode split`. Full notes: [`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md).

</details>

<details>
<summary><b>v0.6.5 → v0.4.0-alpha — Prior Releases</b></summary>

- **`v0.6.5`** ([notes](docs/RELEASE_NOTES_v0.6.5.md)): LocalForge Split 72 GiB, `MXFP6/T-CSD` 0-MUL, Free Multi-SSD Storage (`EXP-035` 8/8).
- **`v0.6.4`** ([notes](docs/RELEASE_NOTES_v0.6.4.md)): DPAPI Vault, GitHub/SonarCloud connectors, `RepoEngineer`, Proactive Radar (`EXP-034`).
- **`v0.6.3`** ([notes](docs/RELEASE_NOTES_v0.6.3.md)): `G_rms`, `DFlash2` (`EXP-032`), `Axia-Mesh` MLS-Diode (`EXP-033`).
- **`v0.6.2`** ([notes](docs/RELEASE_NOTES_v0.6.2.md)), **`v0.6.1`** ([notes](docs/RELEASE_NOTES_v0.6.1.md)), **`v0.6.0-alpha`** ([notes](docs/RELEASE_NOTES_v0.6.0-alpha.md)), **`v0.5.0-alpha`** ([notes](docs/RELEASE_NOTES_v0.5.0-alpha.md)), **`v0.4.1-alpha`** ([notes](docs/RELEASE_NOTES_v0.4.1-alpha.md)), **`v0.4.0-alpha`** ([notes](docs/RELEASE_NOTES_v0.4.0-alpha.md)).

</details>

<p align="center">
  <sub>Axia · Aria Studio · ΔΦ Calculus — 0-MUL, formal provenance, local-first engineering, and reproducible science.</sub>
</p>

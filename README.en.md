<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-ACTIVE-D97757?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**A 0-MUL cognitive programming language with formal provenance and declarative UI — and Mako Studio (formerly Aria Studio), its local-first autonomous desktop ecosystem written 100% in Axia.**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.3.md"><img src="https://img.shields.io/badge/Release-v0.7.3-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.3"></a>
  <a href="experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--039-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-039 3/3 PASS"></a>
  <a href="experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--038-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-038 3/3 PASS"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Axia%20Updates-Language%20%26%20Engine%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Axia Updates"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Mako%20Updates-Mako%20Studio%20%26%20Chrome%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Mako Updates"></a>
</p>

</div>

---

## 🚀 Spotlight — v0.7.0: Mako Browser Study, Editorial HUD & GameSense (`EXP-038`)

> **Full 4-language release notes:** [`docs/RELEASE_NOTES_v0.7.0.md`](docs/RELEASE_NOTES_v0.7.0.md) · **Audited proof:** [`EXP-038 run_01`](experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md)

| Pillar | v0.7.0 Implementation | Audited Evidence (`EXP-038`) |
| :--- | :--- | :--- |
| **Isolated Visible Browser** | [`AriaBrowserAgent`](axia_research/browser_agent.py) via CDP: dedicated `browser_profile_aria`, `--disable-gpu`, `SW_SHOWNOACTIVATE`, zero `bring_to_front`, `MAX_TABS = 2`, `TaintGuard`, Clean-Room UI inspection | `max_observed_tabs = 2` · `0` personal cookies · `5/5` injections blocked · `source_code_copied = False` |
| **Mako Research HUD** | [`hud_extension/`](axia_research/hud_extension/) (Manifest V3) + [`HudWebSocketServer`](axia_research/hud_ws_server.py) on `127.0.0.1` (`#141413` / `#F5F2EB` / `#D97757`) | Max WS latency **`< 1 ms`** (`< 250 ms`) · `hud.css` `@excelencia` PASS |
| **`GameSense` Governor** | [`GameSenseGovernor`](axia_engine/gamesense_governor.py): `Turbo` (`>10m` idle, `4T`, `<=70%` RAM) · `Moderado` (`2-3T`, `<=55%` RAM) · `Modo Jogo` (`1-2T`, `IDLE`, `<350 MiB`, cooperative pause + `30 s` cooldown) | Game-mode RSS **`~42 MiB`** (`< 350 MiB`) · cooperative pause &amp; auto-resume verified |
| **Procedural Memory &amp; `@excelencia v2`** | [`KnowledgeStore`](axia_research/knowledge_store.py) + [`excelencia_audit.py`](axia_engine/excelencia_audit.py): `dossiers/` &amp; `playbooks/` in `Verbatim-Δ` + BLAKE3 `DBSP` | Verified BLAKE3 DBSP chain · learned rule blocks slop &amp; passes clean UI |

---

## 🧭 Architecture

```mermaid
flowchart LR
    subgraph STUDIO["Mako Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · 2 Themes · SSE"]
        CORE["agente_aria.ax + registro.ax<br/>Threads · Duet · Mesh · Connectors"]
        UI <--> CORE
    end

    subgraph RESEARCH["Mako Browser Study & GameSense (v0.7.0)"]
        BR["Isolated Visible Browser<br/>--disable-gpu · MAX_TABS=2 · TaintGuard"]
        HUD["Mako Research HUD<br/>WS 127.0.0.1 &lt; 250 ms"]
        GS["GameSense Governor<br/>Turbo · Moderado · Modo Jogo"]
        KS["KnowledgeStore<br/>Dossiers · Playbooks · DBSP · @excelencia v2"]
        BR <--> HUD
        GS --> HUD
        BR --> KS
    end

    subgraph ENGINE["Hybrid Engines (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65<br/>LocalForge Split 72 GiB"]
        MX4["axia_mx4_0mul<br/>AVX2 + Vega 7 WGSL"]
        GGUF["llama_gguf<br/>Lazy System 2"]
    end

    CORE <--> KS
    CORE <--> GS
    CORE <--> KIMI
    CORE <--> MX4
    CORE <--> GGUF
```

---

## ⚡ Quickstart

```powershell
pip install -e ".[desktop]"
mako app   # legacy `aria app` alias preserved

# Anti-Crash Split Forge (NVMe+SATA 72 GiB, --ablate off)
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>

# Static verification & full isolated test suite
axia check aria/app/aria_desktop.ax
python scripts/run_all_tests.py
```

---

## 📊 Audited Scoreboard &amp; Release Archive

| Experiment | Release | Verified Result | Report |
| :--- | :---: | :--- | :--- |
| **`EXP-039`** | `v0.7.1` | **3/3 PASS** · Timed 4-phase Lab + Anti-Zombie · 3/3 slop rejected · Worktree Eyes Gate + ChronoBoot rollback | [`conclusao.md`](experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md) |
| **`EXP-038`** | `v0.7.0` | **3/3 PASS** · Visible browser `<=2` tabs · WS `< 1 ms` · Game-mode RSS `~42 MiB` | [`conclusao.md`](experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md) |
| **`EXP-037`** | `v0.6.7` | **3/3 PASS** · Zero-mmap `seek/readinto` · 75% RAM Watchdog · Kimi RSS `50.86 MiB` | [`conclusao.md`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md) |
| **`EXP-036`** | `v0.6.6` | **3/3 PASS** · Real streaming forge · `MX4Engine ≤ 200 MiB` · `/api/status < 50 ms` | [`conclusao.md`](experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md) |
| **`EXP-035`** | `v0.6.5` | **8/8 PASS** · Split 72 GiB · MXFP6/T-CSD 0-MUL · Free Multi-SSD Storage | [`conclusao.md`](experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) |

<details>
<summary><b>Release Archive (v0.6.7 → v0.4.0-alpha)</b></summary>

- **`v0.6.7`** ([`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md)) · **`v0.6.6`** ([`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md), `forge-local-k31` `--layers 19-23` `--storage-mode split`) · **`v0.6.5`** ([`docs/RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md)) · **`v0.6.4`** ([`docs/RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md)) · **`v0.6.3`** ([`docs/RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md)) · **`v0.6.2`** ([`docs/RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md)) · **`v0.6.1`** ([`docs/RELEASE_NOTES_v0.6.1.md`](docs/RELEASE_NOTES_v0.6.1.md)) · [`docs/manifesto.md`](docs/manifesto.md) · [`experimentos/README.md`](experimentos/README.md).

</details>

<p align="center">
  <sub>Axia · Mako Studio · ΔΦ Calculus — 0-MUL, formal provenance, local-first engineering, and reproducible science.</sub>
</p>

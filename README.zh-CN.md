<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%BD%93%E5%89%8D-D97757?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**基于 0-MUL 算术、形式化溯源与声明式 UI 的认知编程语言——以及 100% 由 Axia 构建的本地优先自主桌面生态 Mako Studio（原 Aria Studio）。**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.3.md"><img src="https://img.shields.io/badge/Release-v0.7.3-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.3"></a>
  <a href="experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--039-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-039 3/3 PASS"></a>
  <a href="experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--038-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-038 3/3 PASS"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Axia%20%E6%9B%B4%E6%96%B0-%E8%AF%AD%E8%A8%80%E4%B8%8E%E5%BC%95%E6%93%8E%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Axia Updates"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Mako%20%E6%9B%B4%E6%96%B0-Mako%20Studio%20%E4%B8%8E%20Chrome%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Mako Updates"></a>
</p>

</div>

---

## 🚀 v0.7.0 亮点 — Mako 可视化研究浏览器、HUD 悬浮层与 GameSense (`EXP-038`)

> **完整四语发布说明：** [`docs/RELEASE_NOTES_v0.7.0.md`](docs/RELEASE_NOTES_v0.7.0.md) · **科学审计：** [`EXP-038 run_01`](experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md)

| 模块 | v0.7.0 实现 | `EXP-038` 实测结果 |
| :--- | :--- | :--- |
| **隔离可视化浏览器** | [`AriaBrowserAgent`](axia_research/browser_agent.py)：独立配置目录、`--disable-gpu`、零 `bring_to_front`、`MAX_TABS = 2`、`TaintGuard`、Clean-Room UI 审计 | 最多 `2` 标签页 · `0` 个人 Cookie · `5/5` 注入拦截 |
| **Mako Research HUD** | [`hud_extension/`](axia_research/hud_extension/) + [`HudWebSocketServer`](axia_research/hud_ws_server.py) (`127.0.0.1`) 暖暗编辑风 | WS 延迟 **`< 1 ms`** (`< 250 ms`) · `@excelencia` 通过 |
| **`GameSense` 三档治理** | [`GameSenseGovernor`](axia_engine/gamesense_governor.py)：`Turbo` / `Moderado` / `Modo Jogo (< 350 MiB)` 协作暂停与 30 秒自动恢复 | 游戏模式 RSS **`~42 MiB`** · 自动暂停与恢复验证通过 |
| **过程记忆 &amp; `@excelencia v2`** | [`KnowledgeStore`](axia_research/knowledge_store.py)：Dossiês + Playbooks 写入 `Verbatim-Δ` + `DBSP` BLAKE3 并动态扩展规则 | DBSP 链完整 · 动态规则精准拦截低质代码 |

---

## 🧭 系统架构

```mermaid
flowchart LR
    subgraph STUDIO["Mako Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · SSE"]
        CORE["agente_aria.ax + registro.ax"]
        UI <--> CORE
    end

    subgraph RESEARCH["Mako Research & GameSense (v0.7.0)"]
        BR["隔离浏览器 (--disable-gpu · MAX_TABS=2)"]
        HUD["Mako Research HUD (WS &lt; 250 ms)"]
        GS["GameSense (Turbo / Moderado / Modo Jogo)"]
        KS["KnowledgeStore (Verbatim-Δ · DBSP · @excelencia v2)"]
        BR <--> HUD
        GS --> HUD
        BR --> KS
    end

    subgraph ENGINE["混合引擎 (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65 (Split 72 GiB)"]
        MX4["axia_mx4_0mul (AVX2 + Vega 7)"]
    end

    CORE <--> KS
    CORE <--> GS
    CORE <--> KIMI
    CORE <--> MX4
```

---

## ⚡ 快速开始

```powershell
pip install -e ".[desktop]"
mako app

python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>
python scripts/run_all_tests.py
```

<details>
<summary><b>历史实验与版本归档（v0.6.7 → v0.4.0-alpha）</b></summary>

- **`v0.6.7`** (`EXP-037`): [`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md)
- **`v0.6.6`** (`EXP-036`): [`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md) — `forge-local-k31` 兼容 `--layers 19-23` 与 `--storage-mode split`
- **`v0.6.5`** (`EXP-035`): [`docs/RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md) · **`v0.6.4`**: [`docs/RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md) · **`v0.6.3`**: [`docs/RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md) · **`v0.6.2`**: [`docs/RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md) · **`v0.6.1`**: [`docs/RELEASE_NOTES_v0.6.1.md`](docs/RELEASE_NOTES_v0.6.1.md) · [`docs/manifesto.md`](docs/manifesto.md) · [`experimentos/README.md`](experimentos/README.md)

</details>

<p align="center">
  <sub>Axia · Mako Studio · ΔΦ 演算 — 0-MUL、形式化溯源、本地优先工程与可复现科学。</sub>
</p>

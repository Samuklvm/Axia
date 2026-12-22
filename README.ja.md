<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E8%A1%A8%E7%A4%BA%E4%B8%AD-D97757?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**0-MUL 演算・形式的プロベナンス・宣言的 UI を備えた認知プログラミング言語と、100% Axia で構築された自律型ローカルファースト環境 Mako Studio（旧 Aria Studio）。**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.1.md"><img src="https://img.shields.io/badge/Release-v0.7.1-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.1"></a>
  <a href="experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--039-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-039 3/3 PASS"></a>
  <a href="experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--038-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-038 3/3 PASS"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Axia%20%E6%9C%80%E6%96%B0%E6%83%85%E5%A0%B1-%E8%A8%80%E8%AA%9E%20%26%20%E3%82%A8%E3%83%B3%E3%82%B8%E3%83%B3%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Axia Updates"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Mako%20%E6%9C%80%E6%96%B0%E6%83%85%E5%A0%B1-Mako%20Studio%20%26%20Chrome%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Mako Updates"></a>
</p>

</div>

---

## 🚀 v0.7.0 ハイライト — Mako Browser Study、HUD オーバーレイ & GameSense (`EXP-038`)

> **4言語リリースノート:** [`docs/RELEASE_NOTES_v0.7.0.md`](docs/RELEASE_NOTES_v0.7.0.md) · **科学監査レポート:** [`EXP-038 run_01`](experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md)

| 柱 | v0.7.0 実装 | `EXP-038` 実測結果 |
| :--- | :--- | :--- |
| **隔離・可視ブラウザ** | [`AriaBrowserAgent`](axia_research/browser_agent.py): 専用プロファイル、`--disable-gpu`、`bring_to_front` ゼロ、`MAX_TABS = 2`、`TaintGuard`、Clean-Room UI 監査 | 最大 `2` タブ · 個人 Cookie `0` · インジェクション `5/5` 防御 |
| **Mako Research HUD** | [`hud_extension/`](axia_research/hud_extension/) + [`HudWebSocketServer`](axia_research/hud_ws_server.py) (`127.0.0.1`) | WS 遅延 **`< 1 ms`** (`< 250 ms`) · `@excelencia` 合格 |
| **`GameSense` ガバナー** | [`GameSenseGovernor`](axia_engine/gamesense_governor.py): `Turbo` / `Moderado` / `Modo Jogo (< 350 MiB)` 協調停止 & 30 秒自動再開 | ゲーム時 RSS **`~42 MiB`** · 協調一時停止と自動再開を検証 |
| **手続き記憶 &amp; `@excelencia v2`** | [`KnowledgeStore`](axia_research/knowledge_store.py): Dossiês + Playbooks (`Verbatim-Δ` + `DBSP` BLAKE3) による動的ルール進化 | DBSP チェーン検証済 · 学習ルールがスロップを検出 |

---

## 🧭 アーキテクチャ

```mermaid
flowchart LR
    subgraph STUDIO["Mako Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · SSE"]
        CORE["agente_aria.ax + registro.ax"]
        UI <--> CORE
    end

    subgraph RESEARCH["Mako Research & GameSense (v0.7.0)"]
        BR["隔離ブラウザ (--disable-gpu · MAX_TABS=2)"]
        HUD["Mako Research HUD (WS &lt; 250 ms)"]
        GS["GameSense (Turbo / Moderado / Modo Jogo)"]
        KS["KnowledgeStore (Verbatim-Δ · DBSP · @excelencia v2)"]
        BR <--> HUD
        GS --> HUD
        BR --> KS
    end

    subgraph ENGINE["ハイブリッドエンジン (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65 (Split 72 GiB)"]
        MX4["axia_mx4_0mul (AVX2 + Vega 7)"]
    end

    CORE <--> KS
    CORE <--> GS
    CORE <--> KIMI
    CORE <--> MX4
```

---

## ⚡ クイックスタート

```powershell
pip install -e ".[desktop]"
mako app

python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>
python scripts/run_all_tests.py
```

<details>
<summary><b>過去リリースアーカイブ（v0.6.7 → v0.4.0-alpha）</b></summary>

- **`v0.6.7`** (`EXP-037`): [`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md)
- **`v0.6.6`** (`EXP-036`): [`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md) — `forge-local-k31` (`--layers 19-23`, `--storage-mode split`)
- **`v0.6.5`** (`EXP-035`): [`docs/RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md) · **`v0.6.4`**: [`docs/RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md) · **`v0.6.3`**: [`docs/RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md) · **`v0.6.2`**: [`docs/RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md) · **`v0.6.1`**: [`docs/RELEASE_NOTES_v0.6.1.md`](docs/RELEASE_NOTES_v0.6.1.md) · [`docs/manifesto.md`](docs/manifesto.md) · [`experimentos/README.md`](experimentos/README.md)

</details>

<p align="center">
  <sub>Axia · Mako Studio · ΔΦ 計算 — 0-MUL、形式的プロベナンス、ローカルファースト工学、再現可能な科学。</sub>
</p>

<!-- lang:pt -->
# Axia & Mako Studio v0.7.0 — Mako Browser Study, Overlay HUD Editorial, GameSense & Memória Procedimental (`EXP-038`)

> **Nova identidade:** a antiga Aria Studio evolui para **Mako Studio** (IA **Mako**), mantendo a linguagem **Axia (`.ax`)**, a CLI `mako` (com retrocompatibilidade `aria`) e toda a base científica anterior (`LocalForge`, `EXP-035`, `EXP-036`, `EXP-037`).

## Principais Novidades
- **Navegador de Pesquisa Isolado e Visível (`axia_research/browser_agent.py`):** perfil 100% dedicado (`ARIA_DATA_DIR/browser_profile_aria`), zero acesso a cookies pessoais, `--disable-gpu` (100% da Radeon RX Vega 7 livre para jogos), zero chamadas de `bring_to_front()`, higiene rígida `MAX_TABS = 2`, quarentena `TaintGuard` (`untrusted @ io.web`) e inspeção *Clean-Room* de UI sem copiar código-fonte proprietário.
- **Extensão Local `Mako Research HUD` (`axia_research/hud_extension/`, `axia_research/hud_ws_server.py`):** overlay editorial escuro quente (`#141413` / `#F5F2EB` / `#D97757`, aprovado no `@excelencia`) conectado via WebSocket local `127.0.0.1` (`< 250 ms`), exibindo cronômetro, fase, URL, notas vivas, status de sandbox e marcha do hardware.
- **Governador Automático `GameSense` (`axia_engine/gamesense_governor.py`):** 3 marchas automáticas (`Turbo` > 10 min ocioso até 4T `<= 70%` RAM, `Moderado` 2–3T `<= 55%` RAM, `Modo Jogo` 1–2T `IDLE` `< 350 MiB` com pausa cooperativa e retomada automática `30 s` após fechar o jogo).
- **Memória Procedimental Persistente (`axia_research/knowledge_store.py`) + `@excelencia v2`:** Dossiês e Playbooks em `ARIA_DATA_DIR/knowledge/` indexados em `Verbatim-Δ` + `DBSP` BLAKE3, com evolução dinâmica de regras verificáveis no auditor `@excelencia`.
- **Evidência Científica (`EXP-038`, 3/3 PASS):** navegador visível real `<= 2` abas, `0` vazamento pessoal, latência WS `< 1 ms (< 250 ms)`, RSS Modo Jogo `< 350 MiB`, cadeia DBSP BLAKE3 íntegra.
<!-- /lang:pt -->

<!-- lang:en -->
# Axia & Mako Studio v0.7.0 — Mako Browser Study, Editorial HUD Overlay, GameSense & Procedural Memory (`EXP-038`)

> **Rebrand:** Aria Studio is now **Mako Studio** (AI **Mako**), preserving the **Axia (`.ax`)** language, the `mako` CLI (`aria` kept as alias), and full scientific lineage (`LocalForge`, `EXP-035`, `EXP-036`, `EXP-037`).

## Highlights
- **Isolated Visible Research Browser (`axia_research/browser_agent.py`):** dedicated profile (`ARIA_DATA_DIR/browser_profile_aria`), zero personal cookie access, `--disable-gpu`, zero `bring_to_front()` calls, strict `MAX_TABS = 2`, `TaintGuard` (`untrusted @ io.web`), and Clean-Room UI inspection.
- **`Mako Research HUD` Local Extension (`axia_research/hud_extension/`, `axia_research/hud_ws_server.py`):** warm dark editorial overlay (`#141413` / `#F5F2EB` / `#D97757`, `@excelencia` verified) fed over local `127.0.0.1` WebSocket (`< 250 ms`).
- **Automatic `GameSense` Governor (`axia_engine/gamesense_governor.py`):** 3 gears (`Turbo` > 10m idle 4T `<= 70%` RAM, `Moderado` 2–3T `<= 55%` RAM, `Modo Jogo` 1–2T `IDLE` `< 350 MiB` with cooperative pause and automatic `30 s` resume).
- **Persistent Procedural Memory (`axia_research/knowledge_store.py`) + `@excelencia v2`:** Dossiers and Playbooks indexed in `Verbatim-Δ` + BLAKE3 `DBSP` proposing live verifiable `@excelencia` rules.
- **Audited Proof (`EXP-038`, 3/3 PASS):** real visible browser `<= 2` tabs, `< 1 ms` HUD WS latency, `< 350 MiB` game-mode RSS, verified BLAKE3 DBSP chain.
<!-- /lang:en -->

<!-- lang:zh-CN -->
# Axia & Mako Studio v0.7.0 — 可视化研究浏览器、HUD 悬浮层、GameSense 与过程记忆 (`EXP-038`)

> **品牌升级：** 原 Aria Studio 正式更名为 **Mako Studio**（AI **Mako**），保留 **Axia (`.ax`)** 语言、`mako`/`aria` 双命令及完整实验谱系（`LocalForge`、`EXP-035`、`EXP-036`、`EXP-037`）。

## 核心特性
- **隔离可视化研究浏览器 (`axia_research/browser_agent.py`)：** 独立配置目录、`--disable-gpu`、零 `bring_to_front()`、`MAX_TABS = 2`、`TaintGuard` 隔离与 Clean-Room UI 度量。
- **`Mako Research HUD` 本地扩展与 WebSocket (`< 250 ms`)：** 暖暗编辑风界面（`#141413` / `#F5F2EB` / `#D97757`），通过 `@excelencia` 审核。
- **`GameSense` 硬件三档治理 (`axia_engine/gamesense_governor.py`)：** `Turbo` / `Moderado` / `Modo Jogo (< 350 MiB)` 协作暂停与 30 秒自动恢复。
- **持久化过程记忆 (`Verbatim-Δ` + `DBSP` BLAKE3) 与动态 `@excelencia` 规则 (`EXP-038`, 3/3 PASS)。**
<!-- /lang:zh-CN -->

<!-- lang:ja -->
# Axia & Mako Studio v0.7.0 — 可視リサーチブラウザ、HUD オーバーレイ、GameSense & 手続き記憶 (`EXP-038`)

> **ブランド刷新:** 旧 Aria Studio は **Mako Studio**（AI **Mako**）へ進化し、**Axia (`.ax`)** 言語、`mako`/`aria` CLI、および既存の科学基盤（`LocalForge`, `EXP-035`, `EXP-036`, `EXP-037`）を継承します。

## ハイライト
- **隔離・可視リサーチブラウザ (`axia_research/browser_agent.py`):** 専用プロファイル、`--disable-gpu`、`bring_to_front()` ゼロ、`MAX_TABS = 2`、`TaintGuard`、`Clean-Room` UI 計測。
- **`Mako Research HUD` 拡張機能 & ローカル WebSocket (`< 250 ms`):** 温かみのあるダークエディトリアル UI（`#141413` / `#F5F2EB` / `#D97757`、`@excelencia` 適合）。
- **`GameSense` 3 段階ハードウェアガバナー (`axia_engine/gamesense_governor.py`):** `Turbo` / `Moderado` / `Modo Jogo (< 350 MiB)` の協調一時停止と 30 秒自動再開。
- **永続手続き記憶 (`Verbatim-Δ` + `DBSP` BLAKE3) と動的 `@excelencia` ルール進化 (`EXP-038`, 3/3 PASS)。**
<!-- /lang:ja -->

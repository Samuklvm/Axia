# Axia & Mako Studio — Release Notes `v0.7.4`

> **Idiomas / Languages / 语言 / 言語:** [Português (BR)](#-português-br) · [English](#-english) · [中文 (简体)](#-中文-简体) · [日本語](#-日本語)

---

<!-- lang:pt -->
## 🇧🇷 Português (BR)

### ✨ Mako Studio `v0.7.4` — Atualização Automática em 1 Clique na Interface & Migração 100% Mako
- **Sistema de atualização automática direto pela interface (zero downloads manuais no GitHub):**
  - Verificação silenciosa automática no boot (`GET /api/update/check`) com badge discreto **Atualização disponível** no rodapé da barra lateral, modal multilíngue de novidades e card dedicado em **Configurações → Geral & Aparência**.
  - Botão **Atualizar agora (1 clique)** (`POST /api/update/apply`): baixa o `Axia-Mako-Setup-v*.exe` oficial direto da Release, valida criptograficamente o `SHA-256` contra `SHA256SUMS.txt`, extrai e instala em segundo plano **sem janela CMD piscando** e **reabre o Mako Studio atualizado automaticamente**.
- **Migração 100% Mako no repositório e na máquina instalada:**
  - Toda a estrutura de pastas, arquivos, módulos, testes, ícones e identificadores foi unificada em `mako/` (`mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`, `mako/core/agente_mako.ax`, `mako/core/mako_duet.ax`, `mako/tests/`, `docs/mako/`, `scripts/installer_launcher_mako.c`), mantendo **`Axia`** intacta como a linguagem de programação e compilador e preservando integralmente `experimentos/EXP-001..036/resultados/`.
- **Base científica contínua (`EXP-035`–`EXP-039` + LocalForge C99 AVX2 Zero-Perda):**
  - Mantém o seletor nativo **`Mako obl 1.0`** (`Kimi-K3.1-Pro-OBLITERATED`, saída/raciocínio/arquivos sem limites de tokens), Modo Estudo reforçado com verificação cruzada e LocalForge C99 AVX2+FMA+F16C `~18–20×` com `0%` de perda.
<!-- /lang:pt -->

---

<!-- lang:en -->
## 🇺🇸 English

- **1-Click In-App Auto-Updater (No Manual GitHub Downloads):** silent startup update check, sidebar update pill, dedicated *Settings → General* update card, 4-language changelog modal, and 1-click **Update Now** that downloads the official `Axia-Mako-Setup-v*.exe`, verifies `SHA-256` against `SHA256SUMS.txt`, silently extracts & installs with zero flashing CMD windows, and automatically relaunches the updated **Mako Studio**.
- **100% Mako Codebase & Machine Unification:** all folders, files, modules, icons, tests, and identifiers unified cleanly under `mako/` while keeping **`Axia`** as the programming language/compiler and preserving `experimentos/EXP-001..036/resultados/`.
- **Continuous Scientific Foundation (`EXP-035`–`EXP-039` + Zero-Loss C99 AVX2 LocalForge):** preserves native **`Mako obl 1.0`** discovery, unlimited output/thinking/files, reinforced Study Mode, and `~18–20×` zero-loss LocalForge compression.
<!-- /lang:en -->

---

<!-- lang:zh-CN -->
## 🇨🇳 中文 (简体)

- **界面内一键自动更新（无需再手动前往 GitHub 下载）：** 启动静默检测新版本、侧边栏底部更新徽章、设置页专属更新卡片以及一键更新按钮——自动下载官方 `Axia-Mako-Setup-v*.exe`、校验 `SHA-256`、后台静默安装（零 CMD 闪烁）并自动重启至新版 **Mako Studio**。
- **仓库与本机全面统一为 Mako：** 全部目录、文件、模块、图标、测试与标识符彻底迁移至 `mako/`，保留 **`Axia`** 作为编程语言与编译器，同时完整保留 `experimentos/EXP-001..036/resultados/`。
- **延续 `EXP-035`–`EXP-039` 与 LocalForge 零损引擎：** 完整保留 **`Mako obl 1.0`**、无上限输出/思考/文件生成、强化研究模式及 `~18–20×` 零损压缩引擎。
<!-- /lang:zh-CN -->

---

<!-- lang:ja -->
## 🇯🇵 日本語

- **アプリ内ワンクリック自動アップデート（GitHub 手動ダウンロード不要）：** 起動時バックグラウンド更新チェック、サイドバー下部バッジ、設定画面の更新カード、4言語リリースノートに加え、公式 `Axia-Mako-Setup-v*.exe` の取得・`SHA-256` 検証・CMD 点滅ゼロのサイレント導入・自動再起動までを 1 クリックで完結します。
- **リポジトリおよび端末全体の完全 Mako 統一：** 全フォルダ・ファイル・モジュール・アイコン・テストを `mako/` へ統一し、プログラミング言語 **`Axia`** と `experimentos/EXP-001..036/resultados/` を完全に保持しました。
- **`EXP-035`–`EXP-039` & LocalForge ゼロ劣化基盤の継承：** **`Mako obl 1.0`** 自動表示、トークン上限撤廃、強化版スタディモード、`~18–20×` ゼロ劣化 LocalForge を継続提供します。
<!-- /lang:ja -->

# Axia & Mako Studio — Release Notes `v0.7.2`

> **Idiomas / Languages / 语言 / 言語:** [Português (BR)](#-português-br) · [English](#-english) · [中文 (简体)](#-中文-简体) · [日本語](#-日本語)

---

## 🇧🇷 Português (BR)

### ✨ Mako Studio `v0.7.2` — Experiência Claude Desktop, Projetos & Zero CMD Piscando
- **Barra lateral idêntica ao Claude:**
  - Paleta escura refinada (`#191919` / `#1F1F1F` / `#303030`) com destaque de hover `#FFFFFF13`, ativo `#FFFFFF26` e acento Ciano Mako.
  - Cabeçalho superior com botão recolher à esquerda (`Ctrl+B` / `Ctrl+Shift+S`), marca serifada **Mako** e alternador segmentado **Chat | Código**.
  - **Hover + fade suave (`22px`) + botão `•••` e menu de contexto (botão direito)** em **todos os itens** (`Fixados`, `Projeto Axia` e `Recentes`), mantendo a linha destacada enquanto o menu está aberto.
  - Menu estilo Claude (`14px` de raio, atalhos `P` Fixar/Desafixar, `R` Mudar o nome, `A` Resolver, `⌫` Apagar em vermelho).
  - **`Fixados` dinâmico:** chats fixados sobem imediatamente para `Fixados` e projetos fixados podem ser desafixados da barra lateral.
  - Botão `+` rápido no hover de **Projetos**.
- **Compositor e Chat estilo Claude:**
  - Card elevado (`#303030`, `14px` de raio), botão enviar compacto (`28x28`, `8px` de raio) que acende ao digitar e barra inferior com `Projeto`, `Eng: Manual`, **Modelo + Esforço combinados** e `Permissão`.
  - Título do chat clicável no topo (renomear rápido) + botão `•••` ao lado + botão flutuante **Ir para o fim (`↓`)** ao rolar para cima.
  - **Markdown completo:** blocos de código com cabeçalho de linguagem + botão `Copiar` no hover, tabelas planas, citações (`>`), listas ordenadas, itálico e tachado.
  - **Editar e reenviar** real em mensagens do usuário (`/api/edit_resend`) e página **Recentes** com busca instantânea + botões `Fixar`, `Renomear` e `Excluir`.
- **CRUD completo de Projetos & Threads:** criar, arquivar/restaurar e excluir projetos (`POST /api/projects`, `/archive`, `/delete`) e renomear/fixar/desafixar/resolver/apagar threads (`/api/threads/{id}/manage`, `/delete`).
- **Zero janelas CMD piscando:** `CREATE_NO_WINDOW` aplicado em todos os subprocessos de background (`git`, `gh`, `powershell`, `llama-server`, `ffmpeg`).
- **Forja Anti-Crash (endurecimento térmico):** trava automática de `OPENBLAS_NUM_THREADS`/`OMP_NUM_THREADS`, afinidade em núcleos físicos, prioridade `BELOW_NORMAL` e respiro térmico no SVD T-CSD.

---

## 🇺🇸 English

- **Claude Desktop-grade Sidebar & Hover Mechanics:** dark surface hierarchy (`#191919` / `#1F1F1F` / `#303030`), `Chat | Code` header toggle, smooth 22px right-edge text fade mask on hover, persistent row highlight while `•••` or right-click menus are open, keyboard shortcut hints (`P`, `R`, `A`, `⌫`, `Ctrl+B`), dynamic `Pinned` section (chats & projects), and full hover actions on project threads.
- **Refined Composer & Active Chat:** elevated composer card, bottom chin with combined Model + Effort selector, inline clickable chat title + `•••` menu, floating scroll-to-bottom button, real edit-and-resend, searchable `Recents`, and full Markdown rendering (tables, blockquotes, ordered lists, code blocks with hover `Copy`).
- **Full Projects & Threads CRUD + Zero Flashing CMD Windows:** complete create/archive/delete for projects and rename/pin/unpin/resolve/delete for threads, plus `CREATE_NO_WINDOW` across all background subprocesses and thermal/OpenBLAS hardening for local Kimi forging.

---

## 🇨🇳 中文 (简体)

- **Claude Desktop 级侧边栏与悬停交互：** 全新深色表面层级（`#191919` / `#1F1F1F` / `#303030`）、顶部 `Chat | Code` 切换、悬停 22px 右缘文字渐变遮罩与 `•••`/右键菜单（菜单打开时保持高亮，带 `P`/`R`/`A`/`⌫` 快捷键提示）、动态“已固定”分组以及项目线程完整悬停操作。
- **清爽输入区与完整 Markdown：** 组合模型+推理强度选择器、顶部可点击重命名标题与 `•••` 菜单、回到底部悬浮按钮、完整 Markdown 表格/引用/代码块悬停复制、以及带实时搜索的“最近对话”页。
- **项目与线程完整 CRUD + 零 CMD 闪烁：** 修复项目创建/归档/删除与线程管理，为全部后台子进程补全 `CREATE_NO_WINDOW`，并强化本地 Kimi 锻造的 OpenBLAS/热控安全。

---

## 🇯🇵 日本語

- **Claude Desktop 準拠のサイドバーとホバー操作：** ダークサーフェス設計（`#191919` / `#1F1F1F` / `#303030`）、`Chat | Code` 切替、22px テキストフェードマスク付き `•••`・右クリックメニュー（メニュー表示中もハイライト維持、`P`/`R`/`A`/`⌫` キーヒント付き）、動的ピン留め一覧、スレッド管理メニューを実装。
- **洗練されたコンポーザーと Markdown 描画：** モデル＋推論深度の統合セレクタ、上部タイトルクリックでの名称変更＋`•••`メニュー、最下部ジャンプボタン、Markdown テーブル・引用・ホバーコピー対応コードブロックを追加。
- **プロジェクト CRUD 完成＆CMD 点滅ゼロ：** プロジェクト作成・アーカイブ・削除を完全修正し、全バックグラウンドサブプロセスに `CREATE_NO_WINDOW` を適用、ローカル Kimi 変換の熱制御・OpenBLAS 制限を強化しました。

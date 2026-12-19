# Axia v0.4.1-alpha — Design System GPU-puro, Padrão de Excelência anti-slop e Cérebros Locais

<!-- lang:pt -->
## Português (Brasil)

**v0.4.1-alpha** entrega três frentes: desempenho visual 60–120 FPS, conversa limpa com entregas anti-slop e prova real de modelo aberto no Axia Engine.

### 1. Design System GPU-puro 60–120 FPS (Aria Studio 100% `.ax`)
- Zero `transition: all`; animações restritas a `transform`, `opacity`, `background-color` e `border-color`, com hover tátil `140ms var(--ease-micro)` e `:active { transform: scale(0.97) }`.
- Zero `backdrop-filter: blur(...)` em mensagens, cartões e bolhas durante o scroll; `blur(16px)` somente no Composer Dock, popover `•••`, modal `Ctrl+K` e Gaveta do Inspetor.
- `contain: layout style paint` por mensagem, `@keyframes msgEnter` (`240ms var(--ease-out-expo)`) apenas em mensagens novas, gavetas/Artifacts por `transform: translate3d(100%,0,0) → translate3d(0,0,0)` em `280ms var(--ease-drawer)` (nunca animando `width`/`margin-right`).
- Canvas `Portal-Atmos` a 30 FPS (`33 ms`), pausando durante scroll ativo do chat (debounce `150 ms`) e com gaveta/modal abertos; streaming SSE atualiza somente o nó de texto da última bolha ativa (nunca `innerHTML` do feed inteiro).
- Rodapé da sidebar sempre visível (shell `100vh`, sidebar em coluna flex, lista rolável `flex: 1 1 auto`, rodapé `flex: 0 0 auto` com padding `12px 14px 16px`), cartão Aria `max-width: 760px; border-radius: 16px; padding: 18px 22px`, pílulas da topbar `28px` e scrollbar `5px` transparente em repouso.

### 2. Padrão de Excelência anti-slop (`aria/core/padrao_excelencia.ax`)
- Histórico ao LLM como array estruturado de roles `system/user/assistant`, nunca bloco achatado `Operador:/Aria:`; legado sanitizado nos últimos 6 turnos (remove `Referências de código`, `Auditoria Sheaf`, `Conclusão Sheaf`, `Crítica:` e `[1]..[6]`).
- `code_refs` vira campo estruturado exibido na Linha do Tempo, nunca colado no texto; o recuperador local só roda com pedido explícito de inspeção de código/arquivos do projeto — saudação e conversa geral retornam `code_refs == []`.
- Novo módulo permanente `.ax`: detecção de pedidos de construção (UI/Web/HTML/CSS/`.ax`, Código/Sistemas/Apps, Arquitetura/Planos/Pesquisa; casual inativo), briefing silencioso por domínio (identidade visual, contraste, hierarquia tipográfica, grid 4/8px, conteúdo realista, responsivo, micro-interações GPU-puras e estados completos; código executável sem TODO/pass/esqueleto; métricas e trade-offs em arquitetura) e auditoria que detecta TODO, FIXME, Lorem ipsum, `...resto`, `implemente aqui`, `transition: all` e código truncado.
- Nos níveis Médio..Máximo, problemas disparam no máximo 1 refinamento silencioso com a etapa discreta `Refino de Excelência · OK`, sem vazar `Auditoria:`/`Crítica:`. Documentação: [`docs/aria/padrao_excelencia_anti_slop.md`](docs/aria/padrao_excelencia_anti_slop.md).

### 3. Prova real `Axia-Forge` + `Axia Engine` e Cérebros Locais
- Conversor canônico HF (Llama/Qwen2/Qwen3) → `.axpkg` `axia_engine_v1` com `--codec t3` (T3_DYADIC_LUT nas lineares, Q8 diádico nos embeddings, RMSNorm Q6, `lm_head` empatado) e benchmark com RAM RSS, compressão e auditoria 0-MUL.
- Modelo aberto real convertido em `.cache_models/aria_native_v1.axpkg` (não versionado): **`hf-internal-testing/tiny-random-LlamaForCausalLM`**: **4.27×** de compressão (4.1 MB → 1.0 MB), **137.48 tok/s** (7.27 ms/token), RSS **37.9 MB** (pico **37.9 MB**) e **0 MUL no MatVec** (`mul_in_matvec_functions=0`, `mul_instructions_total=0`).
- Aba Módulos ganha a seção **“Cérebros Locais (.axpkg & Abliterated)”**, listando `.axpkg` prontos em `.cache_models/` e comandos 1-clique para copiar (forjar Qwen2.5-3B-Instruct e Qwen3-4B abliterated com `--codec t3`).
- Registro: `aria/core/registro.ax` mantém os 5 slots e adiciona `anti_slop=padrao_excelencia_v1`.

**Commits:** `2392080` (Bloco 1 — UI GPU-pura 60–120 FPS) · `52ca6d5` (Bloco 2 — `padrao_excelencia.ax`, roles estruturados e `code_refs`) · commit de release `release: v0.4.1-alpha - UI 60-120fps, padrao_excelencia.ax anti-slop, fix roles e prova real Axia Engine`
**Diff completo:** https://github.com/Samuklvm/Axia/compare/v0.4.0-alpha...v0.4.1-alpha
<!-- /lang:pt -->
<!-- lang:en -->
## English

**v0.4.1-alpha** delivers three fronts: 60–120 FPS visual performance, clean conversation with anti-slop deliverables, and a real open-model proof on Axia Engine.

### 1. GPU-pure Design System 60–120 FPS (100% `.ax` Aria Studio)
- Zero `transition: all`; animations restricted to `transform`, `opacity`, `background-color` and `border-color`, with tactile hover `140ms var(--ease-micro)` and `:active { transform: scale(0.97) }`.
- Zero `backdrop-filter: blur(...)` on messages, cards and bubbles during scroll; `blur(16px)` only on the Composer Dock, `•••` popover, `Ctrl+K` modal and Inspector Drawer.
- `contain: layout style paint` per message, `@keyframes msgEnter` (`240ms var(--ease-out-expo)`) only on new messages, drawers/Artifacts via `transform: translate3d(100%,0,0) → translate3d(0,0,0)` in `280ms var(--ease-drawer)` (never animating `width`/`margin-right`).
- `Portal-Atmos` canvas at 30 FPS (`33 ms`), pausing during active chat scroll (debounce `150 ms`) and while a drawer/modal is open; SSE streaming updates only the text node of the last active bubble (never the whole feed's `innerHTML`).
- Sidebar footer always visible (shell `100vh`, flex column sidebar, scrollable list `flex: 1 1 auto`, footer `flex: 0 0 auto` with `12px 14px 16px` padding), Aria card `max-width: 760px; border-radius: 16px; padding: 18px 22px`, topbar pills `28px` and `5px` transparent-at-rest scrollbar.

### 2. Anti-slop Excellence Standard (`aria/core/padrao_excelencia.ax`)
- LLM history as a structured `system/user/assistant` roles array, never a flattened `Operador:/Aria:` block; legacy history sanitized across the last 6 turns (strips `Referências de código`, `Auditoria Sheaf`, `Conclusão Sheaf`, `Crítica:` and `[1]..[6]`).
- `code_refs` becomes a structured field rendered in the Timeline, never glued into the answer text; the local retriever only runs on an explicit request to inspect project code/files — greetings and general conversation return `code_refs == []`.
- New permanent `.ax` module: construction request detection (UI/Web/HTML/CSS/`.ax`, Code/Systems/Apps, Architecture/Plans/Research; casual inactive), silent per-domain briefing (visual identity, contrast, typographic hierarchy, 4/8px grid, realistic content, responsive layout, GPU-pure micro-interactions and complete states; executable code without TODO/pass/skeleton; metrics and trade-offs for architecture) and an audit that detects TODO, FIXME, Lorem ipsum, `...resto`, `implemente aqui`, `transition: all` and truncated code.
- At Medium..Maximum levels, issues trigger at most 1 silent refinement with the discreet step `Refino de Excelência · OK`, never leaking `Auditoria:`/`Crítica:`. Docs: [`docs/aria/padrao_excelencia_anti_slop.md`](docs/aria/padrao_excelencia_anti_slop.md).

### 3. Real `Axia-Forge` + `Axia Engine` proof and Local Brains
- Canonical HF converter (Llama/Qwen2/Qwen3) → `axia_engine_v1` `.axpkg` with `--codec t3` (T3_DYADIC_LUT on linear layers, dyadic Q8 embeddings, Q6 RMSNorm, tied `lm_head`) and benchmark with RAM RSS, compression and 0-MUL audit.
- Real open model converted to `.cache_models/aria_native_v1.axpkg` (not versioned): **`hf-internal-testing/tiny-random-LlamaForCausalLM`**: **4.27×** compression (4.1 MB → 1.0 MB), **137.48 tok/s** (7.27 ms/token), RSS **37.9 MB** (peak **37.9 MB**) and **0 MUL in MatVec** (`mul_in_matvec_functions=0`, `mul_instructions_total=0`).
- Modules tab gains the **“Cérebros Locais (.axpkg & Abliterated)”** section, listing ready `.axpkg` files in `.cache_models/` plus one-click copy commands (forge Qwen2.5-3B-Instruct and Qwen3-4B abliterated with `--codec t3`).
- Registry: `aria/core/registro.ax` keeps the 5 slots and adds `anti_slop=padrao_excelencia_v1`.

**Commits:** `2392080` (Bloco 1 — UI GPU-pura 60–120 FPS) · `52ca6d5` (Bloco 2 — `padrao_excelencia.ax`, roles estruturados e `code_refs`) · commit de release `release: v0.4.1-alpha - UI 60-120fps, padrao_excelencia.ax anti-slop, fix roles e prova real Axia Engine`
**Full diff:** https://github.com/Samuklvm/Axia/compare/v0.4.0-alpha...v0.4.1-alpha
<!-- /lang:en -->
<!-- lang:zh-CN -->
## 中文（简体）

**v0.4.1-alpha** 在三个方面交付：60–120 FPS 视觉性能、带反 slop 交付的干净对话，以及在 Axia Engine 上的真实开放模型验证。

### 1. GPU 纯设计系统 60–120 FPS（100% `.ax` 的 Aria Studio）
- 零 `transition: all`；动画仅限 `transform`、`opacity`、`background-color` 与 `border-color`，触感悬停 `140ms var(--ease-micro)` 和 `:active { transform: scale(0.97) }`。
- 滚动时消息、卡片与气泡零 `backdrop-filter: blur(...)`；`blur(16px)` 仅保留在 Composer Dock、`•••` 弹层、`Ctrl+K` 模态框和检查器抽屉。
- 每条消息 `contain: layout style paint`，仅新消息触发 `@keyframes msgEnter`（`240ms var(--ease-out-expo)`），抽屉/Artifacts 仅用 `transform: translate3d(100%,0,0) → translate3d(0,0,0)`、`280ms var(--ease-drawer)`（绝不动画 `width`/`margin-right`）。
- `Portal-Atmos` 画布 30 FPS（`33 ms`），聊天滚动期间（`150 ms` 防抖）及抽屉/模态框打开时暂停；SSE 流式只更新最后活跃气泡的文本节点（绝不重写整个信息流 `innerHTML`）。
- 侧栏页脚始终可见（`100vh` 外壳、flex 列、列表 `flex: 1 1 auto`、页脚 `flex: 0 0 auto`，内边距 `12px 14px 16px`），Aria 卡片 `max-width: 760px; border-radius: 16px; padding: 18px 22px`，顶栏胶囊 `28px`，滚动条 `5px` 静止时透明。

### 2. 卓越标准 anti-slop（`aria/core/padrao_excelencia.ax`）
- 发送给 LLM 的历史为结构化 `system/user/assistant` 角色数组，绝非扁平的 `Operador:/Aria:` 文本；旧历史仅保留最近 6 轮并清理（移除 `Referências de código`、`Auditoria Sheaf`、`Conclusão Sheaf`、`Crítica:` 与 `[1]..[6]`）。
- `code_refs` 成为时间线中展示的结构化字段，绝不粘进回答文本；本地检索器仅在明确请求检查项目代码/文件时运行——问候与普通对话返回 `code_refs == []`。
- 新的永久 `.ax` 模块：识别构建请求（UI/Web/HTML/CSS/`.ax`、代码/系统/应用、架构/计划/研究；闲聊不激活）、按领域静默注入简报（视觉识别、对比度、字体层级、4/8px 网格、真实内容、响应式、GPU 纯微交互与完整状态；可执行代码无 TODO/pass/骨架；架构需指标与权衡），并审计 TODO、FIXME、Lorem ipsum、`...resto`、`implemente aqui`、`transition: all` 及截断代码。
- 在中等..最高级别，发现问题最多触发 1 次静默精修，并记录低调步骤 `Refino de Excelência · OK`，绝不泄漏 `Auditoria:`/`Crítica:`。文档：[`docs/aria/padrao_excelencia_anti_slop.md`](docs/aria/padrao_excelencia_anti_slop.md)。

### 3. 真实 `Axia-Forge` + `Axia Engine` 验证与本地大脑
- 规范 HF 转换器（Llama/Qwen2/Qwen3）→ `axia_engine_v1` `.axpkg`，使用 `--codec t3`（线性层 T3_DYADIC_LUT、二进 Q8 嵌入、Q6 RMSNorm、共享 `lm_head`），基准测试包含 RAM RSS、压缩率与 0-MUL 审计。
- 真实开放模型转换到 `.cache_models/aria_native_v1.axpkg`（不提交版本库）：**`hf-internal-testing/tiny-random-LlamaForCausalLM`**：压缩比 **4.27×**（4.1 MB → 1.0 MB）、**137.48 tok/s**（7.27 ms/token）、RSS **37.9 MB**（峰值 **37.9 MB**），MatVec **0 MUL**（`mul_in_matvec_functions=0`, `mul_instructions_total=0`）。
- 模块标签页新增 **“Cérebros Locais (.axpkg & Abliterated)”** 区域，列出 `.cache_models/` 中可用的 `.axpkg`，并提供一键复制命令（用 `--codec t3` 锻造 Qwen2.5-3B-Instruct 与 Qwen3-4B abliterated）。
- 注册表：`aria/core/registro.ax` 保留 5 个槽位并新增 `anti_slop=padrao_excelencia_v1`。

**提交：** `2392080` (Bloco 1 — UI GPU-pura 60–120 FPS) · `52ca6d5` (Bloco 2 — `padrao_excelencia.ax`, roles estruturados e `code_refs`) · commit de release `release: v0.4.1-alpha - UI 60-120fps, padrao_excelencia.ax anti-slop, fix roles e prova real Axia Engine`
**完整差异：** https://github.com/Samuklvm/Axia/compare/v0.4.0-alpha...v0.4.1-alpha
<!-- /lang:zh-CN -->
<!-- lang:ja -->
## 日本語

**v0.4.1-alpha** は 3 つの柱を届けます：60–120 FPS の視覚性能、反スロップな納品を伴うクリーンな会話、Axia Engine 上での実オープンモデル検証。

### 1. GPU 純設計システム 60–120 FPS（100% `.ax` の Aria Studio）
- `transition: all` ゼロ；アニメーションは `transform`・`opacity`・`background-color`・`border-color` のみ、触感ホバー `140ms var(--ease-micro)` と `:active { transform: scale(0.97) }`。
- スクロール中のメッセージ・カード・バブルに `backdrop-filter: blur(...)` ゼロ；`blur(16px)` は Composer Dock、`•••` ポップオーバー、`Ctrl+K` モーダル、インスペクタドロワーのみに限定。
- メッセージごとに `contain: layout style paint`、新規メッセージのみ `@keyframes msgEnter`（`240ms var(--ease-out-expo)`）、ドロワー/Artifacts は `transform: translate3d(100%,0,0) → translate3d(0,0,0)` を `280ms var(--ease-drawer)` で（`width`/`margin-right` はアニメーションしない）。
- `Portal-Atmos` キャンバスは 30 FPS（`33 ms`）、チャットのアクティブスクロール中（`150 ms` デバウンス）とドロワー/モーダル表示中は一時停止；SSE ストリーミングは最後のアクティブバブルのテキストノードのみ更新（フィード全体の `innerHTML` は書き換えない）。
- サイドバーフッターは常時表示（シェル `100vh`、flex カラム、リスト `flex: 1 1 auto`、フッター `flex: 0 0 auto`・パディング `12px 14px 16px`）、Aria カード `max-width: 760px; border-radius: 16px; padding: 18px 22px`、トップバーカプセル `28px`、スクロールバーは `5px` で静止時透明。

### 2. 優秀基準 anti-slop（`aria/core/padrao_excelencia.ax`）
- LLM への履歴は構造化された `system/user/assistant` ロール配列で、`Operador:/Aria:` の平坦ブロックは使わない；旧履歴は直近 6 ターンに整理しサニタイズ（`Referências de código`・`Auditoria Sheaf`・`Conclusão Sheaf`・`Crítica:`・`[1]..[6]` を除去）。
- `code_refs` はタイムラインに表示する構造化フィールドとなり、回答本文に貼り付けない；ローカル検索はプロジェクトのコード/ファイル検査を明示的に依頼された場合のみ実行し、挨拶や一般会話では `code_refs == []`。
- 新しい常設 `.ax` モジュール：構築依頼の検出（UI/Web/HTML/CSS/`.ax`、コード/システム/アプリ、アーキテクチャ/計画/調査；雑談では無効）、ドメイン別サイレント・ブリーフィング（ビジュアルアイデンティティ、コントラスト、タイポグラフィ階層、4/8px グリッド、リアルな内容、レスポンシブ、GPU 純マイクロインタラクションと完全な状態；TODO/pass/骨組みなしの実行可能コード；アーキテクチャは指標とトレードオフ）、そして TODO・FIXME・Lorem ipsum・`...resto`・`implemente aqui`・`transition: all`・切り詰めコードを検出する監査。
- 中〜最高レベルでは問題があってもサイレント精錬は最大 1 回、控えめな工程 `Refino de Excelência · OK` を記録し、`Auditoria:`/`Crítica:` は漏らさない。ドキュメント：[`docs/aria/padrao_excelencia_anti_slop.md`](docs/aria/padrao_excelencia_anti_slop.md)。

### 3. 実 `Axia-Forge` + `Axia Engine` 検証とローカルブレイン
- 正規 HF コンバータ（Llama/Qwen2/Qwen3）→ `axia_engine_v1` `.axpkg`、`--codec t3`（線形層 T3_DYADIC_LUT、二進 Q8 埋め込み、Q6 RMSNorm、共有 `lm_head`）、RAM RSS・圧縮率・0-MUL 監査付きベンチマーク。
- 実オープンモデルを `.cache_models/aria_native_v1.axpkg` に変換（バージョン管理外）：**`hf-internal-testing/tiny-random-LlamaForCausalLM`**：圧縮率 **4.27×**（4.1 MB → 1.0 MB）、**137.48 tok/s**（7.27 ms/token）、RSS **37.9 MB**（ピーク **37.9 MB**）、MatVec **0 MUL**（`mul_in_matvec_functions=0`, `mul_instructions_total=0`）。
- モジュールタブに **「Cérebros Locais (.axpkg & Abliterated)」** セクションを追加し、`.cache_models/` 内の準備済み `.axpkg` を一覧表示、ワンクリックでコピーできるコマンド（`--codec t3` で Qwen2.5-3B-Instruct と Qwen3-4B abliterated を鍛造）を提供。
- レジストリ：`aria/core/registro.ax` は 5 スロットを維持し `anti_slop=padrao_excelencia_v1` を追加。

**コミット：** `2392080` (Bloco 1 — UI GPU-pura 60–120 FPS) · `52ca6d5` (Bloco 2 — `padrao_excelencia.ax`, roles estruturados e `code_refs`) · commit de release `release: v0.4.1-alpha - UI 60-120fps, padrao_excelencia.ax anti-slop, fix roles e prova real Axia Engine`
**完全な差分：** https://github.com/Samuklvm/Axia/compare/v0.4.0-alpha...v0.4.1-alpha
<!-- /lang:ja -->

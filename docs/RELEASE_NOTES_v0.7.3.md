# Axia & Mako Studio — Release Notes `v0.7.3`

> **Idiomas / Languages / 语言 / 言語:** [Português (BR)](#-português-br) · [English](#-english) · [中文 (简体)](#-中文-简体) · [日本語](#-日本語)

---

<!-- lang:pt -->
## 🇧🇷 Português (BR)

### ✨ Mako Studio `v0.7.3` — Paridade Completa Claude.ai, `Mako obl 1.0`, Saída Sem Limites & Forja C99 AVX2 Zero-Perda (`~18–20×`)
- **Paridade completa de telas, popovers e interações com o Claude.ai:**
  - **Barra lateral completa:** botões `+` rápidos no hover de **Projetos** e **Sua biblioteca**, links diretos **Agendados** e **Duet**, alternador **Chat | Código** trocando a marca **Mako ↔ Code**, e menu de perfil `Mako Studio v0.7.3` com atalho **Uso & Motor local** e modal completo de **Atalhos de teclado (`Ctrl+/`)**.
  - **Tela Agendados (`#view-scheduled`):** busca em tempo real, rotinas ativas com toggle e execução imediata (`Executar agora`), além da grade 2×2 de templates prontos (*Resumo diário*, *Triagem de caixa de entrada*, *Notícias sobre um tema*, *Resumo semanal*).
  - **Projetos e Sua biblioteca aprimorados:** ordenação (*Última atualização* / *Alfabética*), botão de alto contraste `+ Novo projeto`, menu `•••` em cada card de projeto (`Abrir`, `Fixar/Desafixar P`, `Arquivar A`, `Apagar ⌫`), 4 abas em *Sua biblioteca* (`Recentes`, `Artefatos`, `Conversas`, `Agendadas`) e tiles coloridos **"Crie algo novo"**.
  - **Paleta de comandos `Procurar` (`Ctrl+K`):** largura `672px`, 6 filtros de categoria (`Todos`, `Artefatos`, `Sessões`, `Code`, `Projetos`, `Agendados`), busca local + `/api/palette`, navegação `↑↓` + `Enter` e rodapé de atalhos.
  - **Compositor & Modo Anônimo (`Ctrl+Shift+I`):** popover **Projeto ⌄** pesquisável, menu `+` com `Ctrl+U` e checkboxes reais de *Pesquisa Profunda* e *Memória Verbatim-Δ*, flyout de **Esforço** com descrições e selo `Recomendado`, seletor de **Permissão** com opções em 2 linhas, e saudação `"Você está no modo anônimo"` + aviso discreto abaixo do compositor.
  - **Explorar & Configurações:** banner destaque no topo de **Explorar**, campo **Pesquisar configurações** no topo do menu lateral, prévia de tema de código (`Mako Dark`) em *Geral & Aparência* e 7 botões circulares de **Horário de silêncio (`D S T Q Q S S`)** em *Bem-estar*.
- **`Mako obl 1.0` nativo na interface + Saída, Raciocínio & Arquivos Sem Limites:**
  - **Descoberta automática `Mako obl 1.0`:** cartuchos `.axpkg.manifest.json` do `Kimi-K3.1-Pro-OBLITERATED` em `C:\Axia\models` ou `.cache_models` aparecem automaticamente no seletor do Mako Studio como **`Mako obl 1.0`** (badge `∞`, contexto `128K` com estado KDA fixo `≤ 6 MiB`).
  - **Zero teto artificial de tokens:** `max_tokens=0` (ilimitado até EOS) em `aria_desktop.ax`, `agente_aria.ax` (todos os níveis), `AriaLLMRuntime`, `KimiV65HybridEngine` e `MX4ChatAdapter` — prefere respostas organizadas por padrão, mas escreve respostas gigantes, pensa pelo tempo necessário e cria arquivos de qualquer tamanho sem cortes artificiais.
- **Modo de Estudo & Pesquisa (`Mako Lab` + `KnowledgeStore`) reforçado:**
  - Verificação cruzada de múltiplas fontes (`cross_verify_sources`) com diversidade de domínios, detecção automática de opiniões contrastantes e escore de confiança (`0..100`).
  - Nova hipótese científica `H3_outliers_e_entropia_zero_perda` em sandbox isolada + relatório integral `report.md` sem truncamento, leitura web ampliada (`512 KiB` sob `TaintGuard`), recuperação integral `/api/knowledge/document` e gravação de artefatos de pesquisa de tamanho ilimitado (`/api/knowledge/artifact`) ancorados em BLAKE3.
- **LocalForge C99 AVX2+FMA+F16C Zero-Perda (`axia_forge/csrc/forge_fast.c`, base `EXP-035`–`EXP-039`):**
  - Aceleração real de **`~18–20×`** na compressão `SC-SLBF-Delta` / `MXFP4` / `T-CSD` (`80 min/camada → ~4,5–5 min/camada` em Ryzen 5 5600GT com `<= 3–4` threads físicas), mantendo **0% de perda (`0,000000000%`)** frente à referência em Python puro (`min_logit_cos = 1.00000000`, MXFP4 & T-CSD **bit-exact**).
  - Canário real `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` (`L0..L1`) selado: `16,99 GB → 0,838 GB` (**`20,3×` de compressão real**, `tier0_min_cos = 0.99240`, `0` pausas de RAM).
<!-- /lang:pt -->

---

<!-- lang:en -->
## 🇺🇸 English

- **Full Claude.ai Screen & Interaction Parity in Mako Studio:** hover `+` quick-add on both *Projects* & *Your library*, direct *Scheduled* (`#view-scheduled` with 2×2 templates) and *Duet* sidebar navigation, `Chat | Code` header switch, `Ctrl+Shift+I` incognito hero & footer notice, sortable *Projects* with hover `•••` menus, 4-tab *Your library* with colored *"Create something new"* tiles, 6-pill `672px` `Ctrl+K` command palette, searchable `Project ⌄` & 2-line `Permission` popovers, described Effort flyout with `Recommended` badge, *Explore* spotlight hero, searchable *Settings* sidebar, `Mako Dark` code-theme preview, and 7-day circular *Quiet hours* toggles.
- **Native `Mako obl 1.0` + Unlimited Output Tokens & Reinforced Study Mode:** automatic discovery of `Kimi-K3.1-Pro-OBLITERATED` `.axpkg-v6.5` manifests as **`Mako obl 1.0`** (`128K` context, `<= 6 MiB` KDA state, zero artificial `max_tokens` ceiling), plus multi-source cross-verification (`cross_verify_sources`), untruncated `report.md`, and unlimited-size BLAKE3 research artifacts.
- **Zero-Loss C99 AVX2+FMA+F16C Multi-Threaded LocalForge Engine (`~18–20×` Faster, built on `EXP-035`–`EXP-039`):** `axia_forge/csrc/forge_fast.c` accelerates MXFP4 decoding (100% bit-exact), FP16 base projection/whitening, and T-CSD quantization (200/200 bit-exact) with **0% quality loss** (`min_logit_cos = 1.00000000`). Real `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` `L0..L1` canary sealed at **`20.3×` real compression** (`tier0_min_cos = 0.99240`, `0` RAM pauses).
<!-- /lang:en -->

---

<!-- lang:zh-CN -->
## 🇨🇳 中文 (简体)

- **Mako Studio 全面对标 Claude.ai 界面与交互：** 项目与素材库悬停 `+` 快捷按钮、侧边栏直达“定时任务”（含 2×2 模板网格）与 Duet、`Ctrl+Shift+I` 无痕模式提示、可排序项目卡片与 `•••` 菜单、4 标签“你的素材库”与彩色“新建内容”瓷贴、`672px` 6 分类 `Ctrl+K` 命令面板、可搜索项目选择器、带“推荐”标签的推理深度菜单、探索页主推横幅、可搜索设置侧栏、`Mako Dark` 代码主题预览以及 7 天圆形免打扰时段按钮。
- **原生 `Mako obl 1.0` + 无输出令牌限制 + 强化研究模式：** 自动识别 `Kimi-K3.1-Pro-OBLITERATED` 清单并显示为 **`Mako obl 1.0`**（`128K` 上下文、`max_tokens=0` 无上限输出/思考/大文件写入）；研究模式新增多源交叉验证与无截断 `report.md` 报告及 BLAKE3 产物存储。
- **零损 C99 AVX2+FMA+F16C LocalForge 本地锻造引擎（基于 `EXP-035`–`EXP-039`，提速 `~18–20×`）：** `axia_forge/csrc/forge_fast.c` 在 `<= 4` 物理线程下实现 MXFP4 100% 位精确解码与 T-CSD 200/200 位精确量化，32 token logit 余弦相似度 **`1.00000000`**（**0% 质量损失**）；真实 `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` `L0..L1` 实测压缩比达 **`20.3×`**（`tier0_min_cos = 0.99240`，`0` 次内存暂停）。
<!-- /lang:zh-CN -->

---

<!-- lang:ja -->
## 🇯🇵 日本語

- **Mako Studio の Claude.ai 完全 UI・操作パリティ：** プロジェクトとライブラリのホバー `+` ボタン、サイドバーの「スケジュール済み」（2×2 テンプレート付）と Duet 直リンク、`Ctrl+Shift+I` シークレットモード表示、ソート対応プロジェクトカード＆`•••`メニュー、4タブ構成ライブラリ＋カラータイル、6フィルタ付き `672px` `Ctrl+K` コマンドパレット、検索対応プロジェクト選択・推奨バッジ付き推論深度メニュー、Explore 注目バナー、設定サイドバー検索、`Mako Dark` コードプレビュー、7日円形おやすみ時間トグルを実装。
- **`Mako obl 1.0` 自動認識 + トークン上限撤廃 + 強化版スタディモード：** `Kimi-K3.1-Pro-OBLITERATED` の `.axpkg-v6.5` を **`Mako obl 1.0`** として自動表示し、出力・思考・ファイル生成の人工的なトークン上限を完全撤廃（`max_tokens=0`）。研究モードに複数ソース交差検証、無省略 `report.md`、BLAKE3 研究アーティファクト保存を追加。
- **ゼロ劣化 C99 AVX2+FMA+F16C LocalForge エンジン（`EXP-035`–`EXP-039` 基盤、`~18–20×` 高速化）：** `axia_forge/csrc/forge_fast.c` により物理 `<= 4` スレッドで MXFP4 完全ビット一致デコード・T-CSD 200/200 ビット一致量子化を実現し、32 トークン logit コサイン **`1.00000000`** の **0% 劣化** を証明。実モデル `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` の `L0..L1` で **`20.3×` 実圧縮**（`tier0_min_cos = 0.99240`、RAM 一時停止 `0` 回）を達成しました。
<!-- /lang:ja -->

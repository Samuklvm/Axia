<!-- lang:pt -->
# Axia v0.4.0-alpha — Lançamento Oficial da Axia Geração 4

Release oficial da **Axia Geração 4**: a Aria Studio ganha fala limpa sem vazamento de auditoria/crítica, redesign anti-slop definitivo e uma **tela de novidades de atualização em 4 idiomas com detecção automática e autoatualização segura**; nascem o **Axia-Forge** (`.axpkg` v1 + Abliteration) e o **Axia Engine** nativo C/AVX2 `0-MUL`; e a Geração 4 completa é validada em `EXP-017`..`EXP-022` e integrada ao `registro.ax`.

## Destaques

### 1. Cérebro da Aria sem vazamento + Aria Studio anti-slop
- **Higiene da fala final:** raciocínio interno, auditoria `Sheaf-⊢/DBSP`, crítica, `Erro omissão:`, `Afirmação nula:`, `Fontes úteis:` e `Referências arquivos:` vão exclusivamente para a Linha do Tempo Colapsável; `sanitizar_resposta_final` remove blocos vazados (e blocos legados `_Verificação…_`) sem tocar em código dentro de cercas ```.
- **Prompts humanos:** instruções limpas para responder em português natural, direto e coerente — sem inventar "versões bitemporais"/"Google Cloud" nem citar RAM/LLM dormindo.
- **UI de estúdio editorial:** os 4 botões de texto do topo da resposta viraram uma barra minimalista de ícones SVG `15×15` sem borda no rodapé (opacidade `0.45 → 1.0` no hover); menu `•••` da sidebar agora é um **popover flutuante real** (`position: fixed`, `z-index: 999`, vidro fosco, sombra profunda, fecha com clique fora/Esc); rodapé da sidebar (`Viva · Estático · Claro` + `Axia v0.4.0-alpha · .ax`) 100% visível com `padding-bottom: 14px`; cartões da Aria em vidro `rgba(10, 15, 28, 0.78)` + `blur(22px)` com brilho superior e padding `20px 24px`; Linha do Tempo com pílula legível `rgba(186, 230, 253, 0.85)`; composer dock refinado.

### 2. Tela de novidades + atualização automática em 4 idiomas
- **Notas da Release em PT / EN / ZH-CN / JA:** este documento contém as quatro línguas em seções marcadas (os mesmos marcadores são usados pela Release do GitHub e pelo app).
- **Tela "Novidades da atualização":** modal editorial limpo no topo (botão `Novidades` com ponto indicador quando há nova versão), abas de idioma, status (Atualizado / Nova versão disponível / Sem conexão · notas locais / Instalando), botões `Verificar novamente`, `Ver no GitHub` e `Atualizar e reiniciar`.
- **Detecção automática:** ao abrir, a Aria consulta `GET /api/update/check` em segundo plano; se houver nova versão, a tela de novidades abre automaticamente (uma vez por sessão) com as notas no idioma selecionado. Offline, mostra as notas locais desta versão.
- **Autoatualização segura:** `POST /api/update/apply` só baixa o instalador oficial da Release (allowlist estrita `https://github.com/Samuklvm/Axia/releases/download/...`), confere **SHA-256** contra `SHA256SUMS.txt` e, no app instalado, agenda o instalador oficial que fecha e reabre a Aria automaticamente (`AXIA_INSTALL_RELAUNCH=1`); em checkout de código-fonte, executa `git pull --ff-only` somente com árvore limpa. Qualquer divergência cancela a instalação.

### 3. `Axia-Forge` (`.axpkg` v1 + Abliteration + conversor streaming)
- **Formato `.axpkg` v1:** header `AXPK\x01`, manifesto JSON + tokenizer embutido, SHA-256 global e por tensor, páginas contíguas de `256 KiB` (alinhamento verificado), `AxpkgWriter` streaming e `AxpkgReader` com cache LRU respeitando `max_hot_mib`; codecs `Q8_EMBED`, `T3_DYADIC_LUT`, `GHP_BANACH_V1` (nibble-plane lossless) e `Q16_FIXED`.
- **Abliteration cirúrgica:** `W' = W - λ r rᵀW` com resíduo de projeção `≈ 1e-16 < 1e-5` e `100%` de preservação da energia ortogonal (`≥ 99%`), em matriz e streaming `.safetensors`.
- **Conversor streaming:** `Safetensors → .axpkg` shard-a-shard (densos + MoE) + receitas de nuvem `forge_colab_model.py` e `distill_teacher_to_axpkg.py`; CLI `axia forge convert/inspect`.

### 4. `Axia Engine` nativo C/AVX2 `0-MUL` (`EXP-016`)
- **Kernel nativo:** `axia_engine/csrc/axia_engine_avx2.c` compilado com `ziglang cc -O3 -march=native`: **`mul_instructions_total = 0`** em todo o `.s` (incluindo `axia_matvec_q8`/`axia_matvec_q8_add`) e uso AVX2 (`ymm`, `vpaddd`, `vpmovsxbd`).
- **Transformer completo:** `Q8_EMBED`, RMSNorm diádica, RoPE diádica, GQA + KV-cache fixo, SwiGLU diádico, paginação LRU `256 KiB`, amostragem anti-loop e streaming com cancelamento (`threading.Event`). Logits nativos **bit-a-bit idênticos** à referência numpy `int64` (`max_abs_diff = 0`), geração determinística e `~511 tokens/s` no Transformer de prova.
- **Integração:** contrato `reasoner` do `registro.ax` inclui `engine=axia_engine_native;axpkg=v1;EXP-016`; CLIs `axia engine bench/chat`.

### 5. Axia Geração 4 completa (`EXP-017`..`EXP-022`)
- **`EXP-017` (LTX-Hoare + Plexus-⊢):** PUCT diádico `~9,7 ns/chamada` (LUT 16 + `clz`), CUSUM inteiro com `0` falsos alarmes e atraso médio `2,3` passos, Bloom-4-gram INT8 `2 KiB` em `~0,0023 ms` detectando `6/6` copycats SEO com `0` FP, Copy-Aware LogOdds-TD `0-MUL` em 200×200, enxame com orçamento fechado `200,0 MiB` (pico `171,9 MiB`).
- **`EXP-018` (AZ-NullGraph):** self-play Fisher `4p(1−p)` com ganho `1,55×` (estático) e `1,50×` (AZR); projeção de espaço nulo CSD-3/Q8 com `0` operadores `MUL`, `1.000` edições e deriva `0,0`; fusão federada Single-Ridge idêntica ao pooled (`MSE fused/pooled = 1,000`) sem colapso.
- **`EXP-019` (Hive-CRDT-Immuno):** `128` nós, `30%` churn, até `45%` bizantinos: `roots == 1`, `0` provas forjadas aceitas, Plumtree + peer-scoring `RMR ≈ 0,41 ≤ 0,60`, quarentena Ville SAVI `0-MUL` com `100%` de detecção e `0` falsos positivos, barreira zero-leak.
- **`EXP-020` (Kan-EFE-Dialectic):** matching de subgrafos em bitsets `0-MUL` (`864` casamentos consistentes), extensão de Kan com propriedade universal verificada, `do-EFE` com LUT `256 B` `0-MUL`, debate ASPIC+ `100/100`, Bradley-Terry ortogonal `132 B` com deriva factual `0,000000`.
- **`EXP-021` (CIC-Hankel-RG):** CIC-3 `>>3s` + Dipole Sketch `4×65.536` Count-Mean-Min `>>16` processando `10.000.000` tokens com RSS/pico `≈ 16 MiB ≤ 48 MiB`, `0 MUL`, erro de drill-down Verbatim-Δ `0,001%` e flood `+100K` com deslocamento máximo `2`.
- **`EXP-022` (MLS-Diode-QUIC + Fovea-RVQ-Aegis + Axia-VCode-Zero):** células fixas `64 B / 20 ms` com vazamento `0,0000 bits`; LUT WCAG `1.536 B` `0-MUL` com 4 portões bloqueando `500/500` ataques e aprovando `100/100` benignos; auditor estático sem opcodes `MUL` em IR e `~19` arquivos `.s` auditados.

## Documentação e validação
- Teoria: [`docs/teoria/09_arquitetura_axia_geracao4.md`](docs/teoria/09_arquitetura_axia_geracao4.md); arquitetura do formato: [`docs/arquitetura/09_formato_axpkg_e_engine.md`](docs/arquitetura/09_formato_axpkg_e_engine.md).
- Suíte completa: **237 passed, 0 failed, 6 skipped, 0 errors em 55 arquivos** (100% verde). Links dos 4 READMEs validados; integridade histórica `EXP-001..EXP-015` preservada (71 arquivos, agregado `dda5e523…b1007b`); 101 arquivos em `resultados/run_01` (agregado `b5f38f1e…920135`); zero `.gguf`/`.axpkg`/`.safetensors` rastreados.
- Commits: `794bde1` (fala limpa + UI anti-slop + update 4 idiomas), `d4fcea7` (Forge + Engine + EXP-016), `21705af` (Geração 4 EXP-017..022) e commit de release `release: v0.4.0-alpha - Axia Geracao 4, Axia-Forge/Engine 0-MUL e Aria Studio refinada`.

## Atualizar
```powershell
git pull --ff-only
pip install -e ".[desktop]"
aria app
```
**Diff completo:** https://github.com/Samuklvm/Axia/compare/v0.3.0-alpha...v0.4.0-alpha
<!-- /lang:pt -->

<!-- lang:en -->
# Axia v0.4.0-alpha — Official Axia Generation 4 Launch

Official **Axia Generation 4** release: Aria Studio gets clean speech with no audit/critique leakage, a definitive anti-slop redesign and a **4-language update news screen with automatic update detection and safe self-update**; **Axia-Forge** (`.axpkg` v1 + Abliteration) and the native C/AVX2 `0-MUL` **Axia Engine** are born; and the full Generation 4 is validated in `EXP-017`..`EXP-022` and integrated into `registro.ax`.

## Highlights

### 1. Leak-free Aria brain + anti-slop Aria Studio
- **Final speech hygiene:** internal reasoning, `Sheaf-⊢/DBSP` audit, critique, `Erro omissão:`, `Afirmação nula:`, `Fontes úteis:` and `Referências arquivos:` go exclusively to the Collapsible Timeline; `sanitizar_resposta_final` strips leaked blocks (and legacy `_Verificação…_` blocks) without touching code inside ``` fences.
- **Human prompts:** clean instructions to answer in natural, direct, coherent Portuguese — never inventing "bitemporal versions"/"Google Cloud" or mentioning RAM/sleeping LLM.
- **Editorial studio UI:** the four header text buttons became a minimalist borderless `15×15` SVG icon bar in the answer footer (opacity `0.45 → 1.0` on hover); the sidebar `•••` menu is now a **real floating popover** (`position: fixed`, `z-index: 999`, frosted glass, deep shadow, closes on outside click/Esc); sidebar footer (`Viva · Estático · Claro` + `Axia v0.4.0-alpha · .ax`) is fully visible with `padding-bottom: 14px`; Aria cards use `rgba(10, 15, 28, 0.78)` glass + `blur(22px)` with top highlight and `20px 24px` padding; Timeline pill contrast `rgba(186, 230, 253, 0.85)`; refined composer dock.

### 2. 4-language update news screen + automatic self-update
- **Release notes in PT / EN / ZH-CN / JA:** this document carries all four languages in marked sections (the same markers are used by the GitHub Release and by the app).
- **"Novidades da atualização" screen:** clean editorial modal (topbar `Novidades` button with indicator dot when an update exists), language tabs, status (Up to date / New version available / Offline · local notes / Installing), `Verificar novamente`, `Ver no GitHub` and `Atualizar e reiniciar` buttons.
- **Automatic detection:** on startup Aria calls `GET /api/update/check` in the background; when a new version exists the news screen opens automatically (once per session) with notes in the selected language. Offline, it shows the embedded notes for this version.
- **Safe self-update:** `POST /api/update/apply` only downloads the official Release installer (strict allowlist `https://github.com/Samuklvm/Axia/releases/download/...`), verifies **SHA-256** against `SHA256SUMS.txt` and, in the installed app, schedules the official installer which closes and reopens Aria automatically (`AXIA_INSTALL_RELAUNCH=1`); in a source checkout it runs `git pull --ff-only` only on a clean tree. Any mismatch cancels installation.

### 3. Axia-Forge (`.axpkg` v1 + Abliteration + streaming converter)
- **`.axpkg` v1 format:** `AXPK\x01` header, JSON manifest + embedded tokenizer, global and per-tensor SHA-256, contiguous `256 KiB` pages (alignment verified), streaming `AxpkgWriter` and `AxpkgReader` with LRU cache respecting `max_hot_mib`; codecs `Q8_EMBED`, `T3_DYADIC_LUT`, `GHP_BANACH_V1` (lossless nibble-plane) and `Q16_FIXED`.
- **Surgical Abliteration:** `W' = W - λ r rᵀW` with projection residual `≈ 1e-16 < 1e-5` and `100%` orthogonal energy preservation (`≥ 99%`), on matrices and streaming `.safetensors`.
- **Streaming converter:** shard-by-shard `Safetensors → .axpkg` (dense + MoE) plus cloud recipes `forge_colab_model.py` and `distill_teacher_to_axpkg.py`; CLI `axia forge convert/inspect`.

### 4. Native C/AVX2 `0-MUL` Axia Engine (`EXP-016`)
- **Native kernel:** `axia_engine/csrc/axia_engine_avx2.c` built with `ziglang cc -O3 -march=native`: **`mul_instructions_total = 0`** across the whole `.s` (including `axia_matvec_q8`/`axia_matvec_q8_add`) with AVX2 (`ymm`, `vpaddd`, `vpmovsxbd`).
- **Full Transformer:** `Q8_EMBED`, dyadic RMSNorm, dyadic RoPE, GQA + fixed KV-cache, dyadic SwiGLU, `256 KiB` LRU paging, anti-loop sampling and streaming with cancellation (`threading.Event`). Native logits are **bit-for-bit identical** to the numpy `int64` reference (`max_abs_diff = 0`), deterministic generation and `~511 tokens/s` on the proof Transformer.
- **Integration:** `registro.ax` reasoner contract includes `engine=axia_engine_native;axpkg=v1;EXP-016`; CLIs `axia engine bench/chat`.

### 5. Full Generation 4 (`EXP-017`..`EXP-022`)
- **`EXP-017` (LTX-Hoare + Plexus-⊢):** dyadic PUCT `~9.7 ns/call` (LUT 16 + `clz`), integer CUSUM with `0` false alarms and `2.3` step mean delay, `2 KiB` Bloom-4-gram INT8 at `~0.0023 ms` detecting `6/6` SEO copycats with `0` FP, Copy-Aware LogOdds-TD `0-MUL` over 200×200, `200.0 MiB` closed-budget swarm (peak `171.9 MiB`).
- **`EXP-018` (AZ-NullGraph):** Fisher `4p(1−p)` self-play with `1.55×` (static) and `1.50×` (AZR) gain; CSD-3/Q8 null-space projection with `0` `MUL` operators, `1,000` edits and `0.0` drift; federated Single-Ridge identical to pooled (`fused/pooled MSE = 1.000`) without collapse.
- **`EXP-019` (Hive-CRDT-Immuno):** `128` nodes, `30%` churn, up to `45%` Byzantine: `roots == 1`, `0` forged proofs accepted, Plumtree + peer-scoring `RMR ≈ 0.41 ≤ 0.60`, `0-MUL` Ville SAVI quarantine with `100%` detection and `0` false positives, zero-leak barrier.
- **`EXP-020` (Kan-EFE-Dialectic):** `0-MUL` bitset subgraph matching (`864` consistent matches), Kan extension with verified universal property, `256 B` `0-MUL` do-EFE LUT, ASPIC+ debate `100/100`, orthogonal `132 B` Bradley-Terry with `0.000000` factual drift.
- **`EXP-021` (CIC-Hankel-RG):** CIC-3 `>>3s` + `4×65,536` Dipole Sketch Count-Mean-Min `>>16` processing `10,000,000` tokens at `≈ 16 MiB ≤ 48 MiB` RSS/peak, `0 MUL`, `0.001%` Verbatim-Δ drill-down error and `+100K` flood with max shift `2`.
- **`EXP-022` (MLS-Diode-QUIC + Fovea-RVQ-Aegis + Axia-VCode-Zero):** fixed `64 B / 20 ms` cells with `0.0000 bits` leakage; `1,536 B` `0-MUL` WCAG LUT with 4 gates blocking `500/500` attacks and passing `100/100` benign samples; static auditor with no `MUL` opcodes in IR and `~19` `.s` files audited.

## Documentation and validation
- Theory: [`docs/teoria/09_arquitetura_axia_geracao4.md`](docs/teoria/09_arquitetura_axia_geracao4.md); format architecture: [`docs/arquitetura/09_formato_axpkg_e_engine.md`](docs/arquitetura/09_formato_axpkg_e_engine.md).
- Full suite: **237 passed, 0 failed, 6 skipped, 0 errors across 55 files** (100% green). 4 READMEs links validated; `EXP-001..EXP-015` historical integrity preserved (71 files, aggregate `dda5e523…b1007b`); 101 files in `resultados/run_01` (aggregate `b5f38f1e…920135`); zero tracked `.gguf`/`.axpkg`/`.safetensors`.
- Commits: `794bde1` (clean speech + anti-slop UI + 4-language update), `d4fcea7` (Forge + Engine + EXP-016), `21705af` (Generation 4 EXP-017..022) and release commit `release: v0.4.0-alpha - Axia Geracao 4, Axia-Forge/Engine 0-MUL e Aria Studio refinada`.

## Update
```powershell
git pull --ff-only
pip install -e ".[desktop]"
aria app
```
**Full diff:** https://github.com/Samuklvm/Axia/compare/v0.3.0-alpha...v0.4.0-alpha
<!-- /lang:en -->

<!-- lang:zh-CN -->
# Axia v0.4.0-alpha — Axia 第四代正式发布

**Axia 第四代**正式发布：Aria Studio 实现无审计/批评泄漏的干净回答、彻底的反 slop 重设计，以及**支持 4 种语言的更新说明界面、自动检测更新与安全自更新**；推出 **Axia-Forge**（`.axpkg` v1 + Abliteration）与原生 C/AVX2 `0-MUL` **Axia Engine**；完整第四代在 `EXP-017`..`EXP-022` 中验证并集成至 `registro.ax`。

## 亮点

### 1. 无泄漏的 Aria 大脑 + 反 slop Aria Studio
- **最终回答净化：** 内部推理、`Sheaf-⊢/DBSP` 审计、批评、`Erro omissão:`、`Afirmação nula:`、`Fontes úteis:` 与 `Referências arquivos:` 仅进入可折叠时间线；`sanitizar_resposta_final` 自动移除泄漏块（及遗留 `_Verificação…_` 块），不触碰 ``` 围栏中的代码。
- **自然提示：** 以自然、直接、连贯的葡萄牙语回答，不虚构“双时态版本/Google Cloud”，不提及 RAM/休眠 LLM。
- **编辑级工作室界面：** 回答顶部的 4 个文字按钮改为底部极简无边框 `15×15` SVG 图标栏（透明度 `0.45 → 1.0` hover）；侧栏 `•••` 菜单变为**真正的浮动弹层**（`position: fixed`、`z-index: 999`、毛玻璃、深阴影、点击外部/Esc 关闭）；侧栏页脚（`Viva · Estático · Claro` + `Axia v0.4.0-alpha · .ax`）完整可见并有 `padding-bottom: 14px`；回答卡片采用 `rgba(10, 15, 28, 0.78)` 玻璃 + `blur(22px)`、顶部高光与 `20px 24px` 内边距；时间线胶囊对比度 `rgba(186, 230, 253, 0.85)`；输入区 Dock 精修。

### 2. 4 语言更新说明界面 + 自动自更新
- **发布说明含 PT / EN / ZH-CN / JA：** 本文档以标记分区包含四种语言（GitHub Release 与应用使用相同标记）。
- **“更新说明”界面：** 干净的编辑级模态框（顶栏 `Novidades` 按钮在新版本可用时显示指示点）、语言标签、状态（已是最新 / 有新版本 / 离线·本地说明 / 安装中）、`重新检查`、`在 GitHub 查看` 与 `立即更新并重启` 按钮。
- **自动检测：** 启动时后台调用 `GET /api/update/check`；检测到新版本时自动打开更新说明（每会话一次），按所选语言显示；离线时显示内嵌的当前版本说明。
- **安全自更新：** `POST /api/update/apply` 仅从官方 Release 下载安装包（严格白名单 `https://github.com/Samuklvm/Axia/releases/download/...`），按 `SHA256SUMS.txt` 校验 **SHA-256**；安装版应用调度官方安装器自动关闭并重启 Aria（`AXIA_INSTALL_RELAUNCH=1`）；源码检出仅在干净工作树执行 `git pull --ff-only`。任何不一致都会取消安装。

### 3. Axia-Forge（`.axpkg` v1 + Abliteration + 流式转换器）
- **`.axpkg` v1：** `AXPK\x01` 头部、JSON 清单 + 内嵌分词器、全局与逐张量 SHA-256、连续 `256 KiB` 页（已验证对齐）、流式 `AxpkgWriter` 与遵守 `max_hot_mib` 的 LRU `AxpkgReader`；编解码器 `Q8_EMBED`、`T3_DYADIC_LUT`、`GHP_BANACH_V1`（无损 nibble-plane）与 `Q16_FIXED`。
- **精准 Abliteration：** `W' = W - λ r rᵀW`，投影残差 `≈ 1e-16 < 1e-5`，正交能量保留 `100%`（`≥ 99%`），支持矩阵与 `.safetensors` 流式处理。
- **流式转换器：** 逐分片 `Safetensors → .axpkg`（稠密 + MoE）以及云配方 `forge_colab_model.py`、`distill_teacher_to_axpkg.py`；CLI `axia forge convert/inspect`。

### 4. 原生 C/AVX2 `0-MUL` Axia Engine（`EXP-016`）
- **原生内核：** `axia_engine/csrc/axia_engine_avx2.c` 使用 `ziglang cc -O3 -march=native` 编译：整个 `.s` 中 **`mul_instructions_total = 0`**（包含 `axia_matvec_q8`/`axia_matvec_q8_add`），并使用 AVX2（`ymm`、`vpaddd`、`vpmovsxbd`）。
- **完整 Transformer：** `Q8_EMBED`、二进 RMSNorm、二进 RoPE、GQA + 固定 KV 缓存、二进 SwiGLU、`256 KiB` LRU 分页、防循环采样与可取消流式（`threading.Event`）。原生 logits 与 numpy `int64` 参考**逐位一致**（`max_abs_diff = 0`），生成确定性且证明用 Transformer 达到 `~511 tokens/s`。
- **集成：** `registro.ax` reasoner 合约包含 `engine=axia_engine_native;axpkg=v1;EXP-016`；CLI `axia engine bench/chat`。

### 5. 完整第四代（`EXP-017`..`EXP-022`）
- **`EXP-017`（LTX-Hoare + Plexus-⊢）：** 二进 PUCT `~9.7 ns/次`（LUT 16 + `clz`）、整数 CUSUM `0` 误报且平均延迟 `2.3` 步、`2 KiB` Bloom-4-gram INT8 查询 `~0.0023 ms` 并检出 `6/6` SEO 抄袭且 `0` 误报、Copy-Aware LogOdds-TD `0-MUL`（200×200）、`200.0 MiB` 封闭预算蜂群（峰值 `171.9 MiB`）。
- **`EXP-018`（AZ-NullGraph）：** Fisher `4p(1−p)` 自博弈相对静态提升 `1.55×`、相对 AZR 提升 `1.50×`；CSD-3/Q8 零空间投影 `0` 个 `MUL` 运算符、`1,000` 次编辑且漂移 `0.0`；联邦 Single-Ridge 与 pooled 一致（`fused/pooled MSE = 1.000`）无塌缩。
- **`EXP-019`（Hive-CRDT-Immuno）：** `128` 节点、`30%` churn、最高 `45%` 拜占庭：`roots == 1`、`0` 伪造证明被接受、Plumtree + peer-scoring `RMR ≈ 0.41 ≤ 0.60`、`0-MUL` Ville SAVI 隔离 `100%` 检出且 `0` 误隔离、零泄漏屏障。
- **`EXP-020`（Kan-EFE-Dialectic）：** 位集子图匹配 `0-MUL`（`864` 个一致匹配）、Kan 扩张满足泛性质、`256 B` `0-MUL` do-EFE LUT、ASPIC+ 辩论 `100/100`、正交 `132 B` Bradley-Terry 事实漂移 `0.000000`。
- **`EXP-021`（CIC-Hankel-RG）：** CIC-3 `>>3s` + `4×65,536` Dipole Sketch Count-Mean-Min `>>16` 处理 `10,000,000` tokens，RSS/峰值 `≈ 16 MiB ≤ 48 MiB`，`0 MUL`，Verbatim-Δ 下钻误差 `0.001%`，`+100K` 洪水攻击最大偏移 `2`。
- **`EXP-022`（MLS-Diode-QUIC + Fovea-RVQ-Aegis + Axia-VCode-Zero）：** 固定 `64 B / 20 ms` 单元泄漏 `0.0000 bits`；`1,536 B` `0-MUL` WCAG LUT 与 4 道门拦截 `500/500` 攻击、通过 `100/100` 良性样本；静态审计 IR 与 `~19` 个 `.s` 文件中无 `MUL` 操作码。

## 文档与验证
- 理论：[`docs/teoria/09_arquitetura_axia_geracao4.md`](docs/teoria/09_arquitetura_axia_geracao4.md)；格式架构：[`docs/arquitetura/09_formato_axpkg_e_engine.md`](docs/arquitetura/09_formato_axpkg_e_engine.md)。
- 完整测试：**55 个文件 237 passed, 0 failed, 6 skipped, 0 errors**（100% 通过）。4 份 README 链接验证通过；`EXP-001..EXP-015` 历史完整性保留（71 个文件，聚合 `dda5e523…b1007b`）；`resultados/run_01` 共 101 个文件（聚合 `b5f38f1e…920135`）；零 `.gguf`/`.axpkg`/`.safetensors` 被跟踪。
- 提交：`794bde1`（干净回答 + 反 slop UI + 4 语言更新）、`d4fcea7`（Forge + Engine + EXP-016）、`21705af`（第四代 EXP-017..022）与发布提交 `release: v0.4.0-alpha - Axia Geracao 4, Axia-Forge/Engine 0-MUL e Aria Studio refinada`。

## 更新
```powershell
git pull --ff-only
pip install -e ".[desktop]"
aria app
```
**完整差异：** https://github.com/Samuklvm/Axia/compare/v0.3.0-alpha...v0.4.0-alpha
<!-- /lang:zh-CN -->

<!-- lang:ja -->
# Axia v0.4.0-alpha — Axia 第 4 世代正式リリース

**Axia 第 4 世代**の正式リリース：Aria Studio は監査/批評の漏洩がないクリーンな発話、反スロップの徹底的な再設計、**4 言語の更新ニュース画面と自動更新検出・安全な自己更新**を獲得。**Axia-Forge**（`.axpkg` v1 + Abliteration）とネイティブ C/AVX2 `0-MUL` **Axia Engine** が誕生し、第 4 世代全体が `EXP-017`..`EXP-022` で検証され `registro.ax` に統合されました。

## ハイライト

### 1. 漏洩のない Aria の頭脳 + 反スロップ Aria Studio
- **最終発話の衛生処理：** 内部推論、`Sheaf-⊢/DBSP` 監査、批評、`Erro omissão:`、`Afirmação nula:`、`Fontes úteis:`、`Referências arquivos:` は折りたたみタイムラインのみに出力。`sanitizar_resposta_final` が漏洩ブロック（旧 `_Verificação…_` を含む）を削除し、``` フェンス内のコードは保持します。
- **人間的なプロンプト：** 自然・直接・一貫したポルトガル語で回答し、「双時間バージョン」「Google Cloud」を捏造せず、RAM/休眠 LLM に言及しません。
- **エディトリアル UI：** 回答上部の 4 つのテキストボタンを、フッターの境界線なし `15×15` SVG アイコンバーに変更（不透明度 `0.45 → 1.0` hover）。サイドバーの `•••` は**本物のフローティングポップオーバー**（`position: fixed`、`z-index: 999`、すりガラス、深い影、外側クリック/Esc で閉じる）。サイドバーフッター（`Viva · Estático · Claro` + `Axia v0.4.0-alpha · .ax`）は `padding-bottom: 14px` で完全表示。回答カードは `rgba(10, 15, 28, 0.78)` ガラス + `blur(22px)`・上部ハイライト・`20px 24px` パディング。タイムラインのコントラスト `rgba(186, 230, 253, 0.85)`。コンポーザー Dock も洗練。

### 2. 4 言語の更新ニュース画面 + 自動自己更新
- **PT / EN / ZH-CN / JA のリリースノート：** 本書はマーカー区切りで 4 言語を収録（GitHub Release とアプリが同じマーカーを使用）。
- **「更新ニュース」画面：** クリーンなエディトリアルモーダル（新バージョン時にインジケータドット付きのトップバー `Novidades` ボタン）、言語タブ、ステータス（最新 / 新バージョンあり / オフライン・ローカルノート / インストール中）、`再確認`・`GitHub で見る`・`今すぐ更新して再起動` ボタン。
- **自動検出：** 起動時にバックグラウンドで `GET /api/update/check` を呼び出し、新バージョンがあればセッションに 1 回ニュース画面を自動表示。オフライン時は内蔵の現行バージョンノートを表示。
- **安全な自己更新：** `POST /api/update/apply` は公式 Release のインストーラのみダウンロード（厳格な許可リスト `https://github.com/Samuklvm/Axia/releases/download/...`）、`SHA256SUMS.txt` と **SHA-256** を照合。インストール版では公式インストーラをスケジュールし、自動的に Aria を閉じて再起動（`AXIA_INSTALL_RELAUNCH=1`）。ソースチェックアウトではクリーンな作業ツリーのみ `git pull --ff-only` を実行。不一致はインストールを中止します。

### 3. Axia-Forge（`.axpkg` v1 + Abliteration + ストリーミング変換）
- **`.axpkg` v1：** `AXPK\x01` ヘッダ、JSON マニフェスト + 内蔵トークナイザ、グローバル/テンソル単位 SHA-256、連続 `256 KiB` ページ（アラインメント検証済み）、ストリーミング `AxpkgWriter` と `max_hot_mib` を守る LRU `AxpkgReader`；コーデック `Q8_EMBED`、`T3_DYADIC_LUT`、`GHP_BANACH_V1`（ロスレス nibble-plane）、`Q16_FIXED`。
- **外科的 Abliteration：** `W' = W - λ r rᵀW`、投影残差 `≈ 1e-16 < 1e-5`、直交エネルギー保持 `100%`（`≥ 99%`）。行列および `.safetensors` ストリーミング対応。
- **ストリーミング変換：** シャード単位 `Safetensors → .axpkg`（稠密 + MoE）とクラウドレシピ `forge_colab_model.py`・`distill_teacher_to_axpkg.py`；CLI `axia forge convert/inspect`。

### 4. ネイティブ C/AVX2 `0-MUL` Axia Engine（`EXP-016`）
- **ネイティブカーネル：** `axia_engine/csrc/axia_engine_avx2.c` を `ziglang cc -O3 -march=native` でビルド。`.s` 全体で **`mul_instructions_total = 0`**（`axia_matvec_q8`/`axia_matvec_q8_add` を含む）かつ AVX2（`ymm`、`vpaddd`、`vpmovsxbd`）を使用。
- **完全 Transformer：** `Q8_EMBED`、二進 RMSNorm、二進 RoPE、GQA + 固定 KV キャッシュ、二進 SwiGLU、`256 KiB` LRU ページング、反ループサンプリング、キャンセル可能ストリーミング（`threading.Event`）。ネイティブ logits は numpy `int64` 参照と**ビット一致**（`max_abs_diff = 0`）、決定的生成、証明用 Transformer で `~511 tokens/s`。
- **統合：** `registro.ax` の reasoner 契約に `engine=axia_engine_native;axpkg=v1;EXP-016` を追加。CLI `axia engine bench/chat`。

### 5. 第 4 世代完全版（`EXP-017`..`EXP-022`）
- **`EXP-017`（LTX-Hoare + Plexus-⊢）：** 二進 PUCT `~9.7 ns/呼び出し`（LUT 16 + `clz`）、整数 CUSUM 誤警報 `0`・平均遅延 `2.3` ステップ、`2 KiB` Bloom-4-gram INT8 が `~0.0023 ms` で `6/6` SEO コピーキャット検出・FP `0`、Copy-Aware LogOdds-TD `0-MUL`（200×200）、`200.0 MiB` 閉予算スウォーム（ピーク `171.9 MiB`）。
- **`EXP-018`（AZ-NullGraph）：** Fisher `4p(1−p)` 自己対戦で静的比 `1.55×`・AZR 比 `1.50×` の情報利得。CSD-3/Q8 零空間投影は `MUL` 演算子 `0`、`1,000` 編集でドリフト `0.0`。連合 Single-Ridge は pooled と一致（`fused/pooled MSE = 1.000`）し崩壊なし。
- **`EXP-019`（Hive-CRDT-Immuno）：** `128` ノード、`30%` churn、最大 `45%` ビザンチン：`roots == 1`、偽造証明受理 `0`、Plumtree + peer-scoring `RMR ≈ 0.41 ≤ 0.60`、`0-MUL` Ville SAVI 隔離が検出 `100%`・誤隔離 `0`、ゼロリーク障壁。
- **`EXP-020`（Kan-EFE-Dialectic）：** ビットセット部分グラフ照合 `0-MUL`（`864` 一致）、汎性質を満たす Kan 拡張、`256 B` `0-MUL` do-EFE LUT、ASPIC+ 討論 `100/100`、直交 `132 B` Bradley-Terry の事実ドリフト `0.000000`。
- **`EXP-021`（CIC-Hankel-RG）：** CIC-3 `>>3s` + `4×65,536` Dipole Sketch Count-Mean-Min `>>16` が `10,000,000` トークンを RSS/ピーク `≈ 16 MiB ≤ 48 MiB`・`0 MUL` で処理。Verbatim-Δ ドリルダウン誤差 `0.001%`、`+100K` フラッドで最大シフト `2`。
- **`EXP-022`（MLS-Diode-QUIC + Fovea-RVQ-Aegis + Axia-VCode-Zero）：** 固定 `64 B / 20 ms` セルで漏洩 `0.0000 bits`；`1,536 B` `0-MUL` WCAG LUT の 4 ゲートが攻撃 `500/500` を遮断し良性 `100/100` を通過。静的監査で IR と `~19` 本の `.s` に `MUL` オペコードなし。

## ドキュメントと検証
- 理論：[`docs/teoria/09_arquitetura_axia_geracao4.md`](docs/teoria/09_arquitetura_axia_geracao4.md)、形式アーキテクチャ：[`docs/arquitetura/09_formato_axpkg_e_engine.md`](docs/arquitetura/09_formato_axpkg_e_engine.md)。
- 全テスト：**55 ファイルで 237 passed, 0 failed, 6 skipped, 0 errors**（100% グリーン）。4 README のリンク検証済み、`EXP-001..EXP-015` の履歴整合性保持（71 ファイル、集約 `dda5e523…b1007b`）、`resultados/run_01` は 101 ファイル（集約 `b5f38f1e…920135`）、`.gguf`/`.axpkg`/`.safetensors` の追跡ゼロ。
- コミット：`794bde1`（クリーン発話 + 反スロップ UI + 4 言語更新）、`d4fcea7`（Forge + Engine + EXP-016）、`21705af`（第 4 世代 EXP-017..022）、リリースコミット `release: v0.4.0-alpha - Axia Geracao 4, Axia-Forge/Engine 0-MUL e Aria Studio refinada`。

## 更新
```powershell
git pull --ff-only
pip install -e ".[desktop]"
aria app
```
**完全な差分：** https://github.com/Samuklvm/Axia/compare/v0.3.0-alpha...v0.4.0-alpha
<!-- /lang:ja -->

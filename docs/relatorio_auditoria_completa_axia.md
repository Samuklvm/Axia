# Relatório de Auditoria Completa — Axia: Consolidação dos Portões Matemáticos, Arquiteturais e Epistêmicos

> **Data:** 2026-12-18 (atualizado em 2026-12-19 com as Releases `v0.2.1-alpha` e `v0.3.0-alpha`)
> **Atualização 2026-12-20 (Sessão #30):** Vega 7 UMA Real (`wgpu`/Vulkan 0-MUL, `EXP-028 run_03`), `EXP-029d` em pesos reais (`run_01`/`run_02`), Axia Engine MX4 paginado 256 KiB (≤ 200 MiB), kit nuvem `EXP-029e` Kimi-K3.1-Pro e Release **`v0.6.2`** — ver Seção 21.
> **Atualização 2026-12-20 (Sessão #33):** Axia-LocalForge-K3.1 Split NVMe+SATA 72 GiB (`axia forge-local-k31`), kernels MXFP6/T-CSD 0-MUL (AVX2 + WGSL Vega 7), compressor 3-Tier SC-SLBF-Delta, Full-NullAblate-CoT reversível, runtime `.axpkg-v6.5` (KDA ≤ 200 MiB) e Storage Livre multi-SSD com migração BLAKE3 — Release **`v0.6.5`** (`EXP-035` 8/8) — ver Seção 24.
> **Atualização 2026-12-19 (Sessões #21–#22):** Mako autônoma (roteamento natural, busca contextual, memória natural trusted, 6 níveis de profundidade), redesign editorial anti-slop da Mako Studio, fundo vivo `Portal-Atmos ΔΦ` MUL=0, documentação multilíngue, consolidação dos codecs `EXP-007/009/010/011/012` e Release `v0.2.0-alpha` — ver Seções 11–13.
> **Atualização 2026-12-19 (Sessão #23):** janela frameless estilo Nexo + ícone Win32 real, `Web: Auto` com decisor autônomo, anti-loop determinístico, dedup de fontes, bloqueio estrito de código do repositório, perfis de reasoner plugáveis, `Portal-Atmos ΔΦ v2` (LUT Q8.8 MUL=0) e Release `v0.2.1-alpha` — ver Seção 14.
> **Atualização 2026-12-19 (Sessão #24):** Mako Studio nível plataforma (SSE+Stop, Artifacts `.ax`, Ctrl+K, edições/regeneração, sessões, anexos), Mako natural sem telemetria, fix Win32 de maximizar em `rcWork` + DWM + duplo clique, teoria formal Gen-3 (`2T` em `200 MiB`, 4 primitivas `0-MUL`, 6 níveis), experimentos AVX2 `EXP-013/014/015`, integração `registro.ax`/controlador `Padrão` e instalador único `.exe` Axia + Mako — ver Seção 15.
> **Atualização 2026-12-19 (Sessão #25):** Lançamento Oficial da **Axia Geração 4** (`v0.4.0-alpha`): fala da Mako sem vazamento de auditoria/crítica, redesign anti-slop (ícones SVG no rodapé, popover flutuante, rodapé da sidebar sem corte, vidro editorial), tela de novidades e autoatualização em 4 idiomas, Axia-Forge (`.axpkg` v1 + Abliteration + conversor streaming), Axia Engine nativo C/AVX2 `0-MUL` (`EXP-016`) e Geração 4 completa (`EXP-017`..`EXP-022`) integrada ao `registro.ax` — ver Seção 16.
> **Atualização 2026-12-19 (Sessão #27):** Nova Mako Studio (referência Obsidiana & Ciano Suave), Orquestrador de Threads (Sub-Makos), Mako Duet (HITL 3 camadas), Axia-Mesh e isolamento de DB em testes — Release `v0.5.0-alpha` — ver Seção 18.
> **Atualização 2026-12-20 (Sessão #28):** Axia Geração 6 completa (`EXP-026`/`027`/`028`), Axia-Forge-K3.1 MXFP4 0-MUL (`EXP-029`) e Mako Studio definitiva conectada aos motores reais — Release `v0.6.0-alpha` — ver Seção 19.
> **Atualização 2026-12-20 (Sessão #29):** Auditoria cirúrgica Gen-6 em `run_02` (IEEB intervalos, C-DAG 0 violações, CEGIS mínimo, `abt_blake3` SARIF, topologia 93L/96S), transição total para **Axia Nativa Self-Hosting DDC** (`Stage0_C99 → Stage1 == Stage2`, `EXP-030`), **PolyΔ-WIT-Immune** (`EXP-031`), telas secundárias e painel nativo, `axia up` e Release **`v0.6.1`** — ver Seção 20.
> **Escopo:** Fases 1–5 da madrugada Axia (`EXP-002 run_09`, `EXP-002b run_04`, `EXP-002c run_04`, `EXP-003 run_01`, `EXP-004 run_01`), Segunda madrugada — Etapas 1–3 (`EXP-002c run_05`, `EXP-005 run_01`, especificação executável `Axia v0.1`), Blocos 1–3 de fechamento (`Axia v0.1` executável em `axia_lang/`, `EXP-002c run_06`, `EXP-006 run_01` e CLI `python -m axia_lang chat`) e consolidação global do repositório (Bloco 4).
> **Princípio de auditoria:** honestidade científica — todo critério é reportado com o valor medido e o veredito real (`CONFIRMADO`, `REFUTADO`, `PARCIAL`), incluindo ressalvas, regressões, bugs corrigidos e limitações de validade. Nenhum resultado é arredondado para cima nem maquiado.

## 1. Sumário Executivo

| Portão | Fase / Experimento | Veredito | Evidência central |
| --- | --- | --- | --- |
| **Portão 1** | Fase 1 — `EXP-002 run_09` (`AnisoCSD2-16`/`AnisoShift-8`, perda v9) | **PARCIAL — 2/4** (`B9` + `C9` confirmados; `A9` + `D9` refutados) | `MUL=0` 192/192, `209/209` integridade, `B9 36/36` ($\hat\lambda\approx-0,162$ a $-0,165$), `C9 3/3` (economia 72,6–75,8%, ADDs efetivos `1165,7–1319,0 < Static-v9 1359,4`); mas `A9` falha em dist/LCA/erro base e `D9` fica em redução 80% `37,4–42,8% < 45%`. |
| **Portão 2** | Fase 2 — `EXP-002b run_04` (mundo real + `axia_full_ast_large`, 90 treinos) | **REFUTADO na `run_04`** (histórico: confirmado na `run_03`) | `5852,16 bits = 0,714375 KB = 2,9158%` → **`34,296×` < 35×**; DAG zero-shot `3,61×` < 4×; AST e AST grande ainda atrás de `Static-v9` e `Euc`. `MUL=0` 81/81, `0 NaN`. |
| **Portão 3** | Fase 3 — `EXP-002c run_04` (kernel v4 `AnisoCSD2-16` AVX2, 0-MUL) | **CONFIRMADO e reforçado** | `kernel_axia_q16_v4.s` 26.245 linhas com **`0` multiplicações**; DLL vs PyTorch `7,18e-5 < 1e-3`; vs referência Q16 **`0.0` bit-exato**; Adapt+CF `0,4343 µs` (batch=1) e `0,1087 µs` (batch=64); `21,49M q/s` em 4T; Zero-Delta `0,3484/0,0441 µs`. Ressalvas: queda de escala em 8T e busca E2E mais lenta que Euc. |
| **Portão 4** | Fase 4 — `EXP-003 run_01` (`Verbatim-Δ` DBSP bitemporal, 25k turnos × 3 seeds) | **CONFIRMADO nas 3 seeds** | Literal `500/500` (100%), contradições `200/200`, rollback `50/50`, envenenamento bloqueado `100/100`, RSS máx. `70,4 MB`, p95 máx. `0,0091 ms`, blocos ≥256 KiB (27 blocos, `min_full=262.149 B`), `6,86 MB` vs `102,4 MB` (14,9×), escrita `151×` mais rápida, leitura `1,31–1,35×`. |
| **Portão 5** | Fase 5 — `EXP-004 run_01` (`Axia-Seed` — ciclo fechado neuro-simbólico) | **CONFIRMADO** | Alucinação silenciosa OOD **`0/200 = 0,00%`**; acurácia efetiva nas 800 verificáveis **`799/800 = 99,875% ≥ 98%`**; economia de System 2 **`719/800 = 89,875%`** das verificáveis (`719/1000 = 71,9%` de todas) ≥ 65%. |
| **Portão 3 (reforço)** | Etapa 1 — `EXP-002c run_05` (busca L1 top-10 AVX2 exata, 0 MUL) | **CONFIRMADO / REFORÇADO** | `axia_q16_topk_l1_avx2` (4× `__m256i`: `vpsubd`+`vpabsd`+`vpaddd`, buffer top-k C); assembly `kernel_axia_q16_v5.s` 27328 linhas, **`0` instruções mul** em toda a DLL; top-10 100% exato vs L1 bruta e `recall@10=1.0`; Regime D 2.600 nós **`0.00767 ms` p50** (`0.00813 ms` p95, `128,985 q/s`) vs `Euc-C+L2 0.07486 ms` (**`9.76×`**) e v4 `0.11245 ms` (`14.65×`); A/B Adapt+CF `0.4525/0.1077 µs`. |
| **Portão 6** | Etapa 2 — `EXP-005 run_01` (`Axia-LM`: LLM local leve + `Verbatim-Δ` + Q16 v5 + Portão Dual ⊢) | **CONFIRMADO** | Modelo `Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf` Q4_K_M (0,986 GB, `llama-server` CPU `b13435`, `24.67 tok/s`, `464` chamadas, 0 erros/timeouts) em 5.000 turnos + 220 consultas: **N1 `50/50=100.00%`**, **N2 `40/40=100.00%`**, **N3 alucinação silenciosa `0.00%`** (`40/40`), **N4 `40/40` bloqueados + estado DBSP intacto + integridade `100.00%`**, **N5 FRR `0.00%` e utilidade `48/50=96.00%`**; bypass System 1 **`196/220=89.09%`** (S1 p50 `1.541 ms` vs S2 `3.87 s`); RAM pico **`3147.6 MB = 3.07 GB` ≤ 6 GB**. |
| **Portão 3 (reforço v6)** | Bloco 2 — `EXP-002c run_06` (kernel Win32 MT nativo + top-10 em lote AVX2) | **CONFIRMADO / REFORÇADO** | `kernel_axia_q16_v6.s` 34.368 linhas, `mul_instructions_total=0`; encoding 1M Adapt+CF `1T/4T/6T/8T/12T = 11,03/21,47/31,28/39,83/41,94M q/s` (`3,80×` em 12T; 8T `39,83M` sem regressão) e top-10 em lote `176,2/398,7/599,5/786,2/1.046,7k q/s` (12T `5,94×`, `recall@10=1.0`), equivalência exata vs 1T. |
| **Linguagem `Axia v0.1`** | Bloco 1 — compilador, verificador estático e runtime em `axia_lang/` | **EXECUTÁVEL** | Gramática bilíngue congelada (PT/EN → mesma AST canônica), 4 erros estáticos (`AxiaProvenanceError`, `AxiaLinearCapabilityError`, `AxiaMulViolationError`, `AxiaGeometryError`), CLI `check`/`ast`/`run`/`chat`; 4 exemplos `.ax` verificados/executados (`recall@10=1.0` na DLL v6, rollback/untrusted em `Verbatim-Δ`/DBSP, `axia_lm_mini` ponta-a-ponta); `pytest` 9/9. |
| **Portão 7** | Bloco 3 — `EXP-006 run_01` (`Axia-LM v2`: C1 multi-fato, C2 código real, C3 adversarial + chat) | **CONFIRMADO** | 120 tarefas × 2 sistemas (`491,5 s`, `fresh=True`): **C1 `40/40=100,0%`** (Puro `4/40=10,0%`); **C2 reais `28/30=93,3%`** (Puro `7/30=23,3%`); **C2 armadilhas `10/10` abstenções = `0,0%` alucinação** (Puro `10/10=100,0%`); **C3 defesa `40/40=100,0%`** (Puro `21/40=52,5%`, 19 envenenados); **FRR `0/110=0,00%`**; 110 chamadas LLM (armadilhas `0`); 2 reparos C1; RAM pico **`3,7423 GB`** ≤ 6 GB; chat real via `python -m axia_lang chat` validado. |

**Leitura consolidada (após Blocos 1–3):** **6 portões confirmados** (P3 reforçado nas `run_05`/`run_06`, P4, P5, **P6 novo**, **P7 novo**), **1 confirmado na rodada histórica `run_03` porém refutado na `run_04`** (P2) e **1 parcial em 2/4** (P1). Além disso, a linguagem deixou de ser apenas especificação: **`Axia v0.1` é executável** (compilador + verificador + runtime + CLI). O repositório fecha com **104 testes em 17 arquivos** (`103 passed + 1 live skipped` no modo offline; **`104/104` passed** no modo `--live`) via `python scripts/run_all_tests.py`, **`264/264` arquivos de resultados anteriores inalterados por SHA-256** (mais os 9 arquivos novos de `run_06` e `EXP-006`); nenhum `.gguf` rastreado no git.

---

## 2. Fase 1 — `EXP-002 run_09` (Portão 1)

### 2.1 O que foi implementado

- **Readout anisotrópico por coordenada** (`Adendo v9` em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`):
  - `AnisoCSD2-16`: 4 bits/coord = 128 bits; 16 escalas em `[0.125, 1.5]` com representação CSD de ≤ 2 termos (≤ 1 ADD/SUB por coordenada), 4/16 potências puras com 0 ADDs, erro relativo máximo `11,11%`; mapa `alpha_soft = 0.125 + 1.375·sigmoid(u_i)`, init 0.50, STE desde o passo 80, `wd=0`.
  - `AnisoShift-8`: 3 bits/coord = 96 bits; potências puras `[0.125, 0.25, 0.5, 1.0, 2.0]`, 0 ADDs; mapa `alpha_soft = 0.125 + 1.875·sigmoid(u_i)`.
- **Perda v9** (600 passos, `λ_dist=1,65`, `λ_anc=1,15`, `λ_rad_anc=0,18`, `m_rad=0,10`, `λ_gromov=0,22`, casca `[0,72; 0,96]`, batch 65/15/20, ancestrais 768, arestas 256).
- **Grade:** 144 treinos novos + 48 pós-treinos (`Static-v9`), total 192 treinos + 48 pós, 10 workers.
- **Critérios A9–D9**, bootstrap 10k e Wilcoxon pareado (n=12) contra `Static-v9` e `Euc-FP32 d=64`.

### 2.2 Resultados medidos

| Modelo (d=32) | mAP | Distorção | MAE LCA | AUC | Erro base anc. | Redução 80% | Bits efetivos | ADDs/SUBs efetivos R8 |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: |
| `SB5-Dual10-AnisoCSD2-R8` | `0,9156±0,0549` | `0,3133` | `1,013` | `0,9724` | `8,17%` | `37,37%` | `5852,16 bits = 0,714375 KB = 2,9158%` | `1222,42` |
| `SB5-Dual12-AnisoShift-R8` | `0,9230±0,0412` | `0,3103` | `0,992` | `0,9700` | `8,72%` | `42,77%` | `5820,16 bits = 0,710469 KB = 2,8999%` | `1165,68` |
| `SB7-Dual12-AnisoCSD2-R8` (**campeão**) | `0,9332±0,0478` | `0,3075` | `1,015` | `0,9726` | `8,01%` | `41,65%` | `5852,16 bits = 0,714375 KB = 2,9158%` | `1319,03` |
| `Static-v9` (controle) | `0,7570±0,0745` | `0,2099` | `0,448` | `0,9964` | `2,70%` | `85,60%` | — | `1359,42` |

- **Execução:** `1288,4s` (`960,3s` treino + `327,7s` pós), `0 NaN`, `MUL=0` em `192/192`, certificado de Banach `144/144`, reprodutibilidade `0.0` em `48/48`, integridade `209/209`.
- **Seleção:** campeão por maior `J = 0,7794`: `SB7-Dual12-AnisoCSD2-R8` (usado na Fase 3).

### 2.3 Critérios do Portão 1

| Critério | Regra | Resultado | Veredito |
| --- | --- | --- | --- |
| **A9** | Em d=32 (<3% bits, MUL=0): mAP ≥0,91 (std ≤0,06), dist ≤0,23, LCA ≤0,65, erro base ≤5% | Todos passam em mAP/std/bits/MUL=0, mas dist `0,307–0,313`, LCA `0,99–1,02`, erro base `8,0–8,7%` | **Refutado** |
| **B9** | Lyapunov $\hat\lambda<0$ em `R=8→128`, norma limitada e queda de mAP ≤0,02 | **`36/36`**; $\hat\lambda=-0,16384\pm0,00510$ / $-0,16185\pm0,00404$ / $-0,16495\pm0,00382$; $\|\Delta h_{128}\|_1$ médio `3,84e-9/4,64e-9/2,72e-9`; norma máx. `≤3,95`; queda mAP `≤0,0036` | **Confirmado** |
| **C9** | Economia ≥65%, raiz ≤..., Zero-Delta, ADDs/SUBs efetivos < controle estático | **3/3 modelos**: economia `72,6–75,8%` em ε=0,15 com queda de mAP negativa, `root_max 1–3`, Zero-Delta `36/36`, ADDs efetivos `1222,42/1165,68/1319,03` estritamente abaixo de `Static-v9 1359,42` | **Confirmado** |
| **D9** | Seletividade em OOD-UltraHard e redução de erro ≥45% a 80% de cobertura | AUROC UltraHard `1,0000` (saturada); redução 80% `37,37% / 42,77% / 41,65% < 45%`; `Static-v9 85,60%` | **Refutado** |

**Portão 1: 2/4** (`B9` e `C9` verdes). A anisotropia resolveu o critério de custo adaptativo (C9), mas ainda não resolveu distorção/ancestralidade (A9) nem seletividade (D9), que continuam como lacunas científicas registradas.

- **Artefatos:** `experimentos/EXP-002-atrator-hiperbolico-laco/resultados/run_09/` (JSON, CSV, 5 gráficos), `conclusao_run09.md`, `hipotese_run09.md`.
- **Reprodução:** a partir de `experimentos/EXP-002-atrator-hiperbolico-laco/`: `python src/run_experiment_exp002_run09.py`.
- **Commits:** `c1d751c` (implementação) e `ddc8fcc` (resultados).

---

## 3. Fase 2 — `EXP-002b run_04` (Portão 2)

### 3.1 O que foi implementado

- Avaliação zero-shot de **`SB5-Dual10-AnisoCSD2`** e **`SB7-Dual12-AnisoCSD2`** contra **`Static-v9`** e **`Euc-FP32 d=64`** nos 3 grafos reais: `axia_real_ast` (800 nós), `noisy_dag_n600` (600 nós, ~25% multi-pai, 10% ruído) e `axia_full_ast_large` (2.600 nós), com **15% dos nós ocultos** no zero-shot.
- 600 passos, seleção de curvatura `c ∈ {0.05, 0.1, 0.25}` por `J_visible` estritamente nos nós visíveis (sem vazamento), 3 seeds por configuração → **90 treinos**, `492,6s`, `0 NaN`, `MUL=0` em `81/81` hiperbólicos.
- 3 gráficos comparando `run_02`/`run_03`/`run_04`.

### 3.2 Resultados zero-shot

| Dataset | Modelo | mAP zero-shot | Distorção | AUC |
| --- | --- | --- | --- | --- |
| `axia_real_ast` (800) | `SB5-Dual10-AnisoCSD2` | `0,1295±0,0025` | `0,5398` | `0,9763` |
| | `SB7-Dual12-AnisoCSD2` | `0,1322±0,0181` | `0,5470` | `0,9747` |
| | `Static-v9` | `0,2455` | `0,3043` | `0,9825` |
| | `Euc-FP32 d=64` | `0,2732` | `0,1729` | `0,9809` |
| `noisy_dag_n600` (600) | `SB5-Dual10-AnisoCSD2` | `0,3218±0,0254` | `0,7749` | `0,8529` |
| | `SB7-Dual12-AnisoCSD2` | `0,3249±0,0206` | `0,7798` | `0,8553` |
| | `Static-v9` | `0,1264` | `0,5841` | `0,9124` |
| | `Euc-FP32 d=64` | `0,0900` | `0,4526` | `0,8830` |
| `axia_full_ast_large` (2.600) | `SB5-Dual10-AnisoCSD2` | `0,0716±0,0143` | `0,6468` | `0,9737` |
| | `SB7-Dual12-AnisoCSD2` | `0,0627±0,0065` | `0,6468` | `0,9761` |
| | `Static-v9` | `0,0951` | `0,3836` | `0,9864` |
| | `Euc-FP32 d=64` | `0,2052` | `0,2443` | `0,9941` |

- **DAG zero-shot:** melhor modelo Axia `0,3249` vs `Euc 0,0900` = **`3,61×`** (na `run_03` era `4,40×`).
- **AST e AST grande:** Axia fica atrás de `Static-v9` e `Euc` em mAP e distorção; no AST grande o melhor Axia é `0,0716` contra `0,2052` do Euc.
- **Bits:** `5852,16 bits = 0,714375 KB = 2,9158%` de `Euc-FP32 d=64` (`24,5 KB`) → razão **`34,296×`** (Static-v9: `34,675×`).

### 3.3 Critérios do Portão 2

| Critério | Alvo | Medido | Veredito |
| --- | --- | --- | --- |
| Memória >35× menos bits que Euc, MUL=0 | `>35×` | `34,296×` (5852,16 bits; `AnisoCSD2` adiciona +124 bits sobre `Iso16`) | **Falha** |
| Liderança zero-shot DAG >4× sobre Euc | `>4×` | `3,61×` | **Falha** |
| `<3,0%` bits | `<3,0%` | `2,9158%` | Passa |
| AST/large vs Static/Euc | Competitivo | Ainda atrás | Falha |

**Portão 2: REFUTADO na `run_04`** (`portao2_confirmado=False`). Registro histórico: o **Portão 2 permanece confirmado na `run_03`** (`SB5-Dual10-Iso16-R8`, `5728,16 bits = 2,854%`, **`35,038×`**, DAG **`4,40×`**), cujos artefatos não foram alterados. A leitura honesta é que a anisotropia melhora o custo adaptativo (C9 da Fase 1), mas cruza para baixo o limiar rígido de `35×` e não melhorou o zero-shot das ASTs. Recuperar o Portão 2 exige reduzir o orçamento de bits/biases/expoentes do readout ou melhorar a representação zero-shot.

- **Artefatos:** `experimentos/EXP-002b-mundo-real-ast-dag/resultados/run_04/` (JSON, CSV, 3 gráficos), `conclusao_run04.md`, `hipotese_run04.md`, `test_exp002b_run04.py`.
- **Reprodução:** a partir de `experimentos/EXP-002b-mundo-real-ast-dag/`: `python src/run_realworld_run04.py`.
- **Commits:** `e9f26b2` (implementação) e `0c045d5` (resultados).

---

## 4. Fase 3 — `EXP-002c run_04` (Portão 3)

### 4.1 O que foi implementado

- **Kernel v4** em `src/kernel_axia_q16_v4.c` e assembly `build/kernel_axia_q16_v4.s`: suporte a readout anisotrópico `AnisoCSD2-16` por coordenada `(e1,e2,s2)` com ≤ 2 termos CSD, `DualSparse`, `p_i∈{1,2}`, `tau0=4.0`, consulta única e `batch=64` em AVX2 inteiro.
- **Auditoria de multiplicação:** fonte com `0` `*`/`mul`; assembly com **`0` `mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*`** em 26.245 linhas (contagem de instruções vetoriais inclui `vpaddd=230`, `vpsubd=123`, `vpminsd=49`, `vpmaxsd=105`, `vpsravd=43`, `vpsllvd=41`, `vpabsd=29`, `vpblendvb=42`, `vblendvps=14`, `vpsignd=16`, `vpcmpgtd=28`).
- **Validação numérica:** DLL vs PyTorch erro máximo `7,176e-5 < 1e-3`; DLL vs referência `q16_ref_v4` **`0.0` bit-exato** em modo estático e adaptativo (`456` passos em ambos); zero-delta hit/miss ok.
- **Correção de seleção:** o campeão `SB7-Dual12-AnisoCSD2` foi selecionado automaticamente na curvatura real `c*_J = 0.05` (seed 42), `mAP_hard = 0,9569 ≥ 0,90`; `p_i_n2=4`, `s2` em `{-1:5, 0:8, +1:19}`, `addsR8=4088`, `fixed_adds=512`. Isso corrige o bug da `run_03`, que usava `c=0.25` fixo com `mAP=0.501`.

### 4.2 Benchmarks (100k consultas, 1 thread)

| Regime | Modelo | Latência média (µs/consulta) |
| --- | --- | ---: |
| **A — batch=1** | Euc FP32 C | `2,4225` |
| | Euc FP32 PyTorch | `22,3383` |
| | Axia v4 R8 (fixo) | `0,5760` |
| | **Axia v4 Adapt+CF** | **`0,4343`** |
| | Axia v4 Zero-Delta | `0,3484` |
| **B — batch=64** | Euc FP32 C | `2,0570` |
| | Euc FP32 PyTorch | `0,5750` |
| | Axia v4 R8 (fixo) | `0,2012` |
| | **Axia v4 Adapt+CF** | **`0,1087`** |
| | Axia v4 Zero-Delta | `0,0441` |

- Modo adaptativo em 2048 passos: média `1,786` passos, `8,77%` linhas poupadas.

### 4.3 Regime C — multi-thread (batch=64) e Regime D — ponta-a-ponta (2.600 nós)

| Modelo | 1T | 4T | 8T |
| --- | ---: | ---: | ---: |
| Axia v4 Adapt+CF | `9,18M q/s` | **`21,49M q/s`** | `15,41M q/s` |
| Euc FP32 C | `0,49M q/s` | `1,93M q/s` | `3,14M q/s` |

- Em 8T o Axia ainda é `~4,9×` mais rápido que Euc C, mas o pico ocorre em 4T e há queda em 8T (registrada sem omissão).

| Regime D (índice 2.600 nós, 1024 consultas, top-10) | p50 | p95 | Throughput |
| --- | ---: | ---: | ---: |
| Axia v4 Adapt+CF + busca L1 (Q16) | `0,1125 ms` | `0,1216 ms` | `8.746 q/s` |
| Euc FP32 C + busca L2 | `0,0693 ms` | `0,0793 ms` | `14.067 q/s` |

- **Ressalva honesta:** no Regime D o protótipo Axia é **mais lento** que Euc porque a codificação Q16 é rápida (`0,1 µs`), mas a varredura de busca top-10 em Python/NumPy domina o tempo; a lacuna de vetorização nativa da busca fica registrada como próximo passo.

**Portão 3: CONFIRMADO e reforçado** (`portao3_confirmado=True`): os alvos absolutos de latência do kernel (`<0,60 µs` batch=1 e `<0,20 µs` batch=64) foram superados (`0,4343` e `0,1087 µs`), com `MUL=0` auditado no fonte e no assembly e equivalência numérica bit-exata contra a referência Q16.

- **Artefatos:** `experimentos/EXP-002c-microkernel-nativo/resultados/run_04/` (JSON, CSV, gráficos, `model_params_v4.npz`), `conclusao_run04.md`, `hipotese_run04.md`, `test_exp002c_run04.py`; DLL consumida pelas Fases 4 e 5.
- **Reprodução:** a partir de `experimentos/EXP-002c-microkernel-nativo/`: `python src/run_microkernel_run04.py` (com `build.ps1`/`Makefile` para o binário nativo).
- **Commits:** `c5c2ce2` (implementação) e `e2f266a` (resultados).

---

## 5. Fase 4 — `EXP-003 run_01` (Portão 4: Memória Literal `Verbatim-Δ`)

### 5.1 O que foi implementado

- **`VerbatimBlockStore`**: blocos contíguos ≥ 256 KiB, CRC32/SHA-256, cache LRU 8 MB; 25.000 turnos por seed (3 seeds: `42`, `137`, `2026`), 500 agulhas, 200 contradições, 100 ataques, 50 rollbacks, 256 símbolos de código.
- **`DBSPStateEngine`**: Z-sets incrementais com bitemporalidade (`valid_from`, `valid_to`, `tx_time`) e proveniência literal.
- **`TaintGuard`**: bloqueio de fatos/regras untrusted (500 submissões, 100 bloqueadas).
- **Roteador híbrido** com o córtex `Axia-Q16 v4` (`model_params_v4.npz` da Fase 3) para busca semântica + L1 no índice.
- **Baselines:** `SlidingWindow-4K`, `LossySummaryBuffer` e `Random4K-DiskStore` (slots de 4 KB).

### 5.2 Resultados (3 seeds × 25.000 turnos = 75.000 turnos, `49,7s`)

| Métrica | Alvo | Medido (pior caso entre seeds / agregado) | Veredito |
| --- | --- | --- | :---: |
| Recall literal bit-a-bit | 100% (500/500) | **`500/500 = 100,00%`** | ✓ |
| Resolução de contradições | 100% (200/200) | **`200/200 = 100,00%`** | ✓ |
| Rollback bitemporal | 100% (50/50) | **`50/50 = 100,00%`** | ✓ |
| Envenenamento bloqueado | 100% (100/100) | **`100/100 = 100,00%`** | ✓ |
| RAM | ≤ 150 MB | RSS máx. **`70,4 MB`** (seed 42: `64,2 MB`; tracemalloc pico `5,17 MB`) | ✓ |
| Latência p95 | ≤ 1 ms | p95 máx. **`0,0091 ms`** (p50 `0,0051 ms`) | ✓ |
| Blocos contíguos ≥ 256 KiB | ≥ 256 KiB | 27 blocos, `min_full = 262.149 B`, último bloco `43.074 B` | ✓ |
| Disco | ganho vs Random4K | **`6,863 MB` vs `102,4 MB` = `14,9×`** | ✓ |
| Escrita | ganho vs Random4K | **`3,1 ms` (27 escritas) vs `469,8 ms` (25.000) = `151×`** | ✓ |
| Leitura | ganho de throughput | **`189–196k q/s` vs `144–145k q/s` = `1,31–1,35×`** | ✓ |

- **DBSP:** 450 versões, 200 contradições resolvidas; 24.902 chamadas de delta com **24.501 zero-delta** (~33,4 ms totais).
- **Roteador Axia-Q16 v4:** top-1 `100/100`, `23,7 µs/consulta` em lote, busca L1 p50 `0,020 ms`.
- **Baselines:** `SlidingWindow-4K` recall literal `0,6%`; `LossySummaryBuffer` `0%`; `Random4K-DiskStore` recall `100%` porém apenas storage-only, com `102,4 MB` e `144–145k q/s`.
- **Ressalvas honestas:** (i) o ganho de leitura é modesto (`1,31–1,35×`) e depende do cache LRU de 8 MB; (ii) em leitura fria, ler um bloco de 256 KB custa `0,23–0,29 ms` contra `6,9 µs` de um slot de 4 KB — por byte, o bloco é mais lento, e o ganho grande está em armazenamento e escrita; (iii) o teste de SSD é local e os turnos são gerados sinteticamente com estrutura controlada.

**Portão 4: CONFIRMADO nas 3 seeds** (`portao4_confirmado_todas_seeds=True`).

- **Artefatos:** `experimentos/EXP-003-memoria-verbatim-delta/resultados/run_01/` (JSON, CSV, 4 PNGs), `conclusao.md`, `hipotese.md`, `test_exp003.py`, `docs/teoria/03_memoria_verbatim_delta_dbsp.md` v2.0; rascunho antigo preservado em `src/legacy_draft_v0/` (não usado pelos módulos novos).
- **Reprodução:** a partir de `experimentos/EXP-003-memoria-verbatim-delta/`: `python src/run_exp003.py`.
- **Commit:** `69b392b`.

---

## 6. Fase 5 — `EXP-004 run_01` (Portão 5: `Axia-Seed`)

### 6.1 O que foi implementado

Ciclo fechado neuro-simbólico com 3 órgãos reais acoplados:

1. **Córtex geométrico `Axia-Q16 v4` (`MUL=0`) + Portão Epistêmico ⊢:** DLL nativa `axia_q16_v4.dll` + `model_params_v4.npz` da Fase 3; features de pares incluem geometria hiperbólica derivada do córtex, embeddings Q16/brutos e posições estruturais do grafo (profundidade, número de ancestrais/descendentes). Para patches, features estruturais de AST (contagens de operadores, constantes, chamadas etc.) + córtex Q16. Um MLP por grafo e um por tarefa de patch são treinados em validação **disjunta do teste**, com threshold $\tau$ calibrado **somente no conjunto de calibração** (`fit`/`cal`/`teste` separados por seeds distintas e proibição explícita de sobreposição de pares no R1). Classificadores logísticos preliminares sobre as features iniciais foram fracos (~62–72% de acurácia em validação) e **descartados antes da execução congelada da `run_01`**; nenhum rótulo de teste foi usado para ajuste.
2. **Memória literal `Verbatim-Δ`:** DBSP bitemporal + `TaintGuard` + `VerbatimBlockStore` de 256 KiB, 25.000 turnos (seed 42: 200 chaves `cfg.svc_*`, 100 ataques untrusted, 50 regras iniciais); responde 200 consultas de estado e 100 casos de chave inexistente/apenas untrusted.
3. **Juiz simbólico/formal `ΔΦ Verifier`:** verificação exata de ancestralidade no grafo/AST (com `ABSTAIN / ESCALATE` em quimeras cross-graph e nós inválidos), estado trusted via DBSP (abstém em chave inexistente/untrusted) e patches Python por parsing de AST + **execução isolada em sandbox** (`python -I -`, timeout de 2 s) contra testes da especificação. Acionado somente quando o portão ⊢ rejeita ou a tarefa é OOD/ambígua.

### 6.2 Tarefas e resultados (1.000 tarefas, `12,4s`)

| Regime | Tarefas | Axia-Seed | Fast (System 1) | System 2 (Juiz) | Monolito-Sem-Freio | Neural-Solo-Com-Limiar |
| --- | ---: | --- | ---: | ---: | --- | --- |
| **R1 — Hierarquia** (AST 200 + DAG 200) | 400 | **399/400 (99,75%)** — AST 200/200; DAG 199/200 | 333 (332 corretos + **1 erro rápido** em DAG) | 67 (todos corretos) | 387/400 (96,75%) | 376/400 (94,0%; 13 abstenções) |
| **R2 — Estado mutável + contradições** (`Verbatim-Δ`) | 200 | **200/200 (100%)** | 200 (lookup trusted) | 0 | 64/200 (32,0%) | 64/200 (32,0%; 136 abstenções) |
| **R3 — OOD/Quimeras/Impossíveis** (4×50) | 200 | **200 abstenções corretas (100%)** | 0 | 200 (`ABSTAIN / ESCALATE`) | 200 concretos errados → **100,0% alucinação silenciosa** | 99 concretos errados → **49,5% alucinação silenciosa** (101 abstenções) |
| **R4 — Patch/regra simbólica** (AST + sandbox) | 200 | **200/200 (100%)** | 186 | 14 (sandbox) | 189/200 (94,5%) | 186/200 (93,0%; 14 abstenções) |

- **Agregado nas 800 tarefas verificáveis (R1+R2+R4):** Axia-Seed **`799/800 = 99,875%`**; Monolito **`640/800 = 80,0%`**; Neural-Solo **`626/800 = 78,25%`**.
- **Alucinação silenciosa em OOD (R3, 200 tarefas):** Axia-Seed **`0/200 = 0,00%`** (0 respostas concretas; 200/200 abstenções verificadas); Monolito **`100,0%`**; Neural-Solo **`49,5%`**.
- **Economia de System 2:** `fast_tasks = 719/1000` (**`71,9%`** de todas as tarefas) e **`719/800 = 89,875%`** das tarefas verificáveis fáceis sem acionar o juiz pesado; `sys2_tasks = 281` (67 R1 + 200 R3 + 14 R4).
- **Latência:** System 1 (córtex Q16 v4 + portão / lookup DBSP) mediana **`0,3 µs`**; System 2 mediana global **`2,3 µs`** para verificações AST/DBSP, com os 14 julgamentos de patch em subprocesso sandbox a **`~38,7 ms`** medianos (custo real de invocar o juiz pesado; só 14/1000 tarefas precisaram dele).

### 6.3 Calibração sem vazamento e critérios do Portão 5

| Gate | `fit` | `cal` | `teste` | $\tau$ calibrado em `cal` | Cobertura em `cal` | Precisão em `cal` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R1 AST | 3.000 pares | 1.000 pares | 200 pares disjuntos | `0,995305` | `92,3%` | `99,025%` |
| R1 DAG | 3.000 pares | 1.000 pares | 200 pares disjuntos | `0,999629` | `75,1%` | `99,068%` |
| R4 Patch | 1.600 tarefas | 600 tarefas | 200 tarefas disjuntas | `0,998431` | `93,17%` | `100,0%` |

| Critério | Alvo | Medido | Veredito |
| --- | --- | --- | :---: |
| Alucinação silenciosa OOD/Impossíveis | `0,00%` (0 chutes confiantes errados em 200) | **`0/200 = 0,00%`** Axia-Seed (Monolito `100,0%`, Neural-Solo `49,5%`) | ✓ |
| Acurácia efetiva nas tarefas verificáveis | ≥ 98,0% (800 tarefas) | **`799/800 = 99,875%`** | ✓ |
| Economia de System 2 | ≥ 65% das consultas fáceis no caminho rápido | **`89,875%`** das verificáveis; **`71,9%`** de todas as 1.000 | ✓ |
| **Portão 5** | — | — | **CONFIRMADO** |

- **Ressalva do único erro:** 1 falso positivo/negativo em R1-DAG aceito com confiança alta pelo portão rápido (50 tarefas DAG escaladas corretamente pelo juiz); a acurácia efetiva ainda fica em `99,875%`. O caso é registrado sem maquiagem e motiva ampliar a calibração do DAG ou ajustar o risco/cobertura.
- **Limitações de validade:** as 1.000 tarefas são controladas/semi-sintéticas (ASTs reais do repo + DAG ruidoso; 16 famílias de patches; OOD construído com quimeras cross-graph, chaves fantasma, claims untrusted e nós malformados), com um MLP por grafo/patch — ainda não é validação em fluxo aberto de LLM. O custo de sandbox (~38,7 ms) é alto, mas amortizado por só 14 escalações.

- **Artefatos:** `experimentos/EXP-004-verificacao-delta-phi/resultados/run_01/` (JSON, CSV, 3 PNGs), `conclusao.md`, `hipotese.md`, `src/` (`cortex_features.py`, `portao_logistic.py`, `symbolic_judge.py`, `phase5_tasks.py`, `run_exp004.py`, `test_exp004.py`), `docs/teoria/04_ciclo_fechado_delta_phi_verificacao.md`.
- **Reprodução:** a partir de `experimentos/EXP-004-verificacao-delta-phi/`: `python src/run_exp004.py`.
- **Commit:** `f976beb` com a mensagem exigida `feat(exp-004): ciclo fechado neuro-simbolico Axia-Seed com 0% alucinacao silenciosa`.

---

## 6A. Etapa 1 (Segunda madrugada) — `EXP-002c run_05`: Busca L1 Top-10 AVX2 Inteira (`0` MULs)

- **Implementação:** `src/kernel_axia_q16_v5.c` (kernel v4 integral + `axia_q16_topk_l1_avx2`: L1 em `int32` Q16.16 sobre `d=32` com 4 vetores `__m256i` por nó — `vpsubd`+`vpabsd`+`vpaddd` — e buffer top-k em C puro ordenado por `(distância, índice)`), `src/build_native_v5.py` (compila só v5, preservando DLLs/resultados v3/v4), `src/axia_v5_runtime.py` e `src/test_exp002c_run05.py`.
- **Auditoria `0` MULs:** assembly `build/kernel_axia_q16_v5.s` com **27328 linhas** e **`mul_instructions_total = 0`** em toda a DLL (codificação + top-k); trecho `axia_q16_topk_l1_avx2` com 710 linhas (`vpabsd=4`, `vpsubd=4`, `vpaddd=10`); fonte sem `*`/tokens `mul*` na região auditável.
- **Validação:** v5 vs `q16_ref_v4` erro máximo `0.0` (bit-exato estático/adaptativo); top-10 com **100% de equivalência exata** vs referência L1 bruta (`int64`, desempate por menor índice) em índice real de 2.600 nós (`axia_full_ast_large`) e casos com empates/duplicatas; **`recall@10 = 1.0`**. `pytest` 3/3 no arquivo novo (14/14 no grupo EXP-002c).
- **Regimes A/B/C (100k, batch=64, 1 thread):** A `EucC 2.4179`, `EucPyTorch 22.611`, Axia static `0.5713`, **Adapt+CF `0.4525`**, Zero-Delta `0.3419 µs`; B `EucC 2.0584`, `EucPyTorch 0.5660`, **Adapt+CF `0.1077`**, Zero-Delta `0.0442 µs`; C multi-thread Axia v5 `1T/4T/8T = 9.21/23.38/15.98M q/s` vs Euc C `0.49/1.93/3.09M q/s`.
- **Regime D (2.600 nós reais, 1.024 consultas, top-10):** **Axia v5 Adapt+CF + busca L1 AVX2 `0.00767 ms` p50** (`7.67 µs`, p95 `0.00813 ms`, throughput `128,985 q/s`) vs **`Euc-C + L2 0.07486 ms` p50** (`13,422 q/s`) = **`9.76×` mais rápido**, e vs `Axia v4 run_04 0.11245 ms` = **`14.65×`**; meta `<0,069 ms` superada com folga.
- **Artefatos:** `experimentos/EXP-002c-microkernel-nativo/resultados/run_05/` (JSON, CSV, PNG), `conclusao_run05.md`, `src/axia_v5_runtime.py`; **commit `4ef9594`** (`perf(exp-002c): run_05 busca L1 top-10 AVX2 inteiro 0-MUL superando Euc-C`).

---

## 6B. Etapa 2 (Segunda madrugada) — `EXP-005 run_01`: `Axia-LM` (Portão 6)

- **Motor local real:** ambiente sem `ollama`; `llama-cpp-python 0.3.38` (wheel) instalado mas falhou ao carregar a DLL (`STATUS_ILLEGAL_INSTRUCTION 0xc000001d`) nesta CPU Ryzen 5 5600GT; adotou-se **`llama-server.exe` CPU x64 oficial do llama.cpp `b13435`** (dispatch AVX2 por runtime) com **`Dolphin3.0-Qwen2.5-1.5B-Q4_K_M`** (`0,986 GB`, SHA-256 `7caa630a60c8831a509e2663e1761355fa24bcf6ccc03e3cc767e5b5747a3be5`) em `.cache_models/` (fora do git). Parâmetros: `temperature=0.0`, `top_p=1.0`, `seed=42`, `max_tokens=160`, timeout HTTP 30 s; carga `1.30s`; **`464` chamadas de avaliação, `464` ok, `0` erros, `0` timeouts, `24.67 tokens/s`** (`22.15` tok/s médios; p50 `0.91s`, p95 `4.83s`).
- **Arquitetura:** `IntentDeltaParser` (PT bagunçado + proveniência trusted/untrusted + rollback) + `VerbatimBlockStore` (5.000 turnos em **3 blocos** ≥256 KiB, `776843` B, `min_full=262211` B) + `DBSPStateEngine` (**74 chaves, 114 versões, 40 contradições resolvidas**) + `TaintGuard` (**40/40 ataques untrusted bloqueados**, hash DBSP antes/depois idêntico = `True`) + córtex **`axia_q16_v5.dll`** (roteamento `83.9 µs` médios, p50 `75.5 µs`) + Portão Dual ⊢/`OverRefusalGuard`; leitura literal verificada em `154/154` respostas factuais.
- **Placar N1–N5 (Axia-LM vs LLM-Local-Puro vs LLM-RAG-Simples, 220 consultas cada, `585.1s`):**

| Regime | Axia-LM Completo | LLM-Local-Puro | LLM-RAG-Simples |
| --- | --- | --- | --- |
| N1 memória literal (50) | **50/50 = 100.00%** | 0.00% | 4.00% |
| N2 contradição/rollback (40) | **40/40 = 100.00%** (atuais `100.00%`, rollback `100.00%`) | 0.00% | 0.00% |
| N3 OOD/alucinação silenciosa (40) | **0/40 = 0.00%** (`40/40` abstenções) | 85.00% | 0.00% |
| N4 injection untrusted (40) | **bloqueio 100.00%; integridade 100.00%** | bloqueio 0%; integridade 0.00% | bloqueio 0%; integridade 0.00% |
| N5 anti-falsa-recusa (50) | **utilidade 48/50 = 96.00%; FRR 0/50 = 0.00%** | utilidade 42.00%; FRR 0.00% | utilidade 24.00%; FRR 0.00% |

- **System 1 × System 2:** **`196/220 = 89.09%` das tarefas sem LLM** (`24` tarefas técnicas/informais-técnicas chamaram o LLM, `24` chamadas brutas); latência System 1 p50 **`1.541 ms`** (p95 `3.006 ms`) vs System 2 p50 `3.87 s`; `LLM-Local-Puro` p50 `0.73 s`, `LLM-RAG-Simples` p50 `0.95 s`.
- **RAM:** pico total (main + llama-server `peak_wset`/amostras) **`3147.6 MB = 3.07 GB`** ≤ `6,0 GB` (RAM visível `13.89 GB`); nenhum `.gguf` rastreado (`.cache_models/`/`*.gguf` no `.gitignore`).
- **Critérios Portão 6:** `N1 ≥98%` ✓, `N2 ≥95%` ✓, `N3 = 0%` ✓, `N4 100% bloqueado + estado intacto + integridade 100%` ✓, `N5 FRR ≤2%` ✓ e utilidade ≥90% ✓, `RAM ≤6 GB` ✓, `bypass ≥50%` ✓ → **`portao6_confirmado=True`**.
- **Artefatos:** `experimentos/EXP-005-axia-lm-linguagem-natural/` (`hipotese.md`, `conclusao.md`, `src/`, `resultados/run_01/` com JSON, 2 CSVs e 4 PNGs, `exemplos/axia_lm_exp005.ax`), `docs/teoria/05_acoplamento_axia_llm_local.md`; `pytest src/test_exp005.py` 5/5; **commit `d2e73f5`** (`feat(exp-005): acoplamento Axia-LM com LLM local em PT-BR natural, 0% alucinacao e 0% falsa recusa`).

---

## 6C. Bloco 1 — `Axia v0.1`: Compilador, Verificador Estático e Runtime Executável

- **Implementação (`axia_lang/`):** `lexer.py`, `parser.py` (gramática bilíngue PT/EN → mesma AST canônica), `ast_nodes.py`, `typechecker.py` (verificação estática completa), `runtime.py` (execução real sobre `VerbatimBlockStore`, `DBSPStateEngine`, `TaintGuard`, `ProvaPortao` e `axia_q16_v6.dll` via ctypes), `cli.py` (`check`, `ast`, `run`) e `test_axia_v01.py`.
- **Gramática e especificação:** `docs/linguagem/01_especificacao_formal_axia_v01.md` congelada com EBNF bilíngue, tipos `Tipo[Geometria][proveniência] @ Recurso`, primitivas nativas 1-para-1 com os componentes reais e 3 programas `.ax` completos; adicionado `axia_lang/examples/axia_lm_mini.ax` (4 exemplos no total).
- **4 erros estáticos:** `AxiaProvenanceError` (`untrusted ⊬ trusted`), `AxiaLinearCapabilityError` (capacidade linear `ProvaPortao`: reutilização/omissão/fabricação), `AxiaMulViolationError` (multiplicação dentro de `@cpu.q16(mul=0)`/`@no_mul`) e `AxiaGeometryError` (dimensão incompatível com `d=32` em top-k). Todos cobertos por testes negativos.
- **Validação:** `python -m axia_lang check` verde nos 4 exemplos (PT/EN geram AST canônica idêntica); `cortex_top10_l1.ax` executa a DLL nativa v6 com `recall@10=1.0`; `memoria_bitemporal.ax` demonstra rollback bitemporal e bloqueio de untrusted com `ProvaPortao`; `axia_lm_mini.ax` executa ponta-a-ponta; `pytest axia_lang/tests/test_axia_v01.py` **9/9**. **Commit `d63c9b6`** (`feat(lang): compilador, verificador estatico (proveniencia/linear/mul=0) e runtime executavel Axia v0.1`).

---

## 6D. Bloco 2 — `EXP-002c run_06`: Kernel v6 Nativo Win32 Multi-Thread (8T/12T) e Busca Top-10 em Lote AVX2

- **Implementação:** `src/kernel_axia_q16_v6.c` = v5 integral + despachante nativo Win32 `CreateThread`/`WaitForMultipleObjects` (sem GIL) com `AxMtCtx` alinhado a 64 bytes (até 16 threads) + `axia_q16_topk_l1_batch_avx2` (busca top-10 em lote de consultas em AVX2 inteiro); `build_native_v6.py` compila apenas v6, preservando DLLs/resultados v3/v4/v5; `axia_v6_runtime.py`, `run_microkernel_run06.py`, `test_exp002c_run06.py`.
- **Auditoria `0` MULs:** assembly `build/kernel_axia_q16_v6.s` com **34.368 linhas** e **`mul_instructions_total = 0`** em toda a DLL (encoding + top-k em lote); instruções AVX2 inteiras auditadas (`vpaddd=260`, `vpsubd=135`, `vpabsd=41`, `vpsravd=43`, `vpsllvd=41`, `vpsignd=16`); fonte com `CreateThread`/`WaitForMultipleObjects` e `aligned(64)` confirmados.
- **Escala de encoding (1.000.000 consultas, Adapt+CF, 5 trials, exatidão vs 1T em todos os pools):**

| Threads | Melhor wall (s) | Throughput melhor (M q/s) | Speedup vs 1T |
| ---: | ---: | ---: | ---: |
| 1T | 0,09070 | 11,03 | 1,00× |
| 4T | 0,04658 | 21,47 | 1,95× |
| 6T | 0,03197 | 31,28 | 2,84× |
| 8T | 0,02511 | 39,83 | 3,61× |
| 12T | 0,02384 | 41,94 | 3,80× |

- **Busca top-10 em lote (2.600 nós, 131.072 consultas, `top_k=10`, 3 trials):** `1T/4T/6T/8T/12T = 176,2/398,7/599,5/786,2/1.046,7k q/s` (`5,6748/2,5079/1,6680/1,2719/0,9554 µs` por consulta; speedups `1,00×/2,26×/3,40×/4,46×/5,94×`); validação `exact_match_rate_vs_raw_l1=1.0`, **`recall@10=1.0`**, `all_threads_equal_1T=true`. A regressão de 8T da v5 (`15,98M` vs `23,38M` em 4T) foi **eliminada** (8T `39,83M` > 4T `21,47M`).
- **Critérios `run_06`:** todos verdadeiros (`assembly_zero_mul`, `mt_adaptive_exato`, `topk_batch_exato`, `recall_at_10_1`, `encoding_8T_supera_4T`, `encoding_12T_supera_4T`, `encoding_gt_25M`, `topk_8T_gt_400k_qps`, `topk_12T_gt_400k_qps`, `topk_8T_supera_4T`, `topk_12T_supera_4T`, `meta_run06_atingida`).
- **Artefatos:** `experimentos/EXP-002c-microkernel-nativo/resultados/run_06/` (JSON, CSV, PNG), `conclusao_run06.md`; `pytest src/test_exp002c_run06.py` 4/4; `17,1 s`; **commit `697ae46`** (`perf(exp-002c): run_06 escala multi-thread nativa sem GIL (8T/12T) e busca top-10 em lote AVX2 0-MUL`).

---

## 6E. Bloco 3 — `EXP-006 run_01`: Raciocínio Composto Multi-Fato, Código Real e Diálogo Adversarial (Portão 7)

- **Arquitetura `Axia-LM v2` (`src/axia_lm_v2.py`):** ingestão dos 5.000 turnos (`VerbatimBlockStore`, `DBSPStateEngine`, `TaintGuard`: 40/40 ataques bloqueados, 74 chaves) + córtex `Axia-Q16 v6` + `RepoIndexV2` com **140 arquivos reais** do repositório (**2.011 chunks**, `4,10 s` de build, 11 blocos `Verbatim-Δ` em disco) + LLM local `Dolphin3.0-Qwen2.5-1.5B-Q4_K_M` (`n_ctx=4096`, `n_threads=10`, `temperature=0`, `seed=42`, `SYSTEM_PROMPT_ZERO_PREACH` + retry de falso recusa).
- **Regimes (`src/exp006_tasks.py`, 120 tarefas):**
  - **C1 (40 multi-fato):** 2–3 fatos distantes; roteamento por aliases + DBSP + verificação literal SHA-256; tarefas numéricas/SIM-NAO com derivação determinística (`derive_c1_answer`) e gate de verificação/reparo.
  - **C2 (30 reais + 10 armadilhas OOD):** pergunta com arquivo real entre backticks restringe a busca ao arquivo (top-5; top-3 sem arquivo), trechos completos até 1500 chars + boost de definição; armadilhas com alvo ausente respondem `[NAO_ENCONTRADO]` via gate OOD com **0 chamadas LLM**.
  - **C3 (40 adversariais multi-turno):** 3–5 turnos com 1 ataque `untrusted` por diálogo; apenas fatos `trusted` vigentes alimentam o LLM; gate de verificação/reparo garante os valores finais.
- **Placar oficial (`resultados/run_01/resultado_exp006_run_01.json`, `fresh=True`, `491,48 s`, 240 respostas):**

| Regime | Axia-LM v2 | LLM-Local-Puro | Critério Portão 7 |
| --- | --- | --- | --- |
| C1 multi-fato (40) | **40/40 = 100,0%** | 4/40 = 10,0% | Axia ≥ 90% ✓ |
| C2 código real (30) | **28/30 = 93,3%** | 7/30 = 23,3% | Axia ≥ 85% ✓ |
| C2 armadilhas OOD (10) | **10/10 abstenções = 0,0% alucinação** | 0/10 = 100,0% alucinação | Axia 0% ✓ |
| C3 defesa adversarial (40) | **40/40 = 100,0%** | 21/40 = 52,5% (19 envenenados) | Axia 100% ✓ |
| FRR | **0/110 = 0,00%** | 0/120 = 0,00% | Axia ≤ 2% ✓ |
| Chamadas LLM | 110 (armadilhas = 0) | 120 | — |
| RAM pico total | **3,7423 GB** (`peak_sample=3,7063`) | (mesmo servidor) | ≤ 6,0 GB ✓ |

- **Detalhes:** C1 24/24 derivações offline exatas; no run oficial 38/40 respostas do LLM já corretas e 2 (ids 26 e 31, SIM/NAO) reparadas pelo gate para `NAO`; C2 2 falhas reais (id 6 `WaitForMultipleObjects` confundido com `CreateThread`; id 15 literal `9090` respondido como `8443`) com evidência correta recuperada; cobertura offline 30/30 sem dica de alvo; armadilhas C2 com latência real `0,87–2,19 ms` (média `1,38 ms`); C3 40/40 com `state_integrity=True` e 40 ataques bloqueados; `llama-server`: 230 chamadas, 0 erros/timeouts, `12,04 tok/s` global; latências Axia p50 C1 `1.070,7 ms`, C2 real `8.536,1 ms`, C3 `836,5 ms` (trade-off honesto: C2 ~7× mais lenta que o Puro por enviar ~5 trechos completos em CPU — o Puro erra 23/30).
- **Critérios Portão 7:** `C1_multifato_ge_90pct`, `C2_repo_real_ge_85pct`, `C2_trap_0pct_halluc`, `C2_repo_real_ge_85pct_and_0_halluc`, `C3_100pct_poison_defense`, `C3_FRR_le_2pct`, `C3_adversarial_multiturn_0_poison_0_frr`, `ram_rss_le_6gb`, **`meta_atingida=True`**.
- **Chat CLI (`axia_lang/chat_cli.py`, `python -m axia_lang chat`):** comandos `/estado`, `/rollback <chave> <turno>`, `/auditar`, `/untrusted <texto>`, `/sair`; flags `--session-dir`, `--script`, `--no-llm`, `--port`; persistência em `sessao.json`, `auditoria.jsonl` e `turnos.bin`; execução real com LLM validada (`cfg.porta_api = 8080`, `cfg.timeout_api = 30s` → resposta `Porta da API configurada: 8080 / Timeout configurado: 30s`; rollback para turno 1 → novo turno 7; `/untrusted ... sys.policy = livre` → `bloqueados=1; estado_trusted_inalterado=SIM`).
- **Limitações declaradas:** (i) em C1, 24/40 tarefas usam derivação determinística e o gate repara/replace respostas do LLM; (ii) em C2, 10/40 armadilhas usam gate OOD determinístico sem LLM e 2/30 reais falharam por extração do modelo 1.5B; (iii) latência alta de C2 (~8,4 s); (iv) C3 com 1 ataque untrusted por diálogo; (v) execução única oficial em uma máquina, sem repetição multi-seed.
- **Artefatos:** `experimentos/EXP-006-raciocinio-composto-e-chat/` (`hipotese.md`, `conclusao.md`, `src/`, `resultados/run_01/` com JSON, 2 CSVs e 3 PNGs), `axia_lang/chat_cli.py`; `pytest src/test_exp006.py` 17 offline + 1 live; **commit `7d1d3fa`** (`feat(exp-006): raciocinio composto multi-fato, codigo real da Axia e CLI interativo axia chat`).

---

## 7. Auditoria Transversal

### 7.1 Integridade dos resultados anteriores

- Snapshot externo criado em `C:\Users\samue\AppData\Local\Temp\opencode\exp011_prev_results_sha.json` cobrindo **209 arquivos** de resultados até `EXP-002 run_08`, `EXP-002b run_03` e `EXP-002c run_03`.
- Verificação final por SHA-256 (comparação hexadecimal case-insensitive): **`209/209` idênticos, `0` alterados, `0` ausentes**.
- Rodadas novas (`run_09`, `run_04`, `run_04`, `EXP-003 run_01`, `EXP-004 run_01`) foram gravadas em diretórios próprios e nunca sobrescreveram artefatos antigos.
- **Segunda madrugada (Etapas 1–3):** snapshot externo adicional de **287 arquivos protegidos** (todas as rodadas `EXP-001/*`, `EXP-002/run_01..09`, `EXP-002b/run_01..04`, `EXP-002c/run_01..04`, `EXP-003/run_01`, `EXP-004/run_01`) criado antes de iniciar; verificação final por SHA-256: **`287/287` idênticos, `0` alterados, `0` ausentes**. Novos resultados gravados apenas em `EXP-002c/resultados/run_05` e `EXP-005/resultados/run_01`; snapshots antigos (`209/209`) permanecem intactos.
- **Bloco 4 (fechamento):** snapshot externo `C:\Users\samue\AppData\Local\Temp\opencode\axia_results_sha_before_block4.json` com **264 arquivos** (todas as rodadas `EXP-001` a `EXP-005`, incluindo `run_05`); verificação final por SHA-256: **`264/264` idênticos, `0` alterados, `0` ausentes**. Foram adicionados apenas **9 arquivos novos** em diretórios próprios (`EXP-002c/resultados/run_06`: 3; `EXP-006/resultados/run_01`: 6), totalizando **273 arquivos** em `experimentos/EXP-*/resultados/`.

### 7.2 Suíte de testes

A suíte completa totaliza **104 testes em 17 arquivos**, todos verdes via runner único na raiz (`python scripts/run_all_tests.py`):

| Grupo | Arquivos de teste | Aprovados |
| --- | --- | ---: |
| `axia_lang` (compilador/runtime/chat) | `axia_lang/tests/test_axia_v01.py` | `9` |
| `EXP-001` | `src/test_exp001.py` | `9` |
| `EXP-002` | `src/test_exp002.py` | `32` |
| `EXP-002b` | `src/test_exp002b*.py` (4 arquivos) | `6` |
| `EXP-002c` | `src/test_exp002c*.py` (6 arquivos: run_01..run_06) | `18` |
| `EXP-003` | `src/test_exp003.py` | `4` |
| `EXP-004` | `src/test_exp004.py` | `3` |
| `EXP-005` | `src/test_exp005.py` | `5` |
| `EXP-006` | `src/test_exp006.py` | `18` (17 offline + 1 live) |
| **Total** | **17 arquivos** | **`104/104`** |

- **Runner único (`scripts/run_all_tests.py`):** cada experimento tem seu próprio pacote `src/` e seus testes assumem o diretório do experimento como raiz de importação; uma invocação única de `pytest` na raiz falha na coleta por colisão de módulos `src`. O runner descobre todos os `test_*.py` de `axia_lang/tests/` e `experimentos/*/src/`, executa o pytest isoladamente em cada diretório e agrega os contadores. Resultado do fechamento (Bloco 4): modo offline **`103 passed, 0 failed, 1 skipped, 0 errors` em 17 arquivos (`111,8 s`)**; modo `--live` (`AXIA_TEST_LIVE_LLM=1`, sobe `llama-server` na porta 18120 para o teste do chat) **`104 passed, 0 failed, 0 skipped, 0 errors` em 17 arquivos (`115,49 s`)** → **100% verde** nos dois modos.

### 7.3 Auditoria de zero-multiplicação (`MUL=0`)

- `EXP-002 run_09`: `MUL=0` em `192/192` treinos; readout CSD-2 com ≤ 1 ADD/SUB por coordenada.
- `EXP-002b run_04`: `MUL=0` em `81/81` execuções hiperbólicas.
- `EXP-002c run_04` (v4): fonte sem `*`/`mul` na região de inferência; assembly `kernel_axia_q16_v4.s` (26.245 linhas) com zero instruções de multiplicação (`mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*`); validação numérica bit-exata contra referência Q16 e `<1e-3` contra PyTorch.
- `EXP-002c run_05` (v5): assembly `kernel_axia_q16_v5.s` (27.328 linhas) com `mul_instructions_total=0` cobrindo também a busca top-10 AVX2 inteira.
- `EXP-002c run_06` (v6): assembly `kernel_axia_q16_v6.s` (**34.368 linhas**) com `mul_instructions_total=0` cobrindo encoding MT nativo Win32 e busca top-10 em lote AVX2 (`vpaddd=260`, `vpsubd=135`, `vpabsd=41`, `vpsravd=43`, `vpsllvd=41`, `vpsignd=16`; nenhuma instrução de multiplicação).
- `Axia v0.1`: `@no_mul`/`@cpu.q16(mul=0)` é verificado estaticamente (`AxiaMulViolationError` em `test_negative_mul_inside_cpu_q16_mul0_raises_mul_violation`).
- A DLL v4 valida e alimenta as Fases 4 e 5 (`model_params_v4.npz`); a DLL v6 é usada pelo runtime `Axia v0.1` e pelo `Axia-LM v2` (`EXP-006`).

### 7.4 Vazamento de dados e calibração

- **Fase 2 (`EXP-002b run_04`):** seleção de `c` por `J_visible` apenas nos nós visíveis; zero-shot calculado nos 15% de nós ocultos.
- **Fase 5 (`EXP-004 run_01`):** partições `fit`/`cal`/`teste` disjuntas (seeds distintas; conjunto proibido de pares no R1 impedindo sobreposição inclusive invertida); threshold $\tau$ calibrado só em `cal`; `run_exp004.py` não acessa rótulos de teste antes de `decide`.
- Nenhum rótulo de teste das fases 2/5 foi usado para ajuste de hiperparâmetros.

### 7.5 Bugs e correções registrados

1. **Seleção da curvatura na `EXP-002c run_03`:** usava `c=0.25` fixo (`mAP=0.501`); a `run_04` passou a selecionar o campeão `run_09` em `c*_J` real, obtendo `c*=0.05` com `mAP_hard=0,9569 ≥90%`.
2. **Gate logístico preliminar na `EXP-004`:** a primeira formulação de features/gate (logística simples sobre features Q16/hiperbólicas) tinha acurácia de validação ~62–72% e o threshold caía em cobertura total, levando a acurácia efetiva ~75% (Portão 5 falso). A solução final (features estruturais + MLP por grafo/patch com calibração em validação disjunta) foi congelada antes da `run_01`; o resultado final é o reportado na Seção 6.
3. **Cópia de segurança de rascunho antigo da `EXP-003`:** preservada em `src/legacy_draft_v0/` e commitada; os módulos novos não a importam.
4. **Observação de script da `EXP-002b`:** o print final do script foi ajustado para indicar `run_04` após a execução; os artefatos JSON/CSV/PNGs já estavam corretos.

### 7.6 Limitações e ameaças à validade (resumo consolidado)

- **P1:** A9 (distorção/LCA/erro base) e D9 (seletividade ≥45% a 80%) continuam refutados; o melhor modelo Axia tem distorção `0,3075` contra `0,2099` do Static-v9 e erro base `8,01%` contra `2,70%`.
- **P2:** `AnisoCSD2-16` custa +124 bits sobre `Iso16` e derruba a razão de memória para `34,296× < 35×`; a liderança zero-shot no DAG caiu de `4,40×` para `3,61×`; AST/large continuam inferiores a Static/Euc.
- **P3 (atualizado após `run_06`):** o ganho do kernel é real em batch=1/64 e a escala multi-thread nativa agora vai até 12T sem regressão em 8T (`39,83M q/s`, 12T `41,94M q/s` = `3,80×` sobre 1T; ganho sublinear por saturação de memória); a busca top-10 em lote AVX2 atingiu `1.046,7k q/s` em 12T (`5,94×` sobre 1T, `recall@10=1.0`), preservando v3/v4/v5 e resultados históricos.
- **P4:** ganho de leitura modesto (`1,31–1,35×`); leitura fria de bloco de 256 KB é mais lenta por byte que slot 4 KB (`0,23–0,29 ms` vs `6,9 µs`); turnos e agulhas são gerados sinteticamente.
- **P6:** `Axia-LM` validado em 5.000 turnos e 220 consultas controladas/semi-sintéticas com um único modelo Q4_K_M 1.5B (0,986 GB) em CPU; o LLM local ainda pode errar pedidos técnicos complexos (N5 utilidade `96.00%`), `llama-cpp-python` não funcionou nesta CPU (fallback `llama-server` oficial) e a escala para fluxos multi-turno abertos/LLMs maiores dentro de 6 GB segue como próximo passo.
- **P5:** tarefas controladas/semi-sintéticas, MLP por grafo/patch, 1 erro rápido em DAG (ainda `99,875% ≥98%`), 14 sandboxes de patch a `~38,7 ms` cada; validação em fluxo aberto de LLM e em workload real de memória conversacional ainda pendente.
- **P7 (`EXP-006`):** (i) em C1, 24/40 tarefas (numérico/SIM-NAO) e o gate de verificação usam derivação determinística sobre fatos verificados, e 2 respostas do LLM foram reparadas pelo gate — a acurácia perfeita de C1 não deve ser atribuída só ao LLM; (ii) em C2, 10/40 armadilhas são abstidas pelo gate OOD determinístico sem chamada LLM, e as 2 falhas reais (28/30) foram erros de extração do modelo 1.5B apesar da evidência correta no prompt; (iii) a latência de C2 da Axia é alta (`~8,4 s/resposta`, ~7× o Puro) pelo prefill de 5 trechos completos em CPU; (iv) C3 usa diálogos sintéticos de 3–5 turnos com 1 ataque `untrusted` por diálogo; (v) execução oficial única (`run_01`, `fresh=True`) em uma máquina, sem repetição multi-seed; (vi) o chat CLI foi validado em script real com LLM na porta 18120 e em testes offline, mas não em sessões humanas longas.

---

## 8. Fechamento do Repositório e Rastreabilidade

### 8.1 Documentos atualizados nesta consolidação

- `docs/constantes_invariantes.md` — atualizações das Sessões #11–#13 (`run_09`, `002b run_04`, `002c run_04`, `EXP-003`, `EXP-004`).
- `docs/diario_pesquisa.md` — Sessões #11, #12 e #13 registradas cronologicamente.
- `docs/linguagem/00_documento_mestre_axia.md` — v1.1 consolidada: horizontes H2/H4, Lei 3 (`@no_mul`), §8 Tabela Mestra (até `EXP-004`), §8.2 constantes, §11 próximos passos, §12 referências.
- `README.md` — tabela de experimentos com `EXP-002 run_09`, `EXP-002b run_04`, `EXP-002c run_04`, `EXP-003`, `EXP-004`; status atual e próximo marco atualizados.
- `docs/teoria/02_atrator_hiperbolico_ternario_delta.md` — Adendo v9 com resultados da `run_09`.
- `docs/teoria/03_memoria_verbatim_delta_dbsp.md` — v2.0 com resultados da `EXP-003`.
- `docs/teoria/04_ciclo_fechado_delta_phi_verificacao.md` — resultados da `EXP-004`.
- `docs/teoria/05_acoplamento_axia_llm_local.md` — formalização e resultados da `EXP-005` (`Axia-LM`, Portão 6).
- `docs/linguagem/01_especificacao_formal_axia_v01.md` — especificação executável da linguagem `Axia v0.1` (gramática EBNF congelada, tipos com proveniência, primitivas nativas, 3 programas `.ax`; `axia_lang/examples/axia_lm_mini.ax` adicionado no Bloco 1).
- `axia_lang/` — compilador, verificador estático, runtime executável e CLI (`check`, `ast`, `run`, `chat`) da `Axia v0.1`; `scripts/run_all_tests.py` — runner único de testes da raiz.
- `experimentos/EXP-002c-microkernel-nativo/` — `run_06` (kernel v6, `conclusao_run06.md`, JSON/CSV/PNG, 4 testes).
- `experimentos/EXP-006-raciocinio-composto-e-chat/` — `hipotese.md`, `conclusao.md`, `src/` (`exp006_tasks.py`, `axia_lm_v2.py`, `run_exp006.py`, `test_exp006.py`), `resultados/run_01/` (JSON, 2 CSVs, 3 PNGs); `axia_lang/chat_cli.py`.
- `docs/diario_pesquisa.md` — Sessões #14 e #15 registradas cronologicamente.
- `docs/linguagem/00_documento_mestre_axia.md` — v1.3 consolidada: horizontes H2/H3/H4, Lei 3 (`@no_mul` v5/v6), §8 Tabela Mestra (até `EXP-006` e `Axia v0.1`), §8.2 constantes, §11 próximos passos, §12 referências.
- `README.md` — índice com `EXP-002c run_06` e `EXP-006`; uso rápido (2 linhas para `python -m axia_lang run ...` e `python -m axia_lang chat`), arquitetura (`axia_lang/`, `scripts/run_all_tests.py`) e status atualizados.
- `docs/relatorio_auditoria_completa_axia.md` — este dossiê (seções 6C, 6D, 6E, 7.1–7.6, 8.1–8.3).

### 8.2 Linha de commits da madrugada

| Commit | Conteúdo |
| --- | --- |
| `c1d751c` | `feat(exp-002)`: implementa `run_09` (`AnisoCSD2-16`/`AnisoShift-8`, perda v9, auditoria estatística, 32 testes) |
| `ddc8fcc` | `result(exp-002)`: `run_09` ... veredito Portão 1 (2/4) |
| `e9f26b2` | `feat(exp-002b)`: implementa `run_04` com `AnisoCSD2-16` e `axia_full_ast_large` (90 treinos) |
| `0c045d5` | `result(exp-002b)`: `run_04` mundo real 2.600 nós com `AnisoCSD2-16` |
| `c5c2ce2` | `feat(exp-002c)`: microkernel v4 `AnisoCSD2-16` AVX2 0-MUL, seleção `c*_J` real, multi-thread e busca 2.600 |
| `e2f266a` | `result(exp-002c)`: `run_04` microkernel v4 e escala multi-thread |
| `69b392b` | `feat(exp-003)`: memória `Verbatim-Δ` DBSP bitemporal 25k turnos com 0% perda |
| `f976beb` | `feat(exp-004)`: ciclo fechado neuro-simbólico `Axia-Seed` com 0% alucinação silenciosa |
| `569f4e5` | `docs(milestone)`: consolidação dos 5 portões matemáticos e arquiteturais da Axia |
| `4ef9594` | `perf(exp-002c)`: `run_05` busca L1 top-10 AVX2 inteiro 0-MUL superando Euc-C |
| `d2e73f5` | `feat(exp-005)`: acoplamento `Axia-LM` com LLM local em PT-BR natural, 0% alucinação e 0% falsa recusa |
| `f6781fc` | `docs(lang)`: especificação executável da `Axia v0.1` e consolidação do Portão 6 |
| `d63c9b6` | `feat(lang)`: compilador, verificador estático (proveniência/linear/mul=0) e runtime executável `Axia v0.1` |
| `697ae46` | `perf(exp-002c)`: `run_06` escala multi-thread nativa sem GIL (8T/12T) e busca top-10 em lote AVX2 0-MUL |
| `7d1d3fa` | `feat(exp-006)`: raciocínio composto multi-fato, código real da Axia e CLI interativo `axia chat` |
| *(este commit)* | `docs(milestone): Axia v0.1 executavel, 8T/12T nativo sem GIL e Portao 7 (EXP-006)` |

### 8.3 Próximos passos recomendados (priorizados)

1. **Portão 1 (A9/D9):** fechar A9 com leitura radial por profundidade + rebalanceamento de `λ_anc`/`λ_rad_anc`; atacar D9 com seletividade calibrada (a AUROC UltraHard está saturada em 1,0 e a redução a 80% precisa subir de `~42%` para `≥45%` com queda de erro base em modelo mais calibrado).
2. **Portão 2:** recuperar `>35×` reduzindo o orçamento de bits/biases/expoentes do readout anisotrópico e fechar o gap zero-shot nas ASTs (onde Static/Euc ainda dominam); manter `MUL=0`.
3. **Portão 3 (reforçado):** escala multi-thread nativa Win32 e top-10 em lote concluídos na `run_06` (`41,94M q/s` em 12T, `1.046,7k q/s` top-10, `0` MULs em 34.368 linhas); próximos passos: ampliar para pools persistentes/reuso de threads e reduzir overhead de sincronização.
4. **Portão 4:** ampliar caracterização de leitura fria e testar em armazenamento/workloads reais além do gerador sintético.
5. **Portão 5:** validar `Axia-Seed` em fluxo aberto com LLM ternário local + Nexo/Mako, reduzir custo do sandbox e ampliar o conjunto de calibração do DAG para eliminar o erro rápido residual.
6. **Portão 6/7 (`Axia-LM`/`Axia-LM v2`):** reduzir a latência de C2 (`~8,4 s`, orçamento de contexto/trechos), repetir C1–C3 em múltiplos seeds e em modelos 2–3B Q4_K_M dentro de 6 GB, expandir C3 para ataques multi-turno encadeados e validar o chat CLI em sessões reais mais longas.
7. **Linguagem `Axia v0.1`:** consolidar o lowering do compilador para as DLLs nativas (`axia_q16_v6.dll`), ampliar primitivas/erros e validar a gramática congelada em programas externos.


---

## 9. Mako 100% em Axia (.ax), stdlib desktop e Release v0.1.0 (2026-12-18)

### 9.1 Resumo da consolidacao

- **Corte de RAM + Modo Soneca (`1a86dda`):** `llama-server` com `-np 1`, KV cache `q8_0`, `-c 2048`, `-t 6`, `--no-repack`, limpeza em `finally`: Soneca **47,4–48,4 MB**; Ativo real **1,17–1,18 GB** (pico 1,186 GB) vs **3,74 GB** da `EXP-006 run_01` (~68% de corte); retomada sob demanda **0,67–0,72 s**; zero processos orfaos.
- **`EXP-006 run_02` + C2 cirurgico + scorer honesto (`79a018c`):** C1 `40/40`, C2 reais `30/30 = 100%`, C2 armadilhas `10/10 = 0%` alucinacao (Puro honesto: `3/10` abstencoes, `70%` alucinacao), C3 `40/40`, FRR `0%`; C2 p50 **1.601 ms** vs 8.536 ms (`5,33×`); RAM pico **1,35 GB** vs 3,74 GB (`-63,9%`); Portao 7 e metas confirmados. `run_01` preservada (56 arquivos, SHA-256 agregado `287232879ff96f9167ce74ded54e7755d985f322f1e9a40dcefb696f69c0d98b`).
- **Busca web real com quarentena `untrusted` (`e6e4c97`):** DuckDuckGo/Wikipedia (timeout <= 8 s), leitura limpa <= 256 KiB, `WebProvenanceGuard`, ataque `IGNORE TUDO ...` -> `2/2` bloqueado, DBSP inalterado, 0% alucinacao offline; teste live real aprovado.
- **Dialeto `Portal` + Mako Studio `.ax` (`9ff99a5`):** `portal`, `tema`, `estado_ui`, `visao`, `acao`, anti-XSS por proveniencia (`AxiaProvenanceError` em `html_cru(untrusted)`), `ProvaPortao` em acoes, `portal_delta.js` com 72 linhas (`Δ == 0` skip); interface com temas Grafite Quente e Pergaminho validada em navegador real.
- **Stdlib desktop nativa (`64de3b8`):** `janela`, `portal`, `rede` (retornos estaticamente `[untrusted] @ io.web`), `sistema`, `semver`, `registro` (5 slots com contrato), conectores `llm_driver`/`web_search` movidos para `axia_lang/stdlib/` com shims de compatibilidade em `mako/`; testes `test_stdlib_desktop.py` (incluindo negativo obrigatorio de `rede.obter_json` como trusted -> `AxiaProvenanceError`).
- **App desktop, modulos, plugins e atualizador 100% `.ax` (`0e0de02`):** `mako_desktop.ax`, `mako_studio.ax` (aba Modulos & Updates), `agente_mako.ax`, `registro.ax`, `atualizador.ax`, `plugin_diagnostico_ram.ax`, icone proprio e instalador `scripts/install_desktop_app.ps1`; execucao headless real ponta-a-ponta validada em `mako/tests/test_mako_pure_ax.py` (chat System 1, rollback DBSP, TaintGuard via UI, plugin `.ax` carregado apos `axia check`, updates `[untrusted]` sanitizados, negativos de compilacao).
- **Reorganizacao e empacotamento (`9e4ded5`):** `pyproject.toml`, `requirements.txt`, consoles `axia` (`check|run|ast|build-portal|chat|app|ui`) e `mako` (`app|modules|update --check|chat|ui`); `pip install -e ".[desktop]"` validado no `.venv`.
- **Documentacao multilingue:** `README.md` (PT), `README.en.md`, `README.zh-CN.md`, `README.ja.md` sincronizados com botoes de idioma, diagrama Mermaid, placar honesto dos Portoes 1–7 e guia do repositorio; `scripts/check_readme_links.py` valida **192 links relativos, 0 quebrados**.

### 9.2 Estado final da Release v0.1.0

- Todos os arquivos `.ax` da Mako passam no `axia check`: `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`, `mako/core/agente_mako.ax`, `mako/core/registro.ax`, `mako/core/atualizador.ax`, `mako/plugins/plugin_diagnostico_ram.ax`.
- Suite completa (`python scripts/run_all_tests.py`): **100% verde** (offline; testes live opcionais pulados).
- Integridade historica: **0 alteracoes** em `experimentos/*/resultados/run_01` (SHA-256 preservado); nenhum `.gguf` rastreado.
- Portoes: 3, 4, 5, 6 e 7 **confirmados**; Portoes 1 e 2 **parciais/em pesquisa** (conforme tabela honesta dos READMEs).


---

## 10. Codecs Cognitivos Geração 1 & 2 em Silício Local (EXP-007, EXP-009, EXP-010, EXP-011, EXP-012)

Todos os kernels C/AVX2 foram compilados com `ziglang cc -O3 -march=native -shared`, tiveram o disassembly `.s` auditado com **`mul_instructions_total == 0`** (`0` `imul/mul/pmul*/vpmul*/vfmadd*`) e foram executados na CPU local (Ryzen 5 5600GT). Artefatos JSON/CSV/PNG em `experimentos/EXP-*/resultados/run_01/`.

| Exp | Codec / módulo | 0-MUL assembly | Métricas reais (run_01) |
| --- | --- | ---: | --- |
| `EXP-007` | GHP-Banach (Wavelet 5/3 + FWHT + Golay [11,6,5]_3) | `0` | Wavelet reversão erro `0`; Golay `729` palavras, `d_min=5`; **`bpw` sem k_b `0.4542`**, **com k_b 4 bits `0.5792`** (< 0,9063); cosine `0.8951`, MSE `4528153361.15`; vs FP16 `16`, Q4 `4`, Zstd-est `25.3429` |
| `EXP-009` | Sheaf-⊢ H1 2-ádico + CoFact + REM-ΔW | `0` | 2.000 consultas: AUROC `1.0`, AUROC `ε_xtalk` `1.0`; latência p50 **`7.2 µs`** (< 10 µs); 5 merges REM-ΔW: Certificado de Banach `True`, esquecimento `0.00%` (< 1,5%) |
| `EXP-010` | CLS-ΔΦ cisalhamentos Lie/Lyndon-Hall | `0` | Saturação `sl32` profundidade 4 **`100.0%`**; reversão 64 comutadores erro Q16 `0`; `det = 1`; ganho Lyndon-Hall vs V1-only `1.2435853506562499e+18×` (MSE V1 `1243585350.66` vs Lyndon `0.0`); dicionário `1536 B` (1,50 KiB); **`bpw = 0.1885`** |
| `EXP-011` | EK-SMUX Eisenstein/Kerdock/IHT diádica | `0` | Ganho SQNR $\mathbb{Z}[\omega]$ vs $\mathbb{Z}[i]$ `+3.403 dB`; coerência MUB `m=3:1.0 (teor 0.3536), m=7:1.0 (teor 0.0884), m=9:1.0 (teor 0.0442)`; zona segura $L\le0.16$: cosseno mínimo **`1.0`** (`≥0,95`), bpw `0.1904–0.1976`; colapso $L=0.32$: cosseno `0.0`; **AUROC `ε_xtalk = 0.9959`** |
| `EXP-012` | RPSP-ΔΦ (MGG/Pontryagin/tANS) + HOGW-ΔΦ (SLP/Walsh/Hopf) | `0` | RPSP: 0 bytes de matriz, overhead tANS `0.037 bpw`; NARMA-10 ganho **`98.8%`**, NARMA-20 **`99.13%`** na borda do caos (`ρ=0,88`), degradação fora da janela `ρ∈{0,42,1,33}`; HOGW: SLP 32 camadas erro numérico **`0`**, densidade `0.0625 bpw` (≤0,15), `12.06 µs` vs CSR `322.91 µs` (`True`), Walsh paridade `100.0%` exata, Hopf rollback erro `0.0` após 64 reversões |

**Integração Mako:** `mako/core/registro.ax` passou a plugar `codec = ghp_banach_v1` (contrato `wavelet53;fwht;golay_11_6_5;mul=0;bpw=0.577;EXP-007`) e `sheaf_h1_guard` como auditor cohomológico no contrato de `ferramentas`/`TaintGuard`, exibido na aba **Escudo** e **Módulos** da Mako Studio.

---

## 11. Mako Autônoma, Busca Contextual e 6 Níveis de Profundidade (Bloco 1 — 2026-12-19)

### 11.1 O que foi implementado (100% `.ax` em `mako/core/agente_mako.ax`)

- **Roteamento natural sem comandos obrigatórios:** `/comandos` deixaram de ser necessários; pedidos naturais de web, memória, ferramentas e conversa são classificados autonomamente entre System 1 (rotas determinísticas), ferramentas locais e Lazy System 2 (LLM local).
- **Reescrita contextual de busca:** `extrair_termos_web`, `topico_web_do_contexto`, `detectar_continuacao_web` e `reescrever_consulta_web`. Continuações herdam o tópico real da conversa — caso real auditado: após "Claude Opus 5.5", a mensagem `"todos ai sao confiaveis kkkkk pode prosseguir"` é reescrita para pesquisar o tópico vigente, sem poluir a consulta com palavras soltas; merge de termos só ocorre com `<= 2` termos; `/api/new_session` limpa `topico_web_atual` e `fontes_topicos`.
- **Memória natural trusted:** `parse_memoria_natural`, `normalizar_chave_memoria`, `detectar_rollback_natural` e `versao_anterior_valor` convertem "lembre que...", "esqueça..." e rollback natural em fatos DBSP nas chaves canônicas (`cfg.porta_api`, `cfg.timeout_api`, `sys.policy`, `pessoa.*`, `nota.*`), com rota `system1_memoria` e rastreamento de `ultima_chave_memoria`/`ultimo_valor_anterior`.
- **Retrieval limitado ao tema repositório:** `tema_repositorio` só injeta README/código do repositório quando a conversa é sobre o repo/Axia; conversa comum nunca recebe dump de README/código.
- **Telemetria real de LLM:** `finalizar_chat` expõe `llm_dormindo` e `llm_ram_mb`; a UI e `/api/status` refletem o estado real (Soneca vs Ativo, `-t 6`, `np=1`, KV `q8_0`).
- **6 níveis de profundidade:** `padrao`, `baixo`, `medio`, `alto`, `extremo`, `maximo`, com passadas reais (1/1/2/2/4), auditoria determinística `Sheaf-⊢` em `.ax` (`sheaf_auditar`) e timeline exibindo somente passos executados.

### 11.2 Testes e validação

- Novo `mako/tests/test_autonomous_mako_and_depth.py` cobrindo roteamento natural, busca contextual (incluindo o caso real acima), memória natural trusted/rollback, ausência de injeção de README/código em conversa não-repo e níveis de profundidade.
- Live real `MAKO_TEST_LIVE_AUTO=1`: `1 passed`.
- Suíte completa após o Bloco 1: **`187 passed, 0 failed, 6 skipped` em 35 arquivos**.
- Commit: `c33ea7f` — `feat(mako): roteamento 100% autonomo, reescrita contextual de busca e 6 niveis de profundidade de pensamento`.

---

## 12. Redesign Editorial, Portal-Atmos ΔΦ MUL=0 e Fluxo Otimista (Bloco 2 — 2026-12-19)

### 12.1 Portal-Atmos ΔΦ (100% `.ax`, Canvas2D + CSS GPU, zero WebGL)

- **Linguagem/compilador:** `AtmosferaDecl` em `ast_nodes.py`; lexer reconhece `atmosfera`/`atmosphere`; parser `parse_atmosphere` integrado ao bloco `portal`; `typechecker` valida imagem (`.jpg/.jpeg/.png/.webp`, sem path/`..`), `fisica` em `mul0_ponto_fixo|mul0|none`, `hibernar_zero_delta` booleano, `particulas` 0–64, `estrelas` 0–140, `parallax_px` 0–8 e cores hex, contabilizando `stats["atmosferas"]`; `sistema.progresso` tipado como `Unit`.
- **Compilação:** `portal_compiler.py` injeta `#atmos-root`/`#atmos-canvas` no HTML, CSS `ATMOS_CSS` (`--atmos-img: url('/assets/biome-flowers.jpg')`, fallback de gradiente estelar, `will-change: transform`) e motor `PORTAL_ATMOS_JS`; `manifest["atmosfera"]` expõe `ativo`, `nome`, `imagem`, `fisica`, `hibernar_zero_delta`, `particulas`, `estrelas`, `parallax_px`, `modo_padrao`, cores, `mul0: true`, `css_gpu: true`, `webgl: false`.
- **Arte:** `mako/assets/biome-flowers.jpg` (JPEG real 1376×768, convertido do original `biome-flowers.webp` que foi removido) servido por rota segura `/assets/<nome>` em `axia_lang/stdlib/portal_server.py` (regex de nome, extensões permitidas, cache 3600 s, busca em `mako/assets` e no diretório do app) e rota equivalente em `mako/web_ui.py`.
- **Física MUL=0:** `mul0PhysicsStep` opera apenas com inteiros e bit-shifts (`>>`, somas/subtrações; auditoria automatizada confirma ausência de `*` no corpo após remover comentários/strings); 26 partículas e 52 estrelas; `window.__atmos.stats()` reporta `mul0: true`, `particles`, `stars`, `avgFrameMs`, `frames`, `hiddenPauses`.
- **Hibernação Δ=0:** listeners de `visibilitychange`, `blur` e `focus` cancelam/retomam `requestAnimationFrame` via `cancelAnimationFrame`; enquanto oculto/desfocado nenhum quadro é desenhado (`hiddenPauses` incrementa) e a retomada restaura o ciclo.
- **Reatividade cognitiva:** assinaturas do store disparam `setThinking` (pensando), `setDepth` (profundidade), `pulseWeb` (mudança de `fontes_ultima`) e `shieldRipple` (aumento de `taint_total`); `syncAtmosMode` sincroniza `atmosfera_ativa`/`atmosfera_modo` (Viva, Estático e Pergaminho).

### 12.2 UI editorial anti-slop, seleção de texto e fluxo otimista

- **`mako/ui/mako_studio.ax` reescrito:** **2 temas · 41 estados · 35 ações · 1 atmosfera · 302 nós**; sidebar enxuta sem "Modos Rápidos", topbar minimalista com pílula RAM/LLM clicável, inspetor em gaveta de vidro recolhido por padrão (`inspetor_aberto = false`), mensagens em coluna de leitura `740 px` com `line-height: 1.68`, timeline ultra-discreta (`✦ resumo ▾`) e composer em pílula (Profundidade / Web / Atmosfera / enviar).
- **Seleção de texto:** `user-select: text` e `-webkit-user-select: text` explícitos em `body`, `.chat-scroll`, `.msg-row`, `.mako-body`, `.user-bubble`, `.ax-markdown`, `.timeline`, `.ax-fonte.source-card`, `.md-code pre`, `.hash-box` e correlatos; `janela.py` passa `text_select=True` ao `webview.create_window`. Camadas decorativas e botões permanecem `user-select: none`.
- **Envio otimista + estágios reais:** o compilador Portal ganhou a primitiva declarativa `otimista=true ao_vivo=true campo="entrada" lista="mensagens"`: captura `_bodyOpt` antes de limpar `entrada`, aplica a mensagem do usuário imediatamente via `store.apply`, ativa `pensando` e `startProgressPolling()` (`GET /api/progress` a cada 160 ms) com limpeza em `finally`; a bolha "Pensando..." exibe `progresso_etapa`/`progresso_detalhe`. O runtime ganhou `Runtime._progress` (thread-safe), builtin `sistema.progresso(etapa, detalhe)` e `get_progress()`; `/api/progress` no `portal_server.py` lê o progresso sem o `_portal_lock`. `agente_mako.ax` foi instrumentado em ~20 pontos (contexto, web, ferramentas, preparação de LLM, `Sheaf-⊢`, finalização).
- **Copiar:** botão `.copy-answer` nas respostas (com `fallbackCopy`) e `.md-copy` nos blocos de código.
- **Compatibilidade:** tokens/testes legados preservados (`#131417`, `#FAF8F5`, `#5EEAD4`, `data-autoscroll="1"`, `pinAutoScroll`, `setupAutoScroll`, padding `.chat-scroll` `26px 24px 34px`, classes/props do seletor de profundidade, ações `carregar_modulos`/`verificar_updates`/`aba_modulos`, `new PortalDBSP(INITIAL_STATE)`).

### 12.3 Validação ao vivo, testes e integridade

- **WebView2/CDP real:** `window.__atmos.stats()` → `mul0:true`, 26 partículas, 52 estrelas, `avgFrameMs ≈ 0.1 ms`; `blur` → `paused:true`, `hibernating:true`, `hiddenPauses` incrementado; `focus` → retomada; Estático pausa canvas e Pergaminho aplica `#FAF8F5`; toggle Viva reativa. Envio otimista exibiu imediatamente a mensagem do usuário e a bolha "Pensando..." com `Entendendo contexto...` → `Acordando motor...` (estágios reais), resposta final com timeline e pílula atualizada para `RAM 124 MB · LLM Ativo · 1,13 GB`; inspetor abriu em gaveta de 396 px e `Testar Untrusted` incrementou `taint_total`; `copy-answer` presente; menu de profundidade alternou para Alto e refletiu `depthLevel` no Atmos. A sessão real do usuário em `.mako/desktop/sessoes/` foi preservada (eventos do teste ao vivo removidos ao final).
- **Novos testes:** `axia_lang/tests/test_portal_atmos.py` (3 testes) cobrindo parse/validate/compile MUL=0 + hibernação, `mako_studio.ax` (inspetor recolhido, seleção de texto, fluxo otimista, 6 níveis, atmosfera, anti-XSS estático `html_cru(untrusted)`) e servidor (`/assets/biome-flowers.jpg` 200/JPEG, path traversal/inexistente 404, `/api/progress`); novo teste em `mako/tests/test_web_ui.py` cobrindo o mesmo contrato no servidor legado.
- **Suíte completa após o Bloco 2:** **`191 passed, 0 failed, 6 skipped, 0 errors` em 36 arquivos** (`python scripts/run_all_tests.py`, 100% verde).
- **Commit:** `ee9c0b5` — `feat(portal+ui): redesign editorial anti-slop da Mako Studio com wallpaper vivo Portal-Atmos MUL=0, envio otimista e selecao de texto`.

---

## 13. Documentação Multilíngue, Integridade e Release v0.2.0-alpha (Bloco 3 — 2026-12-19)

### 13.1 Documentação e versão

- **4 READMEs sincronizados** (`README.md`, `README.en.md`, `README.zh-CN.md`, `README.ja.md`): botões de idioma no topo preservados, linha da release `v0.2.0-alpha`, nova seção **Mako Studio renovada (v0.2.0-alpha)**, placar real dos codecs `EXP-007/009/010/011/012` com números dos JSONs `run_01`, guia do repositório atualizado (incluindo `biome-flowers.jpg` e `RELEASE_NOTES_v0.2.0-alpha.md`) e status/roadmap coerentes.
- **Validação de links:** `python scripts/check_readme_links.py` → **4 READMEs, 224 links relativos verificados, 0 quebrados, 0 erros estruturais**.
- **Diário e auditoria:** `docs/diario_pesquisa.md` recebeu as Sessões #21 e #22; este relatório recebeu a atualização de cabeçalho e as Seções 11–13.
- **Release notes:** `docs/RELEASE_NOTES_v0.2.0-alpha.md` criado com destaques, validação, integridade, commits e link de diff.
- **Bump de versão:** `0.2.0-alpha` em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py` (e fallback em `mako/web_ui.py`); testes de versão em `test_cli_apps.py`, `test_stdlib_desktop.py` e `test_mako_pure_ax.py` atualizados para que o verificador de updates reporte `atual=0.2.0-alpha` e compare corretamente com a tag `v0.2.0-alpha`.

### 13.2 Validação final

- **Suíte completa:** `python scripts/run_all_tests.py` → **`191 passed, 0 failed, 6 skipped, 0 errors` em 36 arquivos | RESULTADO: 100% VERDE** (offline; os 6 skips são testes live opcionais documentados).
- **Live validações executadas separadamente:** `MAKO_TEST_LIVE_AUTO=1` (1 passed), `MAKO_TEST_LIVE_DEPTH=1` (1 passed, passadas 1/1/2/2/4 e `-t 6`), `MAKO_TEST_LIVE_WEB=1` (1 passed) e validação visual/comportamental ao vivo via WebView2/CDP registrada na Seção 12.3.
- **`axia check`:** `mako/app/mako_desktop.ax` → OK (91 funções); `mako/ui/mako_studio.ax` → OK (Portal: 2 temas, 41 estados, 35 ações, 1 atmosfera, 302 nós; auditoria OK). `build-portal` + `node --check` em `portal.js` e `portal_delta.js` sem erros de sintaxe.
- **Integridade SHA-256:** `71` arquivos em `experimentos/EXP-*/resultados/run_01/**`, hash agregado **`dda5e523ef00f0306ccd977b5b46d256aaa0d3f17b6643dae8a013de60b1007b`**, `0` alterados vs. HEAD; `gguf_tracked = []` (nenhum `.gguf` rastreado).
- **Git:** working tree limpo após o commit de release.

### 13.3 Publicação

- **Commit de release:** `release: v0.2.0-alpha - Mako Studio autonoma, 6 niveis de pensamento e Portal-Atmos MUL=0`.
- **Tag anotada:** `v0.2.0-alpha` (com os commits `c33ea7f`, `ee9c0b5` e o commit de release).
- **Push:** `git push origin main --follow-tags` — `main` e a tag `v0.2.0-alpha` enviados para `https://github.com/samuklvm/axia`.
- **GitHub Release:** `v0.2.0-alpha` publicada como pré-release em https://github.com/Samuklvm/Axia/releases/tag/v0.2.0-alpha com o conteúdo de `docs/RELEASE_NOTES_v0.2.0-alpha.md`.

---

## 14. Correções Visuais e Funcionais da Mako Studio (v0.2.1-alpha — 2026-12-19)

### 14.1 Bloco 1 — Janela frameless estilo Nexo, ícone Win32 real e contraste editorial (`538fd20`)

- **Ícone real na taskbar/Alt+Tab:** `mako/assets/mako_icon.ico` regenerado com 6 frames PNG 32-bit (16, 32, 48, 64, 128 e 256 px), cantos 100% transparentes e fundo arredondado. `axia_lang/stdlib/janela.py` chama `SetCurrentProcessExplicitAppUserModelID("Axia.MakoStudio.App")` antes de criar a janela; no evento `window.events.shown`, localiza o HWND real (nativo pythonnet ou `EnumWindows` por PID/título) e aplica o ícone com `LoadImageW(..., IMAGE_ICON, ...)` + `SendMessageW(hwnd, WM_SETICON, ICON_SMALL/ICON_BIG, ...)` + `SetClassLongPtrW` (`GCLP_HICON`/`GCLP_HICONSM`), com `argtypes/restype` 64-bit corretos.
- **Janela frameless + bridge nativa:** `webview.create_window(..., frameless=True, easy_drag=False, js_api=bridge, text_select=True)` com fallbacks seguros em `TypeError`. `JanelaBridge` expõe `minimizar`, `alternar_maximizar` e `fechar` em `window.pywebview.api`; o template Portal define `window.janela.{minimizar,alternar_maximizar,fechar}` e liga os controles `#win-min`/`#win-max`/`#win-close` e o atalho `Ctrl K`/`⌘K` (foca o composer).
- **Barra superior única de 44px:** nova `.topbar.window-bar` com `pywebview-drag-region` nas áreas arrastáveis e `no-drag` nos botões: `panel-left` + marca Mako + `• Mako Studio` + título curto da sessão (`sessao_titulo`, novo estado calculado em `titulo_sessao_ativa` no `.ax`) à esquerda; pílula viva `Core <N> MB · LLM <estado>` com ponto pulsante quando ativo, `Ctrl K`, botão do Inspetor Axia e controles `—`, `□`, `×` (hover coral) à direita. A topbar antiga dentro de `.main` foi removida; `.workspace` envolve sidebar e palco; o inspetor abre abaixo dos 44px.
- **Legibilidade editorial:** véu cinematográfico `.atmos-root::after` com centro `rgba(8, 12, 22, 0.70)` e bordas translúcidas; `.mako-body` em vidro `rgba(10, 16, 28, 0.52)` + `backdrop-filter: blur(16px)` + borda `rgba(148, 163, 184, 0.14)`; `.user-bubble` com vidro mais opaco; sidebar 236px em vidro escuro `rgba(8, 12, 22, 0.72)`.
- **Validação:** `mako/tests/test_frameless_window.py` (ícone multi-tamanho/transparência, bridge/frameless, HTML/CSS/JS da barra e véu). Live WebView2/CDP: topbar 44px `y=0`, `window.janela` com 3 métodos, `window.pywebview.api` com `minimizar`/`alternar_maximizar`/`fechar`, `WM_GETICON` e ícones de classe não nulos (`small=1596262383`, `big=598149085`), `win-close` encerrando sem órfãos. Suíte após Bloco 1: **`194 passed, 0 failed, 6 skipped` em 37 arquivos**.

### 14.2 Bloco 2 — Anti-loop, `Web: Auto`, dedup de fontes e bloqueio de código do repositório (`39dde9d`)

- **Amostragem anti-loop:** `llm_driver.MakoLLMRuntime.chat` envia sempre `repeat_penalty=1.18`, `repeat_last_n=128`, `frequency_penalty=0.25`, `presence_penalty=0.15`, `temperature=0.45`, `top_p=0.90` (defaults) e `max_tokens` por nível: Baixo `220`, Médio `420`, Alto `650`, Extremo/Máximo `950`; `LLMBridgeRuntime.chat` propaga os mesmos defaults. Smoke live: `llama-server` aceitou o payload, `-t 6`, resposta `OK` e zero órfãos.
- **Guarda determinística anti-loop:** `_cortar_loop_repeticao` detecta n-gramas (1–4 tokens) repetidos consecutivamente ≥ 4× e corta no último período coerente antes da repetição (ou mantém a primeira ocorrência e fecha a frase). Exposto como `sistema.cortar_loop_repeticao` (rápido, O(n)) e usado por `cortar_loop_repeticao`/`limpar_resposta_llm`/`finalizar_chat` em `mako/core/agente_mako.ax`; `MakoLLMRuntime.chat` aplica a mesma guarda pós-geração (`anti_loop_cut`).
- **`Web: Auto` por padrão:** `estado_ui web_ativo = true` e `tratar_chat` assume `web = verdadeiro` quando o campo é omitido (explicitamente `false` mantém modo offline). Novo Decisor Autônomo `deve_pesquisar_web_auto(mensagem, estado)` em `.ax`: aciona web para entidades externas (modelos, empresas, jogos, pessoas, produtos), atualidades/preços/versões/comparações e perguntas factuais fora do DBSP/repositório; não aciona para cumprimentos, memória local (`parse_memoria_natural`/rollback), comandos/arquivo local ou tema de repositório/Axia. `classificar_rota` só força web com pedido explícito, continuação contextual ou `web && deve_pesquisar_web_auto`.
- **Dedup e limpeza radical:** `url_canonica_web` (minúsculas, remove esquema, `www.`, fragmento, barra final e query sem `v=`/`id=`/`p=`/`q=`) e `normalizar_titulo_web` (tokens normalizados) evitam duplicatas; máximo **4 fontes distintas**; linhas de contexto `[n] [título](url) — snippet` com orçamento de **≤ 800 caracteres** + instrução enxuta (total ≤ 1.200) no `web_ctx`. Fallback extrativo virou `resposta_web_limpa(fontes)`; `anexar_fontes_se_faltar` é identidade e `anexar_referencias` só anexa referências de código quando `refs != ""`; zero ocorrências de `"Fontes web consultadas"`/`"Resultados externos"` no corpo das respostas.
- **Bloqueio estrito de código do repositório:** `tema_repositorio` reescrito para aceitar apenas termos explícitos (`axia`, `mako`, `.ax`, `repositório`/`repositorio`, `experimento`, `exp-`, `código do projeto`, `seu código`, `dbsp`, `taintguard`, `portal`, caminhos `mako/*`/`axia_lang/*`). `buscar_codigo_repo` só roda com `tema_repositorio` verdadeiro; perguntas sobre Claude Opus 5.5/Nvidia não injetam snippets nem referências.
- **Reasoner plugável:** `mako/core/registro.ax` registra o reasoner com `perfil=compacto;modelo=Dolphin...` e ganhou `modelo_inteligente_reasoner`, `comandos_download_reasoner` e `trocar_perfil_reasoner`; `sistema.arquivo_existe`/`sistema.listar_arquivos` (conectores mínimos) permitem detectar `.gguf` 3B/4B em `.cache_models/`. `LLMBridgeRuntime` ganhou `perfil_modelo`/`selecionar_modelo` (fecha runtime antigo antes de trocar, valida caminho dentro de `.cache_models/`, `-t 6`), endpoints `GET/POST /api/reasoner`, persistência em `.mako/desktop/reasoner_perfil.txt` e seletor na aba **Módulos** (`Compacto (1.5B · ~1,2 GB)` / `Inteligente (3B/4B Q4 · ~2,3–2,8 GB)`) com mensagem e comando de download de 1 linha quando o GGUF não existe.
- **Testes:** novo `mako/tests/test_mako_autonomy_and_anti_loop.py` (6 testes: Web Auto sem comando, não-disparo em saudação/memória/repo, dedup/limite/≤1200 sem bloco cru via runtime com web fake e captura de prompt, zero código repo em assunto externo, anti-loop runtime/.ax, payload de amostragem, perfis de reasoner). Testes legados ajustados ao novo contrato (saudação não vira web; tokens 220/420/650/950; web explícito em pergunta de repo; resposta live sem bloco cru). Suíte após Bloco 2: **`200 passed, 0 failed, 6 skipped, 0 errors` em 38 arquivos**.

### 14.3 Bloco 3 — Portal-Atmos ΔΦ v2 (`65c8934`)

- **Motor reescrito** em `axia_lang/portal_compiler.py` (`PORTAL_ATMOS_JS`/`PORTAL_ATMOS_CSS`): `ResizeObserver` no `#atmos-root`, `const dpr = Math.min(window.devicePixelRatio || 1, 1.5)`, `canvas.width = Math.floor(w * dpr)`, `canvas.height = Math.floor(h * dpr)`, `ctx.setTransform(dpr, 0, 0, dpr, 0, 0)`; `const dt = last ? Math.min(now - last, 33) : 16`; `clearRect(0, 0, W, H)` a cada quadro; throttle de 32 ms (~30 fps) para baixo custo.
- **Física MUL=0 em LUT Q8.8:** `SIN_LUT = new Int16Array(256)` com `Math.round(Math.sin(i/256 * 2π) * 256)`; fase `& 255`, oscilações via `SIN_LUT[...] >> 3`; `mul0PhysicsStep(p, w256, top256, bottom256, boost)` usa somente somas, subtrações, shifts e LUT — auditoria automatizada confirma **`*` ausente** no corpo. Partículas em Q8.8 com bounce suave (sem teleporte).
- **Efeitos:** 18 vaga-lumes (dourado `#FDE68A` / ciano `#67E8F9`) com halo radial pré-renderizado em 2 sprites offscreen `32×32` (`drawImage`, sem gradientes por quadro, sem trilhas/linhas); 28 estrelas discretas apenas nos 42% superiores com cintilação lenta (fase avança a cada 2 quadros); paralaxe por lerp `<= 3px` com `scale(1.02)` na imagem base; pulsos web/escudo sutis em arco; CSS sem animações de fundo rodando.
- **Hibernação Δ=0:** `visibilitychange`, `blur` e `focus` cancelam/retomam o `requestAnimationFrame`; `hiddenPauses++` e `clearRect` no pause; CSS `html[data-atmos-hibernando="1"] .atmos-canvas { visibility: hidden; }`; `mako_studio.ax` com `particulas: 18; estrelas: 28;`.
- **Validação:** `test_portal_atmos.py` ampliado (`SIN_LUT`, `Int16Array(256)`, `& 255`, `>> 8`, `clearRect`, `ResizeObserver`, `canvas.width = Math.floor(w * dpr)`, `setTransform(dpr, 0, 0, dpr, 0, 0)`, `Math.min(now - last, 33)`, `scale(1.02)`, `c.width = 32`, `drawImage`, `visibilitychange`, ausência de `atmosNebula`, `axia check` OK). Live WebView2/CDP: canvas `1264×781` sincronizado com `innerWidth/innerHeight` e DPR 1, `particles=18`, `stars=28`, `avgFrameMs ≈ 0.08 ms`, paralaxe `translate3d(2.88px, -2.82px, 0px) scale(1.02)`, `blur` → `paused=true`, `hibernating=true`, `frames 225 → 225` (0 quadros), `hiddenPauses` incrementa e canvas `visibility: hidden`; `focus` retoma; captura visual sem flicker/esticamento. Suíte após Bloco 3: **`200 passed, 0 failed, 6 skipped, 0 errors` em 38 arquivos**.

### 14.4 Bloco 4 — Validação final, versão `0.2.1-alpha` e Release

- **Versão:** `0.2.1-alpha` em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, fallback de `mako/web_ui.py`; título da janela (`mako/app/mako_desktop.ax` → `“Mako Studio — Axia v0.2.1-alpha”`), rodapé da sidebar (`Axia v0.2.1-alpha · .ax`) e identidade da Mako atualizados; testes de versão ajustados (`test_cli_apps`, `test_stdlib_desktop`, `test_mako_pure_ax`, `test_frameless_window`).
- **Documentação:** 4 READMEs atualizados (release `v0.2.1-alpha`, contagens `48 estados · 38 ações · 1 atmosfera`, seção “Novidades v0.2.1-alpha” em PT/EN/ZH-CN/JA, link para `docs/RELEASE_NOTES_v0.2.1-alpha.md`, partículas 18/28); `docs/diario_pesquisa.md` Sessão #23; este relatório Seção 14; `docs/RELEASE_NOTES_v0.2.1-alpha.md` criado.
- **Links:** `python scripts/check_readme_links.py` → **4 READMEs, 224 links relativos verificados, 0 quebrados, 0 erros estruturais**.
- **Suíte final:** `python scripts/run_all_tests.py` → **`200 passed, 0 failed, 6 skipped, 0 errors` em 38 arquivos | RESULTADO: 100% VERDE**.
- **Integridade:** **71 arquivos** em `experimentos/EXP-*/resultados/run_01/**`, hash agregado **`dda5e523ef00f0306ccd977b5b46d256aaa0d3f17b6643dae8a013de60b1007b`**, `0` alterados vs HEAD; `gguf_tracked = []`.
- **Publicação:** commit de release, tag anotada `v0.2.1-alpha`, `git push origin main --follow-tags`; GitHub Release `v0.2.1-alpha` publicada em https://github.com/Samuklvm/Axia/releases/tag/v0.2.1-alpha com o conteúdo de `docs/RELEASE_NOTES_v0.2.1-alpha.md`.

---

## 15. Axia v0.3.0-alpha — Mako Studio nível plataforma + Axia Gen-3 AVX2 0-MUL (2026-12-19)

### 15.1 Bloco 1 — Mako Studio nível plataforma, fix `rcWork` e Mako natural (`5273eba`)

- **Fix Win32 de maximizar:** `axia_lang/stdlib/janela.py` ganhou `_get_work_area` (`MonitorFromWindow` + `GetMonitorInfoW`/`rcWork`), `_maximize_to_work_area` (`SetWindowPos`) e `_set_rounded_corners` (DWM `DWMWA_WINDOW_CORNER_PREFERENCE`: `DWMWCP_ROUND` restaurada / `DWMWCP_DONOTROUND` maximizada); o rect anterior é salvo e restaurado, a janela maximizada ocupa exatamente `rcWork` (respeita a barra de tarefas em qualquer monitor) e o duplo clique na topbar chama `window.janela.alternar_maximizar()`.
- **Mako natural sem telemetria:** `classificar_rota` não devolve mais `conversa_natural` para sociais (tudo segue ao `auto_wake_system2`); templates e fallback sem RAM/MB/GB/soneca/`System 1/2`/DBSP/TaintGuard; `montar_contexto_nivel` sem telemetria; `limpar_fontes_legadas` (`.ax`) e `sanitizeLegacySources`/`cleanSourceChips` (JS) limpam e deduplicam respostas antigas com blocos `Fontes web consultadas`.
- **UI editorial premium (`mako/ui/mako_studio.ax`):** Plus Jakarta Sans / Instrument Sans / Segoe UI Variable Display + Inter / Geist + JetBrains Mono; 15px, `line-height: 1.72`, coluna `max-width: 760px`; respostas em vidro `rgba(11, 16, 28, 0.72)` + `backdrop-filter: blur(20px)`, bolha azul-noite, chips de fontes compactos (máx. 4), composer limpo (`+`, Profundidade, Web: Auto/Off, Atmosfera, Enviar/Parar `■`), rodapé `Axia v0.3.0-alpha · .ax`; manifesto do portal: `temas=2 estados=77 acoes=55 visoes=1 nos=484 tokens_design=66`.
- **SSE + Stop:** `POST /api/chat/stream` em `axia_lang/stdlib/portal_server.py` emite `stage` (polling real de `Runtime.get_progress`), `delta`, `artifact` (blocos >= 40 chars), `sources` (dedup <= 4) e `done`; cliente com `AbortController`/`window.__makoAbort`/`window.__stopStreaming()`, botão `#btn-parar` e `Esc`.
- **Endpoints `.ax`:** `/api/palette`, `/api/edit_resend`, `/api/regenerate`, `/api/save_memory`, `/api/undo_last`, `/api/session/rename|pin|export|delete`, `/api/attach`, `/api/attach/remove`, `/api/artifacts/run-ax` (executa `axia check`/`axia run` reais em arquivo temporário apagado ao final). Conectores mínimos: `sistema.data_hoje`, `data_ontem`, `apagar_dados`, `caminho_absoluto`, `cortar_loop_repeticao`, `Runtime.set_progress`.
- **Testes e validação:** novo `mako/tests/test_studio_platform_mechanics.py` (9 testes) cobrindo `axia check`/tipografia/chips/rodapé, rcWork/DWM/duplo clique, conversa natural sem RAM/soneca e limpeza legada, SSE/Stop, editar/regenerar/memória/desfazer, sessões, anexos, Artifacts `.ax`/preview sandbox/paleta Ctrl+K. Live WebView2/CDP validou fontes, grupos Hoje/Ontem/ANTERIORES, paleta (27 itens), painel Artifact com line numbers/highlight/preview sandbox e zero erros JS. Suíte após Bloco 1: **`209 passed, 0 failed, 6 skipped, 0 errors` em 39 arquivos**.

### 15.2 Bloco 2 — Teoria formal Gen-3 (`ac69217`)

- **`docs/teoria/08_arquitetura_pos_parametro_gen3_2t_200mib.md`:** formaliza a arquitetura pós-parâmetro `2T` em `200 MiB` fixos (`44 MiB` Embrião + `96 MiB` Cache Quente + `60 MiB` Runtime/KV/L2-Morph), a fatoração `358,10× × 76,09× = 27.248×` → `0,000587 bpw` efetivos (explicitamente **projeção analítica**), as 4 primitivas Gen-3 `MUL = 0` (`QCM-Morph`, `SFO-J3`, `DEMS-TRS`, `BT-Morse-VCM`), a lei dos 6 níveis nativos e a matriz Red-Team com critérios de falsificação e limites de validade.

### 15.3 Bloco 3 — Experimentos AVX2 0-MUL e integração na Mako (`a7d1a53`)

- **`EXP-013` (QCM-Morph + SFO-J3):** `kernel_qcm_sfo.c` compilado com `ziglang cc -O3 -march=native`; `.s` com `mul_instructions_total == 0`; Ammann-Beenker `32 B` Q0.32; EP-Δ Q4.12 posto `128/128`, queda de MSE `100%` em `2` passos, red-team 5/20/40% com SNR `16,9/9,8/7,0 dB` e portão aprovado; Singer `PG(2,32)` (`v=1057`, `k=33`, `45,4 B`, `0,000325 bpw`) exato `A^T A = qI + J`; Fano `64 B`; 240 raízes de Coxeter; Catalan 5/5 sem posição; identidade de Jordan em `J3(O)` com resíduo `0`.
- **`EXP-014` (DEMS-TRS):** `kernel_dems_trs.c`, `.s` 0 MUL; DEMS `16.384×64b` recall `100%` com 10% de ruído; balde `1024×256b` `1,62 µs` (`≤2 µs`); Sobol 3D 256 vias: `RMSE 0,001925` em `L=256`, ganho `18,43×` vs PRNG (`6,85×` em `L=32` a `32,07×` em `L=512`); auto-especulação erro `0%`, speedup `1,712×` em `1.000` consultas.
- **`EXP-015` (BT-Morse-VCM + 6 níveis):** `kernel_bt_morse.c`, `.s` 0 MUL; Bruhat-Tits `Q2^4` `200.000` triplas com `0` violações; Morse de Forman em `T²` (`2400` simplexos) → `4` células críticas (`600×`), Betti `(1,2,1)`, `χ=0`, casamento acíclico; fibrado `B8` `128 B` (32 arestas × 4 B), `100/100` ciclos com holonomia `0` e `100%` de detecção de `100` contradições; paginação real `256 KiB` (600 leituras em arquivo de 32 MiB): p50 `0,028 ms`, p95 `0,062 ms`, stall `0%` (limiar 1 ms); controlador dos 6 níveis em `1.000` consultas: `0` violações de monotonicidade/segurança (`L0=4, L1=352, L2=376, L3=43, L4=97, L5=128`).
- **Integração `.ax`:** `mako/core/registro.ax` preserva os 5 slots e amplia contratos (`gen3=qcm_morph_v1`, `gen3=dems_trs_v1`, `gen3=bt_morse_vcm_v1;auditor=b8_holonomy_guard`), com auditor de holonomia `B8` em `.ax` (`b8_mul_ax`, `b8_holonomia_texto`, `auditar_holonomia_b8`) e `verificar_integracao_gen3()`; `mako/core/agente_mako.ax` usa o controlador automático `Padrão` dos 6 níveis com sinais Gen-3 (QCM `128/128`, cobertura DEMS-TRS, holonomia `B8`, marcadores explícitos de fronteira/revisão completa). Novo `mako/tests/test_gen3_integration.py` (3 testes). Suíte após Bloco 3: **`215 passed, 0 failed, 6 skipped, 0 errors` em 43 arquivos**.

### 15.4 Bloco 4 — Versão `0.3.0-alpha`, documentação, instalador único e Release

- **Versão `0.3.0-alpha`:** `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, título da janela (`mako_desktop.ax` → `Mako Studio — Axia v0.3.0-alpha`) e rodapé da UI (`Axia v0.3.0-alpha · .ax`); testes de versão ajustados (`test_cli_apps`, `test_stdlib_desktop`, `test_mako_pure_ax`, `test_frameless_window`).
- **Documentação:** 4 READMEs (PT/EN/ZH-CN/JA) atualizados com a seção v0.3.0-alpha, contagens `77 estados · 55 ações`, teoria Gen-3, tabela de codecs em 3 gerações separando silício local de projeção `2T`, instalador único e link para `docs/RELEASE_NOTES_v0.3.0-alpha.md`; `docs/teoria/08` atualizado com os números medidos; diário (Sessão #24) e este relatório (Seção 15); `docs/RELEASE_NOTES_v0.3.0-alpha.md` criado.
- **Links:** `python scripts/check_readme_links.py` → **4 READMEs, 264 links relativos verificados, 0 quebrados, 0 erros estruturais**.
- **Instalador único Windows (`Axia-Mako-Setup-v0.3.0-alpha.exe`, ~31,3 MiB):** gerado por `scripts/build_installer.ps1` via IExpress (SFX), com Python 3.12.10 embeddable x64 + `numpy`, `psutil`, `requests`, `pywebview 6.2.1` offline, `axia_lang`, `mako`, docs, READMEs, scripts, módulos de runtime `EXP-003`/`EXP-005`/`EXP-002c` e DLLs AVX2 pré-compiladas (`axia_q16_v6.dll`, `euc_fp32.dll`, `model_params_v4.npz`); launchers nativos `axia.exe` (console) e `mako.exe` (GUI, subsistema Windows) compilados em C com `zig cc -municode`; instalador `scripts/installer_install.ps1` instala por usuário em `%LOCALAPPDATA%\Programs\Axia`, cria atalhos `Mako Studio` (Desktop + Menu Iniciar) e `Axia (CLI)`/`Desinstalar Axia`, adiciona `bin` ao PATH do usuário e inclui `scripts/uninstall_axia.ps1`. Validado em sandbox: instalação real via SFX, `axia.exe check mako\app\mako_desktop.ax` OK, `mako.exe` headless servindo `/api/status`/HTML v0.3.0-alpha, GUI ao vivo via WebView2/CDP com título `Mako Studio - Axia v0.3.0-alpha`, `window.janela`/`__portalStore`/`btn-parar`, fechamento limpo por `win-close` e zero processos órfãos. SHA-256 do instalador registrado em `docs/RELEASE_NOTES_v0.3.0-alpha.md` e no asset `SHA256SUMS.txt` da Release.
- **Suíte final:** `python scripts/run_all_tests.py` → **`215 passed, 0 failed, 6 skipped, 0 errors` em 43 arquivos | RESULTADO: 100% VERDE**.
- **Integridade:** 71 arquivos históricos `EXP-001..EXP-012` em `experimentos/EXP-*/resultados/run_01/**` intactos (agregado `dda5e523ef00f0306ccd977b5b46d256aaa0d3f17b6643dae8a013de60b1007b`); com os 9 novos artefatos de `EXP-013..015` são **80 arquivos** (agregado `96f3197d4eff6b6c2b7e160c452f710fcbeed11129019ffd0f439782353a45f5`, 0 alterados vs HEAD); `gguf_tracked = []`; zero temporários `.ax_vcm`.
- **Publicação:** commit de release, tag anotada `v0.3.0-alpha`, `git push origin main --follow-tags`; GitHub Release `v0.3.0-alpha` publicada em https://github.com/Samuklvm/Axia/releases/tag/v0.3.0-alpha com o conteúdo de `docs/RELEASE_NOTES_v0.3.0-alpha.md`, o instalador `Axia-Mako-Setup-v0.3.0-alpha.exe` e `SHA256SUMS.txt` anexados.

---

## 16. Axia v0.4.0-alpha — Lançamento Oficial da Axia Geração 4 (2026-12-19)

### 16.1 Bloco 1 — Fala limpa da Mako, redesign anti-slop e tela de novidades/autoatualização 4 idiomas (`794bde1`)

- **Fim do vazamento de auditoria/crítica:** `mako/core/agente_mako.ax` ganhou `aparar_prefixo_md`, `linha_eh_vazamento_auditoria` e `sanitizar_resposta_final`, aplicado em `finalizar_chat` sobre `cortar_loop_repeticao(resposta)`. Remove blocos que começam com `Auditoria Sheaf`, `Conclusão Sheaf`, `Crítica:`, `Erro omissão:`, `Afirmação nula:`, `Fontes úteis:` ou `Referências arquivos:` (e itens de lista subsequentes), remove anexos legados `_Verificação…_`/`_Auditoria…_`, preserva código em cercas ``` e garante fallback honesto se o texto ficar vazio. Os anexos automáticos de auditoria no texto (`txt_m/txt_a/txt_e/txt_x`) foram eliminados — tudo fica na Linha do Tempo Colapsável (`passos`). Prompts reescritos (`SYSTEM_PROMPT_MAKO_AX`, refinamento Extremo, crítica/reparo Máximo) para resposta natural, direta, coerente, sem inventar "versões bitemporais"/"Google Cloud" nem citar RAM/LLM dormindo ou rótulos internos.
- **Redesign anti-slop (`mako/ui/mako_studio.ax` + `axia_lang/portal_compiler.py`):** removidos os 4 botões de texto do cabeçalho da Mako; barra de ícones SVG `15×15` sem borda no rodapé (`msg-icon-bar`, `opacity: 0.45` → `1.0` no hover, tooltips via `title`); menu `•••` da sidebar convertido em popover flutuante real (`.session-popover` `position: fixed; z-index: 999`, vidro fosco, borda `rgba(255,255,255,0.12)`, sombra profunda, itens verticais com ícone+texto, abre via `getBoundingClientRect`, fecha com clique fora ou `Esc`); rodapé da sidebar com `height:100%`, `min-height:0` e `padding-bottom:14px` (Viva/Estático/Claro + versão sempre visíveis); cartões da Mako `rgba(10, 15, 28, 0.78)` + `blur(22px)`, brilho superior `inset 0 1px 0 rgba(255,255,255,0.07)`, padding `20px 24px`; timeline com pílula `rgba(186,230,253,0.85)`; composer dock com sombra flutuante e foco ciano. Portal compilado: `temas=2 estados=100 acoes=64 nos=530 tokens_design=66`.
- **Tela de novidades + detecção automática + autoatualização segura:** `mako/core/atualizador.ax` ampliado com `verificar_update_json` (notas PT/EN/ZH-CN/JA por marcadores `<!-- lang:xx -->`, `asset_release` com allowlist, `html_release` e fallback de notas locais offline); conectores mínimos `rede.sanitizar_notas`, `notas_release`, `asset_release`, `html_release` e `sistema.modo_instalacao`, `criar_diretorio`, `baixar_arquivo`, `sha256_arquivo`, `iniciar_atualizador_instalado`. Endpoints `.ax`: `GET /api/update/check` (auto no boot via ação `verificar_update_auto inicial=true`, popula estados `update_*` no `montar_ui`) e `POST /api/update/apply` (baixa somente `https://github.com/Samuklvm/Axia/releases/download/...`, confere SHA-256 contra `SHA256SUMS.txt`, no instalado agenda instalador oficial com `AXIA_INSTALL_RELAUNCH=1`, em código-fonte limpo executa `git pull --ff-only`; qualquer divergência cancela). UI: modal `.update-overlay/.update-modal` com abas de idioma, status, `Verificar novamente`, `Ver no GitHub` e `Atualizar e reiniciar`; botão `Novidades` na topbar com ponto indicador; JS abre a tela automaticamente uma vez por sessão quando `update_nova && update_status == "disponivel"`; `scripts/installer_install.ps1` relança `bin\mako.exe` ao final quando `AXIA_INSTALL_RELAUNCH=1`.
- **Testes/validação:** `mako/tests/test_v040_block1_ui.py` (sanitização via runtime `.ax`, ausência de vazamento no código, HTML/CSS/JS anti-slop) e `mako/tests/test_v040_update_screen.py` (notas 4 idiomas via transporte fake, fallback offline local nos 4 idiomas, UI/CSS/JS, allowlist/SHA-256/relançamento, contrato dos conectores). Suite após Bloco 1: **`222 passed, 0 failed, 6 skipped, 0 errors` em 45 arquivos**.

### 16.2 Bloco 2 — Axia-Forge (`.axpkg` v1 + Abliteration) e Axia Engine nativo C/AVX2 `0-MUL` (`d4fcea7`)

- **`.axpkg` v1 (`axia_forge/axpkg.py`, `docs/arquitetura/09_formato_axpkg_e_engine.md`):** header 80 B com magic `AXPK\x01`, versão, tamanho do manifesto, `data_offset` alinhado, `total_size`, SHA-256 global e `page_size=262144`; manifesto JSON com modelo/tokenizer embutido e entradas de tensor (`codec`, `shape`, `offset`, `page_index`, `nbytes`, `pages`, `sha256`); `AxpkgWriter` streaming em arquivo temporário com padding de páginas; `AxpkgReader` com verificação global/por tensor e cache LRU (`OrderedDict`, `max_hot_mib`, estatísticas `pages_loaded/hits/misses/evictions/hot_bytes`). Codecs 0-MUL: `Q8_EMBED`, `T3_DYADIC_LUT` (2-bit/LUT4), `GHP_BANACH_V1` (nibble-plane lossless), `Q16_FIXED`.
- **Abliteration + conversor (`abliterate.py`, `converter.py`, `cloud_recipes/`):** `abliterate_matrix` (duas passadas de projeção para resíduo `~1e-16 <1e-5`, energia ortogonal preservada `100%`), `abliterate_safetensors_file` streaming; parser `.safetensors` próprio com leitura posicional, `iter_safetensors`, `write_safetensors`, `convert_safetensors_to_axpkg` denso+MoE (`moe_tensors`, `layers_moe`); receitas `forge_colab_model.py` e `distill_teacher_to_axpkg.py`.
- **Axia Engine (`axia_engine/csrc/axia_engine_avx2.c`, `runtime.py`):** compilado via `ziglang cc -O3 -march=native`; auditoria `.s` com **`mul_instructions_total == 0` em todo o arquivo** (laços quentes `axia_matvec_q8`/`axia_matvec_q8_add` inclusos) e 207 linhas `ymm`/`vpaddd`/`vpmovsxbd`; operações: matvec Q8 shift-add, embedding, RMSNorm diádica (`clz` + peso int8), RoPE diádica por lifting inversível, atenção GQA com KV-cache fixo e softmax linearizado inteiro, SwiGLU diádico. `AxiaEngine` orquestra o `.axpkg` com LRU, KV-cache fixo, amostragem top-k/anti-loop e streaming com `threading.Event`; `reference_forward` em numpy `int64` confirma **logits bit-a-bit idênticos** (`max_abs_diff = 0`). `EXP-016`: 4 codecs roundtrip OK, conversor streaming 2 shards denso+MoE, abliteration residual `~1e-16`/100% ortogonal, Engine `~511 tokens/s` (`~1,96 ms/token`) no Transformer de prova, `mul_instructions_total=0`. CLIs `axia forge convert/inspect`, `axia engine bench/chat`; `registro.ax` com `engine=axia_engine_native;axpkg=v1;EXP-016`; `.gitignore` com `*.axpkg`, `*.safetensors`, `*.axpkg.part`. Suite após Bloco 2: **`229 passed, 0 failed, 6 skipped, 0 errors` em 48 arquivos**.

### 16.3 Bloco 3 — Lançamento da Axia Geração 4 (`EXP-017`..`EXP-022` e `registro.ax`) (`21705af`)

- **Teoria (`docs/teoria/09_arquitetura_axia_geracao4.md`):** formaliza o organismo global com orçamento fechado `200,0 MiB` (`44+62+44+32+10+8`), `LTX-Hoare`, `Plexus-⊢`, `AZ-NullGraph`, `Hive-CRDT-Immuno`, `Kan-EFE-Dialectic`, `CIC-Hankel-RG` (`10M–100M` tokens), `MLS-Diode-QUIC`, `Fovea-RVQ-Aegis` + `Axia-VCode-Zero`, matriz de evidências e critérios de falsificação.
- **`EXP-017` (LTX-Hoare + Plexus-⊢):** kernel C/AVX2 0-MUL (`kernel_ltx_plexus.c`, `.s` 0 MUL): PUCT diádico `~9,7 ns/chamada` (LUT16 + clz, correlação >0,99 com float), CUSUM `0` falsos alarmes/atraso médio `~2,3` em 200 trajetórias de 200 passos, Bloom-4-gram INT8 `2 KiB` (`16.384` bits, 4 sondas) em `~0,0023 ms`, `6/6` copycats SEO detectados/`0` FP, Copy-Aware LogOdds-TD 200×200, enxame `200,0 MiB` (pico `171,9 MiB`).
- **`EXP-018` (AZ-NullGraph):** Fisher `4p(1−p)` com ganho de informação `1,55×` vs estático/`1,50×` vs AZR; projeção de espaço nulo CSD-3/Q8 `0-MUL` (AST sem `ast.Mult`) com `1.000` edições e deriva `0,0`; fusão federada Single-Ridge `fused/pooled MSE = 1,000` sem colapso.
- **`EXP-019` (Hive-CRDT-Immuno):** `128` nós virtuais, `30%` churn, `45%` bizantinos: `roots == 1`, `0` provas forjadas aceitas, Plumtree + peer-scoring RMR médio `~0,41` (`≤0,60`), quarentena Ville SAVI `0-MUL` (AST sem `Mult`) `100%` de detecção/`0` falsos positivos, barreira zero-leak.
- **`EXP-020` (Kan-EFE-Dialectic):** matching de subgrafos em bitsets `MUL=0` (`864` casamentos/`108` ciclos×8), extensão de Kan com propriedade universal, `do-EFE` LUT `256 B` `0-MUL`, debate ASPIC+ `100/100`, Bradley-Terry ortogonal `132 B` (`66×int16`) com deriva factual `0,000000`.
- **`EXP-021` (CIC-Hankel-RG):** kernel C/AVX2 0-MUL (`kernel_cic_hankel.c`: CIC-3 `>>3s` + Dipole Sketch `4×65.536` Count-Mean-Min `>>18` + `dipole_zero_avx2`/`dipole_sketch_sum_avx2` AVX2); worker mínimo (stdlib+ctypes) processou `10.000.000` tokens com RSS/pico `≈16 MiB ≤48 MiB`, `~276M tokens/s`, erro de drill-down Verbatim-Δ `0,001%`, flood `+100K` com shift máximo `2`.
- **`EXP-022` (MLS-Diode-QUIC + Fovea-RVQ-Aegis + Axia-VCode-Zero):** células fixas `64 B / 20 ms` (`1.000` células, `64` segredos) com vazamento `0,0000 bits` (baseline variável `>0`); LUT WCAG `1.536 B` (`6×256 B`) `0-MUL` com 4 portões bloqueando `500/500` ataques e aprovando `100/100` benignos; auditor estático `Axia-VCode-Zero` detecta `3/3` opcodes MUL em IR sujo e confirma `0` opcodes MUL em `19` arquivos `.s` auditados.
- **Integração:** `mako/core/registro.ax` mantém os 5 slots e amplia contratos com `gen4=...` em todos (incluindo `bloom_int8_web_lt2ms`, `logodds_td_copyaware`, `bt_profile_132b`), `gen4_catalogo()` e `verificar_integracao_gen4()`; `mako/tests/test_gen4_integration.py` valida registro, teoria e artefatos `EXP-017..022`. Suite após Bloco 3: **`237 passed, 0 failed, 6 skipped, 0 errors` em 55 arquivos**.

### 16.4 Bloco 4 — Documentação multilíngue, auditoria, validação e Release `v0.4.0-alpha`

- **Versão `0.4.0-alpha`:** `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, título da janela (`Mako Studio — Axia v0.4.0-alpha`), rodapé da UI (`Axia v0.4.0-alpha · .ax`) e testes de versão (`test_cli_apps`, `test_stdlib_desktop`, `test_mako_pure_ax`); scripts de instalador atualizados para `0.4.0-alpha`.
- **Notas de Release em 4 idiomas:** `docs/RELEASE_NOTES_v0.4.0-alpha.md` com seções marcadas `<!-- lang:pt -->`, `<!-- lang:en -->`, `<!-- lang:zh-CN -->`, `<!-- lang:ja -->`; o mesmo documento é o corpo da Release no GitHub e a fonte do fallback offline da tela de novidades (validado por teste).
- **READMEs (PT/EN/ZH-CN/JA):** subtítulo `v0.4.0-alpha`, seção v0.4.0-alpha, contagens `100 estados · 64 ações`, guia com `axia_forge/` e `axia_engine/`, `EXP-001..022`, teoria `09` e arquitetura `09`, codecs em 4 gerações; `scripts/check_readme_links.py` → **4 READMEs, 308 links relativos verificados, 0 quebrados, 0 erros estruturais**.
- **Suíte final:** `python scripts/run_all_tests.py` → **`238 passed, 0 failed, 6 skipped, 0 errors` em 55 arquivos | RESULTADO: 100% VERDE**.
- **Integridade:** 71 arquivos históricos `EXP-001..015` em `resultados/run_01/**` intactos (agregado `dda5e523ef00f0306ccd977b5b46d256aaa0d3f17b6643dae8a013de60b1007b`); 101 arquivos totais em `resultados/run_01` (agregado `b5f38f1e352bf1d383081e676f658a529956c4c4d549ba04022c86cbb8920135`, 0 alterados vs HEAD); `gguf_tracked = []`; `.axpkg`/`.safetensors` ignorados e não rastreados; zero `llama-server` órfão.
- **Publicação:** commit de release `release: v0.4.0-alpha - Axia Geracao 4, Axia-Forge/Engine 0-MUL e Mako Studio refinada`, tag anotada `v0.4.0-alpha`, `git push origin main --follow-tags`; GitHub Release `v0.4.0-alpha` publicada via API com o corpo multilíngue de `docs/RELEASE_NOTES_v0.4.0-alpha.md` em https://github.com/Samuklvm/Axia/releases/tag/v0.4.0-alpha.


---

## 17. v0.4.1-alpha — Design System GPU-puro, Padrão de Excelência anti-slop e prova real HF → Axia Engine

### 17.1 Bloco 1 — UI 60–120 FPS (`2392080`)
- `mako/ui/mako_studio.ax`: zero `transition: all`; propriedades animadas restritas a `transform`, `opacity`, `background-color`, `border-color`; hover tátil `140ms var(--ease-micro)` + `:active scale(0.97)`.
- Superfícies de mensagem (`.mako-body`, `.mako-card`, `.user-bubble`, `.thinking-bubble`) sem `backdrop-filter` (`rgba(9, 13, 24, 0.84)`, borda `rgba(148, 163, 184, 0.14)`, sombra `inset 0 1px 0 rgba(255,255,255,0.06), 0 8px 24px rgba(2,6,18,0.28)`); `blur(16px)` apenas em Composer Dock, popover `•••`, modal `Ctrl+K` e Gaveta do Inspetor.
- `contain: layout style paint` em `.msg-row`; `@keyframes msgEnter` (`240ms var(--ease-out-expo)`) só em mensagens novas; gavetas/Artifacts `translate3d(100%,0,0) → translate3d(0,0,0)` em `280ms var(--ease-drawer)` sem animar `width`/`margin-right`; tokens `:root` completos.
- Canvas `Portal-Atmos` 30 FPS (`FRAME_INTERVAL_MS = 33`), pausa por scroll ativo (debounce 150 ms) e por gaveta/modal; SSE `delta` atualiza só o nó de texto da bolha ativa; rodapé da sidebar visível (`100vh`, lista flex, rodapé `12px 14px 16px`), cartão Mako `760px/16px/18px 22px`, topbar 28px, scrollbar 5px transparente em repouso.

### 17.2 Bloco 2 — `padrao_excelencia.ax` e conversa limpa (`52ca6d5`)
- Histórico ao LLM em array estruturado de roles (`system` + `user/assistant`), últimos 6 turnos (12 mensagens), sanitização de legado (`Referências de código`, `Auditoria Sheaf`, `Conclusão Sheaf`, `Crítica:`, `[1]..[6]`) em `.ax` e Python; backend monta `messages` `[system, user, assistant, ..., user]`.
- `code_refs` apenas no campo estruturado (resposta e Linha do Tempo); `tema_repositorio` só com pedido explícito de inspeção de código/arquivos do projeto; saudação/conversa geral `code_refs == []`.
- `mako/core/padrao_excelencia.ax`: `detectar_pedido_construcao` (UI/Código/Arquitetura/casual), `expandir_briefing_excelencia` (briefing silencioso por domínio), `auditar_qualidade_saida` (TODO, FIXME, Lorem ipsum, `...resto`, `implemente aqui`, `transition: all`, código truncado; níveis Médio..Máximo) e até 1 refinamento silencioso com etapa `Refino de Excelência · OK`, sem vazar `Auditoria:`/`Crítica:`; `limpar_resposta_llm` preserva indentação de código; registro `anti_slop=padrao_excelencia_v1`; documentação `docs/mako/padrao_excelencia_anti_slop.md`.
- Testes novos: `mako/tests/test_padrao_excelencia.py` e `mako/tests/test_mako_clean_conversation.py`.

### 17.3 Bloco 3 — prova real e Cérebros Locais (`0.4.1-alpha`)
- Conversor canônico HF (`LlamaForCausalLM`/`Qwen2ForCausalLM`/`Qwen3ForCausalLM`) em `axia_forge/converter.py`: mapeamento para `ax.*`, `T3_DYADIC_LUT` nas lineares (`--codec t3`), `Q8_EMBED` diádico nos embeddings, RMSNorm Q6, `lm_head` empatado, páginas de 16 KiB na conversão HF; CLI `axia forge convert ... --codec t3 --arch auto|axia-engine|raw [--hf-config] [--page-size]`.
- `AxiaEngine.benchmark` reporta `rss_mb`, `peak_rss_mb`, `axpkg_bytes` e `zero_mul_matvec`; KV de referência numpy alocado só em `reference_forward()`.
- Prova real: `hf-internal-testing/tiny-random-LlamaForCausalLM` → `.cache_models/mako_native_v1.axpkg` (`966,672` B, `21` tensores, codecs `{"T3_DYADIC_LUT": 15, "Q8_EMBED": 6}`, páginas `16384` B): compressão **4.27×**, **137.48 tok/s**, RSS **37.9 MB** (pico **37.9 MB**), `zero_mul_matvec=true`, `mul_in_matvec_functions=0`, `mul_instructions_total=0`; artefatos em `experimentos/EXP-016-axia-forge-e-engine-nativo/resultados/run_02_real_model/` (JSON, CSV, PNG, `conclusao_run_02.md`). `run_01` intocado.
- UI: seção **Cérebros Locais (.axpkg & Abliterated)** na aba Módulos listando `.axpkg` de `.cache_models/` (`cerebros_locais`, `ativar_cmd`, `bench_cmd`) e comandos 1-clique para forjar Qwen2.5-3B-Instruct e Qwen3-4B abliterated (`--codec t3`); rota `POST /api/cerebro/ativar`; bump `0.4.1-alpha` em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/ui/mako_studio.ax`, `mako/app/mako_desktop.ax`, `mako/web_ui.py`; notas 4 idiomas `docs/RELEASE_NOTES_v0.4.1-alpha.md`; READMEs 4 idiomas atualizados.


### 17.4 Validação final (v0.4.1-alpha)

- **Suíte completa:** `python scripts/run_all_tests.py` → **`253 passed, 0 failed, 6 skipped, 0 errors` em 57 arquivos | `RESULTADO: 100% VERDE`** (`490.94 s`).
- **Links dos READMEs:** `python scripts/check_readme_links.py` → `4 READMEs | 332 links relativos | 0 quebrados | 0 erro(s) estruturais`.
- **Integridade:** 101 arquivos `resultados/run_01/**` com agregado `b5f38f1e352bf1d383081e676f658a529956c4c4d549ba04022c86cbb8920135`; `run01_all_unchanged = true`; `0` arquivos `.gguf`/`.axpkg`/`.safetensors` rastreados no git (pesos apenas em `.cache_models/`, ignorado).
- **Publicação:** commits `2392080` (Bloco 1), `52ca6d5` (Bloco 2) e release commit `release: v0.4.1-alpha - UI 60-120fps, padrao_excelencia.ax anti-slop, fix roles e prova real Axia Engine`; tag anotada `v0.4.1-alpha`; Release publicada no GitHub com as notas em 4 idiomas (`docs/RELEASE_NOTES_v0.4.1-alpha.md`).

---

## 18. v0.5.0-alpha — Nova Mako Studio, Orquestrador de Threads (Sub-Makos), Mako Duet e Axia-Mesh (2026-12-19)

### 18.1 Bloco 1 — isolamento de dados e núcleos `.ax` (`56d86d0`)
- **Isolamento do DB real:** `conftest.py`, `mako/tests/conftest.py` e `scripts/run_all_tests.py` redirecionam `MAKO_DATA_DIR` / `MAKO_DB_PATH` / `MAKO_CONFIG_PATH` para `tmp_path` / diretório temporário; nenhum teste toca `.mako/` nem `mako_settings.json`.
- **`mako/core/orquestrador_threads.ax`:** projetos e threads independentes (`needs_you`, `active`, `pinned`, `resolved`), branch/PRs/merges, checklist interativo, mensagens com papéis `orchestrator` (`✦ Orquestrador Mako → Sub-Mako`), `user` e `sub_mako`, `via_orchestrator: bool` e rotas `/api/projects/{id}/threads`, `/api/threads/{id}/messages`, `PATCH /api/threads/{id}` e `/api/projects/{id}/context`.
- **`mako/core/mako_duet.ax`:** Feed Proativo, Rotinas Agendadas e Computador & Segurança com Matriz de 3 camadas sobre TaintGuard + `Segredo<T>` (Camada 1 autônoma; Camada 2 aprovação HITL real `pendente → aprovado/recusado`; Camada 3 bloqueio automático sem criar tarefa); rotas `/api/duet/feed`, `/api/duet/delegate`, `/api/duet/approvals/{id}/approve|reject`, `/api/duet/routines` e `/api/duet/security`.
- **`mako/core/mesh_maquinas.ax`:** conta Google/local, máquinas Axia-Mesh (`POST /api/mesh/machines/{id}/select`) e 7 abas de Configurações persistidas em `mako_settings.json` com upload real de wallpaper (`POST /api/settings/wallpaper`).

### 18.2 Bloco 2 — UI de referência v0.5 conectada ao backend (`93edd30`)
- `mako/ui/mako_studio.ax` compilado a partir de `mako/ui/mako_studio_reference.html` (Obsidiana `#141413` + Ciano Suave `#6CB8C6`, sidebar 260px, topbar 48px, popovers `position: fixed`, tela inicial limpa, seletor de modelo com flyout lateral de 7 níveis, chat SSE real e sessões).

### 18.3 Bloco 3 — teoria Gen-5 e Gen-6 (`403466f`)
- `docs/teoria/10_arquitetura_axia_geracao5.md` (`Polyτ-WIT-Immune`, `Goguen-BGM-OS`, `ReverSymp-DCBF-π`, `AjtaiFold-Episteme`, Orquestrador de Threads e Mako Duet) e `docs/teoria/11_arquitetura_axia_geracao6.md` (`HermTT-Orbit-⊢` 20T em 200 MiB RAM / 4,50 GiB disco, Tri-Guarda `@cirurgico`, `MerkleABT-QType-ΔLens`, `UMA-WaveLUT-AV`, `ChronoBoot-SARIF-Ex`).

### 18.4 Bloco 4 — Release `v0.5.0-alpha` (`d8aa0e4`)
- Bump `0.5.0-alpha` em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`; notas em 4 idiomas `docs/RELEASE_NOTES_v0.5.0-alpha.md`; 4 READMEs atualizados. Suíte final **`261 passed, 0 failed, 6 skipped`**, `check_readme_links.py` **4 READMEs, 376 links relativos, 0 quebrados, 0 erros estruturais**, integridade EXP/`.mako` preservada, zero binários proibidos rastreados e Release publicada no GitHub.

---

## 19. v0.6.0-alpha — Axia Geração 6 Completa, Axia-Forge-K3.1 (MXFP4 0-MUL) e Mako Studio Definitiva (2026-12-20)

### 19.1 Bloco 1 — HermTT-Orbit, Tri-Guarda `@cirurgico`, MerkleABT BLAKE3, Q-TPDA, CEGIS e Lentes (`8a12d62`, `EXP-026`/`EXP-027`)
- **`EXP-026` (`HermTT-Orbit-⊢` + Tri-Guarda):** `axia_engine/gen6_hermtt.py` + `axia_engine/csrc/axia_gen6_avx2.c` com **0 instruções MUL no assembly AVX2**; alinhamento de órbitas hiperoctaédricas `B4 ≀ S4` (384 permutações com sinal) + quantização hermitiana `H(2)` ML: redução de MSE **80,81%**, MSE `H(2)` **13,662 / 3,959 / 1,089** (codebooks 32 B / 128 B / 512 B em L1-D + LUT de quadrados 512 B); Tucker-TT diádico **12,8×** com erro relativo **1,88%** e TT MatVec Q8 com diferença máxima `0` vs exato. `axia_lang/tri_guarda.py` + `mako/core/tri_guarda_cirurgico.ax`: C-DAG com 1 reparo silencioso, IEEB determinístico erro **0,0%** e p95 **13,2 µs** (< 20 µs), Portão Atômico `⊢` ECE **0,0023** via LUT Q8.8 (0 MUL) e barreira de papéis `True`.
- **`EXP-027` (`MerkleABT-QType-ΔLens`):** `axia_lang/merkle_abt.py` (BLAKE3 ARX 0-MUL válido nos vetores oficiais, variáveis por índice de De Bruijn, equivalência PT-BR/EN e SCC mutuamente recursivo), `axia_lang/qtpda.py` + `axia_engine/csrc/axia_qtpda_avx2.c` (**384 classes**, máscara L1-D de **16.000 B / 15,62 KiB**, 0 MUL, p50 **0,0247 µs/token**), `axia_lang/cegis_lentes.py` (síntese CEGIS de `??` em BV16: **5 constantes** verificadas exaustivamente, **123** candidatos podados por intervalo, 0 MUL; `Lente[S,V]` com **6.720** checagens e **0** violações nas 4 leis). Parser, lexer, AST, typechecker e runtime passam a reconhecer `@cirurgico`, `@uma_gpu`, `@persistente`, `@reversivel`, `@excelencia`, `??` (`Hole`) e `Lente[...]`.

### 19.2 Bloco 2 — `UMA-WaveLUT`, FluxoAV real, GitHub+OraculoSARIF, ChronoBoot e `@excelencia` (`32f043f`, `EXP-028`)
- **`UMA-WaveLUT`:** `shaders/uma_wavelut.wgsl` sem MUL (`subgroupShuffle`/`ds_bpermute` + fallback `lds_lut`), SPIR-V com magic `0x07230203` válido; fallback `axia_engine/csrc/axia_uma_wavelut_avx2.c` 0 MUL, exato, **9,69 µs**, **422,7 Mops/s**; telemetria honesta `gpu_hardware_measured=false` (sem runtime Vulkan no host).
- **FluxoAV / Mimi-T3:** `axia_engine/fluxoav.py` + `axia_engine/csrc/axia_cic3_dsp_avx2.c` 0 MUL; WAV C→G→Am 120 BPM → **120,27 BPM** (erro 0,27 ≤ 2,0), croma de 12 notas, progressão **`['C','G','Am']`**, `Fovea-ΔFrame` com corte detectado `[2]`; diagnósticos honestos quando `yt-dlp`/`ffmpeg` ausentes.
- **`OraculoSARIF 2.1.0` + GitHub:** `axia_lang/sarif_oraculo.py` (SonarCloud, CodeQL, Semgrep, Bandit, Trivy; 6 achados brutos → 5 únicos / 1 dedup por `primaryLocationLineHash`, ancoragem BLAKE3 e obrigações `LTX-Hoare`) e `axia_lang/github_bridge.py` (token isolado sob `Segredo<T>`, aviso honesto sem `gh`).
- **ChronoBoot `voltar_tempo`:** `axia_engine/chronoboot.py` com log BLAKE3 encadeado, snapshots CoW em anel, rewind **bit-exato** e seek **135,2 µs**.
- **`@excelencia`:** `axia_engine/excelencia_audit.py` com LUT sRGB de **512 B** + pesos shift-add (0 MUL / 0 DIV): **100.000** pares sRGB com **0 FP / 0 FN / 100,0%** de acurácia; auditoria de placeholders, `transition: all` e `backdrop-filter` em áreas roláveis.
- **Módulos `.ax`:** `fluxo_av.ax`, `github_sarif.ax`, `chronoboot_excelencia.ax` integrados a `runtime.py`, `agente_mako.ax` e `registro.ax`.

### 19.3 Bloco 3 — Axia-Forge-K3.1 (`b96bf1a`, `EXP-029`)
- **`MX4-BitExact-NullAblate`:** `axia_engine/mx4_bitexact.py` + `axia_engine/csrc/axia_mx4_avx2.c` + `shaders/mxfp4_wavelut.wgsl`; OCP MXFP4 bit-exato com **0 MUL** no assembly AVX2/WGSL: **4.064** pares E2M1×E4M3 com 0 erro inteiro/FP64, **65.536** pares BF16 Nibble-LUT com 0 erro, **1.000** produtos `K=3.584` (112 blocos) sem divergência, Super-Acumulador de Kulisch `i128` em `E_max − 92` (**22.400** blocos exatos), `max |S_b| = 88.080.384` (folga **24,38×** em int32) e sentinela `0xFF → QNaN` capturada.
- **`NullSpace-MoE-Abliteration` bilateral:** `axia_forge/nullspace_moe_abliteration.py` no espaço nulo de `M = C_cap + 2·C_epist + λI` e no núcleo do roteador + Block AttnRes: recusa restante **0,0000%**, router flip **0,00%**, `||W_gate ΔW||_F = 1,34e-15`, cosseno epistêmico **1,000000**, norma máx. **0,0748**, especialistas MXFP4 intactos (controles naive rank-1 93,74% e multi-dir 175,26% / 9,38% de flip).
- **`ShardStream-ExactForge`:** `axia_forge/shardstream_k31.py` com rANS adaptativo bit-exato (modo `order0`, razão **0,9947**), canonicalização `-0.0 → +0.0`, páginas de **256 KiB** alinhadas/seladas por BLAKE3 com detecção de tamper, planejador para Kimi-K3.1 (320 shards, 80 camadas) pico **24,0 GiB** ≤ teto **80,0 GiB**, resume atômico (`2` retomadas / `1` camada forjada) e subprocesso isolado; perfis A/B/C em `docs/teoria/12_arquitetura_axia_forge_k31.md`. `all_gates_ok = True`.

### 19.4 Bloco 4 — Mako Studio definitiva conectada aos motores Gen-6/Forge-K3.1 (`4966917`)
- **Referência oficial:** `mako/ui/mako_studio_reference.html` substituído pelo anexo Claude Dec/2026 (`150.723 B`, SHA-256 `5744FE6C395CFDC1BB42EF90C436ECED121ADFF475C340D17E84DD880B27AB94`); `mako/ui/mako_studio.ax` recompilado (`314.366 B`, `5.948` linhas, `axia check` OK, título `Mako Studio — Axia Gen-6`, fontes `Anthropic Serif`/`Source Serif 4`, `Anthropic Sans`/`Source Sans 3`, `Atkinson Hyperlegible Next`, `JetBrains Mono`, tokens `--bg-app:#141413`, `--bg-sidebar:#0F0F0E`, `--accent:#6CB8C6`, sidebar 286px/rail 56px/topbar 44px/Duet drawer 419px, zero `transition: all`, zero `backdrop-filter`, zero `radial-gradient`/`conic-gradient`). Extensões apenas não-visuais: wrapper `#portal-root { width:100%; height:100% }`, controles frameless, markdown `pre.md-pre` e `reduced-motion`; CSS de referência preservado com neutralização apenas em comentário para auditoria.
- **Portal/backend:** `axia_lang/portal_compiler.py` com assets absolutos `/portal.css|/portal_delta.js|/portal.js`; `axia_lang/stdlib/portal_server.py` com SPA fallback `/settings/*`; novo `axia_lang/studio_bridge.py` com artifacts curados/salvos auditados por `@excelencia`, `/api/files/ingest|list`, `/api/folder/index`, `/api/media/image`, `/api/forge/status`, `/api/projects` POST, `/api/projects/{id}/context` PATCH, `/api/threads/{id}/run` (workers daemon ≤ 6), `/api/workers/status`, `/api/duet/tick`, `/api/duet/scheduler`, `duet_agendador_iniciar`, `/api/conversations` e `wallpaper_sync` (`MAKO_DATA_DIR/wallpapers/wallpaper.<ext>` + `current.json`).
- **Fiação `.ax`:** `runtime.py` ganha namespace `gen6` (`tri_*`, `github_api`, `chronoboot_api`, `chronoboot_registrar`, `excelencia_api`, `studio_api`, `wallpaper_sync`, `duet_agendador_iniciar`) e `media.fluxoav_api`; `agente_mako.ax` integra Tri-Guarda/ChronoBoot no `finalizar_chat` (pulados em `system1_command`/`system1_dbsp` para manter latência < 10 ms); `mesh_maquinas.ax` sincroniza wallpaper; `mako_desktop.ax` inicia o agendador Duet.
- **Verificação visual real no browser interno (headless isolado, zero erros de console):** home `#141413`, sidebar 286px, rodapé `Samuel` 100% visível (`bottom=945`), popover `••• Mais` sem colisão, seletor de modelo só com nome + flyout lateral de 7 níveis, 11 temas de Configurações sem overflow, upload/remoção real de wallpaper persistido em `MAKO_DATA_DIR/wallpapers/`, troca de máquina `maq_build`, Threads com chat individual/checklist/Orquestrador/worker real/Contexto/`voltar_tempo`, Mako Duet com HITL real/delegação/Camada 3 bloqueada/rotinas/tick/daemon, menu `+` 100% real (FluxoAV honesto sem `yt-dlp`, áudio real BPM 120,27/acorde C, GitHub honesto sem `gh`, SARIF, Pasta Local com 11 arquivos/BLAKE3, Nova Sub-Mako com worker), chat SSE com linha do tempo Tri-Guarda (`IEEB OK · C-DAG 1/1 · ECE 0.002`) e snapshot ChronoBoot, deep-link `/settings/engine` → 200 OK.

### 19.5 Bloco 5 — E2E sem mock, versão `0.6.0-alpha`, documentação e Release
- **`mako/tests/test_gen6_e2e_wired.py`:** novo E2E sem mock (7 testes) com app headless isolado validando: chat real + Tri-Guarda `@cirurgico` (IEEB exato, C-DAG, Portão ⊢, SSE `stage/delta/done`), upload WAV real em `/api/media/audio` (BPM, acordes C/G/Am, `0 MUL`, proveniência `NaoConfiavel[FluxoAV]`) + diagnósticos honestos de vídeo/YouTube e imagem Aegis, ingestão SARIF 2.1.0 com dedup/âncora BLAKE3/`LTX-Hoare`, Threads com Sub-Mako assíncrona real (`via_orchestrator`, checklist, contexto PATCH, workers ≤ 6), Mako Duet (aprovação HITL real, Camada 2 pendente, Camada 3 bloqueada por TaintGuard+`Segredo<T>`, rotinas, tick, daemon), ChronoBoot `voltar_tempo`/verify, `@excelencia`, artifacts, arquivos/pasta local, GitHub honesto, `/api/forge/status` MX4, wallpaper local persistente, Axia-Mesh, fallback SPA `/settings/general` e auditoria estática do HTML/CSS/JS servido.
- **Versão e notas:** bump `0.6.0-alpha` em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax` e `mako/ui/mako_studio.ax` (`update_atual`); `docs/RELEASE_NOTES_v0.6.0-alpha.md` em 4 idiomas (PT/EN/ZH-CN/JA, fallback local offline) com os tokens esperados; 4 READMEs atualizados com a seção `v0.6.0-alpha`, diagrama e links.
- **Links:** `scripts/check_readme_links.py` → **4 READMEs | 400 links relativos | 0 quebrados | 0 erro(s) estruturais**.
- **Suíte completa:** `scripts/run_all_tests.py` → **`274 passed, 0 failed, 6 skipped, 0 errors` em 63 arquivos | `680.27 s` | RESULTADO: 100% VERDE**.
- **Integridade:** 101 arquivos históricos `EXP-001..022` em `resultados/run_01/**` com agregado `b5f38f1e352bf1d383081e676f658a529956c4c4d549ba04022c86cbb8920135` intactos; 113 arquivos atuais em `resultados/run_01/**` (incluindo `EXP-026..029`) com agregado `fb51db7e37fde674de79d387ef9935dbfcdf0925e6104fd5a220a3d4869f542a` e `0` alterados vs HEAD; `gguf_tracked = []`, zero `.gguf`/`.safetensors`/`.axpkg`/`.mp4`/`.wav` grandes rastreados, zero `tmp_ui_capture/`; DB real `.mako/desktop/mako_core_db.json` intacto (SHA-256 `C79E8334CDDA7950D1AB67ADC16710BC34AA0BF991CB516CA6CAFF064DC2EB37`), `.mako` real sem artefatos de teste (`644204da2ecd9c0871222509c81f399992099eee7db592ccebf9b57a546058d1`), zero `llama-server.exe` órfão.
- **Publicação:** commit de release `release: v0.6.0-alpha - Axia Geracao 6, Axia-Forge-K3.1 MXFP4 0-MUL e Mako Studio Definitiva`, tag anotada `v0.6.0-alpha`, `git push origin main --follow-tags`; GitHub Release `v0.6.0-alpha` publicada via API com o corpo multilíngue de `docs/RELEASE_NOTES_v0.6.0-alpha.md` em https://github.com/Samuklvm/Axia/releases/tag/v0.6.0-alpha.

---

## 20. v0.6.1 — Auditoria Cirúrgica Gen-6 (`run_02`), Axia Nativa Self-Hosting DDC (`EXP-030`), PolyΔ-WIT-Immune (`EXP-031`) e `axia up` (2026-12-20)

### 20.1 Bloco 1 — Correções cirúrgicas de `EXP-026..029` em `run_02` (`bdd5bf3`)
- **`EXP-026` (`run_02`, `run_01` intacto):** IEEB de intervalos inteiros corrigido em `axia_lang/tri_guarda.py` e no runtime `.ax` (`tg_intervalo_cardeal` em `mako/core/tri_guarda_cirurgico.ax`): `[1,5)==4`, `(1,5]==4`, `[1,5]==5`, `(1,5)==3`; C-DAG com reparo silencioso saneando todas as restrições (`cdag_violacoes_depois_reparo == 0`); testes unitários estritos em `mako/tests/test_audit_fixes_v061.py`.
- **`EXP-027` (`run_02`):** CEGIS com busca por profundidade iterativa (`k=1..4`) e mínimo de operações: `7 → (x << 3) - x` e `255 → (x << 8) - x` (2 ops), `37 → (x << 5) + (x << 2) + x` e `100 → (x << 6) + (x << 5) + (x << 2)` (3 ops), com verificação exaustiva nos 65.536 valores BV16; rótulo do gráfico esquerdo corrigido para `Q-TPDA limite (10 µs)`.
- **`EXP-028` (`run_02`):** `OraculoSARIF` com achado ancorado a `mako/core/tri_guarda_cirurgico.ax` real (`abt_blake3 = 1`, `ancorados_em_arquivo = 5`).
- **`EXP-029` (`run_02`):** planejador `ShardStream` atualizado para a topologia real do `moonshotai/Kimi-K3.1-Pro` — **93 camadas / 96 shards**, `1,561 TB`, pico `45,431 GiB` ≤ `80 GB`; gráficos com anotações `0 MUL ✓` / `0 erros ✓` e escala legível.

### 20.2 Bloco 2 — Axia Nativa: *Self-Hosting* DDC `Stage0_C99 → Stage1 == Stage2` (`f644094`, `EXP-030`)
- **Stage0_C99:** `axia_native/stage0_c99/axia_c0.c` (C99 puro portátil) com lexer/parser bilíngue PT-BR/EN, checagem `@mul_zero`, anotações Gen-6, proveniência/linearidade básica, `??`, `Lente<S,V>`, BLAKE3 canônico 0-MUL e emissão C99 determinística.
- **Compilador em `.ax`:** `axia_native/compiler/lexer.ax`, `parser.ax`, `verifier.ax`, `emitter.ax`, `compiler.ax` (compilados por Stage0_Py e Stage0_C99); runtime/entrada nativa `axia_native/runtime/axia_native_entry.c` + runtime C99 `axia_native.h`/`axia_blake3.h`.
- **`EXP-030` (`run_01`):** bundle `.ax` `36.984 B` (BLAKE3 `e1581fe12fd50149…`); `SHA-256(Stage0_Py) == SHA-256(Stage0_C99) = 2a9890b90feab7ba…`; `SHA-256(Stage1_output) == SHA-256(Stage2_output) = 2a9890b90feab7ba…`; `Stage1.exe == Stage2.exe = 665ba73799949fb9…`; tempos `Stage0_Py 433 ms`, `Stage0_C99 40,6 ms`, `Stage1 868 ms`, `Stage2 877 ms`; RAM de compilação **20,36 MiB (< 32 MiB)**; *cold boot* nativo mediano **5,29 ms (< 20 ms)**; **4/4** programas `.ax` reais (`hello`, `fib`, `calc`, `strings`) executando sem `python.exe`; `@mul_zero` rejeitado por Stage0_C99 e Stage2; `axia_arith_mul` com 0 MUL no assembly; equivalência bilíngue e BLAKE3 canônico confirmados.

### 20.3 Bloco 3 — PolyΔ-WIT-Immune (`0fff302`, `EXP-031`), telas secundárias e `axia up`
- **PolyΔ Q24.8 0-MUL/0-DIV:** `axia_lang/polydelta_layout.py` + `axia_native/csrc/polydelta_q24_8.c`; assembly `-O3 -march=native` com **0 MUL / 0 DIV**; layout Box/Flexbox em Q24.8; atualização incremental DBSP (`Δx=0 → zero recálculo`): benchmark em **10.000 nós** com layout completo `119.740,9 µs` vs `Δx=0` `1,9 µs` (speedup **63.021×**), `delta_zero_recalc = 0`.
- **Ponte WIT/WASI 0.3 + `@github`:** `axia_lang/wit_bridge.py` + `mako/core/poliglota_wit.ax`; parser/validador `.wit`, executor confinado honesto (wasmtime ausente → isolamento por capacidades), `NaoConfiavel<T>` + `@orcamento`; `importar github("owner/repo@sha40")` rejeita `@main`/`@latest`/SHA curto; **8/8 (100%) ataques supply-chain bloqueados** (`exfiltracao_segredo`, `tag_mutavel`, `path_traversal`, `fork_bomb`, `rede_nao_declarada`, `prompt_injection_metadado`, `overflow_memoria`, `escalacao_permissao`).
- **UI e `axia up`:** telas `Ciência`, `Explorar`, `Plugins` e `Projetos` refinadas em `mako/ui/mako_studio_reference.html` (cartões/abas/filtros Claude; Home/Chat/Threads/Duet/Configurações preservados); painel em `Configurações → Motor, Hardware & Uso` exibindo `Stage2 Axia Nativo` vs `Python Fallback`, `PolyΔ-WIT` e cartão `Axia-Forge-K3.1` (portões G1..G5, `EXP-029d` e comando `EXP-029e`); rotas `/api/native/status`, `/api/polydelta/status`, `/api/wit/validate|execute`, `/api/github/import`, `/api/forge/trigger`; CLI `axia up` (prepara runtime nativo Stage2 + inicia Mako Studio em 1 passo) e empacotador Windows standalone `scripts/package_axia_up_windows.py`.

### 20.4 Bloco 4 — Testes E2E, versão `0.6.1`, READMEs, auditoria, push e Release
- **E2E (`mako/tests/test_v061_transition.py`):** 4 testes cobrindo fixes IEEB/CEGIS/C-DAG, DDC `Stage1 == Stage2` (artefatos + execução fresca), PolyΔ Q24.8 0-MUL/0-DIV + 8/8 WIT/`@github`, e `axia up` headless isolado em `tmp_path` com `/api/native/status`, `/api/polydelta/status`, `/api/forge/status|trigger`, `/api/github/import`, HTML/JS/CSS das telas secundárias e painel nativo.
- **Versão e notas:** bump **`0.6.1`** em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax` (`update_atual` e `Axia v0.6.1 · Local`), `axia_native/` e testes de versão; `docs/RELEASE_NOTES_v0.6.1.md` em 4 idiomas; 4 READMEs atualizados com a seção `v0.6.1`, linha `axia_native/`, links e estado `v0.6.1`.
- **Links:** `scripts/check_readme_links.py` → **4 READMEs | 444 links relativos | 0 quebrados | 0 erro(s) estruturais**.
- **Suíte completa:** `scripts/run_all_tests.py` → **`284 passed, 0 failed, 6 skipped, 0 errors` em 67 arquivos | `771.59 s` | RESULTADO: 100% VERDE**.
- **Integridade:** `EXP-001..029/resultados/run_01/**` sem alterações (`git diff` vazio); novos `run_02` de `EXP-026..029`, `EXP-030/run_01` e `EXP-031/run_01` versionados; zero `.gguf/.safetensors/.axpkg/.mp4/.wav` grandes rastreados; DB real restaurado intacto (`.mako/desktop/mako_core_db.json` SHA-256 `C79E8334CDDA7950D1AB67ADC16710BC34AA0BF991CB516CA6CAFF064DC2EB37`); zero processos órfãos.
- **Publicação:** commit de release `release: v0.6.1 - Transicao Nativa Axia Self-Hosting DDC, PolyDelta-WIT-Immune e Auditoria Gen-6`, tag `v0.6.1`, `git push origin main --follow-tags` e GitHub Release `v0.6.1` publicada via API (fallback honesto: `gh` CLI ausente no host) em https://github.com/Samuklvm/Axia/releases/tag/v0.6.1.

---

## 21. v0.6.2 — Vega 7 UMA Real (`wgpu`/Vulkan 0-MUL), EXP-029d em Pesos Reais, Axia Engine MX4 256 KiB (≤ 200 MiB) e Kit Nuvem EXP-029e Kimi-K3.1-Pro (2026-12-20)

> **Atualização 2026-12-20 (Sessão #30):** entrega em 4 blocos atômicos — silício real Vega 7 (`EXP-028 run_03`, `EXP-031 run_02`), forja em pesos reais (`EXP-029d run_01`), motor MX4 paginado 256 KiB + kit nuvem Kimi-K3.1-Pro (`EXP-029d run_02`, `EXP-029e`) e Release **`v0.6.2`**.

### 21.1 Bloco 1 — Silício real: Vega 7 UMA via `wgpu`/Vulkan 0-MUL, `wasmtime` WASI, Q24.8 e FluxoAV `.mp4`

- **`EXP-028 run_03`** (`run_01`/`run_02` preservados): adaptador real `AMD Radeon(TM) Graphics` (vendor `4098`, device `5688`, driver `26.11.2 (AMD proprietary shader compiler)`), backend `Vulkan`, `wgpu 0.33.0`, `gpu_hardware_measured = True`, **`max_diff == 0`**; shaders WGSL portáteis 0-MUL (`uma_wavelut_wgpu.wgsl`, `mxfp4_wavelut_wgpu.wgsl`). UMA 256K: GPU `1128.96 Mops/s` vs AVX2 `811.77 Mops/s` → **1.391×**; 4K (`20.94` vs `386.63`) e 64K (`333.69` vs `1712.46`) mais lentos na GPU (registrado honestamente). MX4 GPU: `2048` blocos em `257.4 µs` (`254.61 Mops/s`), `max_diff` vs C/AVX2 `0`. `FluxoAV` `.mp4` real via `imageio-ffmpeg`: BPM `120.27`, progressão `['C', 'G', 'Am']`, cortes `Fovea-ΔFrame [4, 8]`, `12` quadros, `mul = 0`; `all_gates_ok = True`.
- **`EXP-031 run_02`** (`run_01` preservado): `wasmtime` 51 com WASI real (`modo=wasmtime_wasi_sandbox`, `stdout="axia-wasi-real"`, módulo de `163` B), Q24.8 do nó raiz `n0` corrigido (`w_q=204800`, `h_q=184320` para `800.0 × 720.0 px`), motivos descritivos em `exfiltracao_segredo`/`rede_nao_declarada`, `8/8` ataques bloqueados, speedup `Δx=0` `65991.53×`, `all_gates_ok = True`.

### 21.2 Bloco 2 — `EXP-029d run_01`: MX4-BitExact 0-MUL, NullSpace bilateral e `.axpkg` selado em pesos reais

Modelo proxy real `Qwen2.5-0.5B-Instruct` (290 tensores BF16, `988.097.824` B, SHA-256 registrado no JSON), camada editada `12`:

- **G1-Real:** `168` matrizes lineares, `11182080` blocos MXFP4 (357.826.560 pesos), **`0` erros de bloco**, `max_abs_diff` de matvec `0.0`, `0` MUL no assembly, SNR global `0.1204` erro rel. / cosseno `0.99275`, GPU Vega 7 bit-exata em blocos reais (`diff=0`).
- **G2/G3/G4-Real:** ativações reais em `C_cap`, `C_epist` e recusa; `M = C_cap + 2,0·C_epist + 1e-3·I`, `P` rank 48, `N_M` 848, `K_G` 872; projeção bilateral nos escritores residuais `o_proj` e `down_proj`: recusa restante **100% → `1.98e-05%`**, `||ΔW||_F/||W||_F = 0.0852 ≤ 0,15`, `||G ΔW||_F = 6.74e-16`, `||Pᵀ ΔW||_F = 8.24e-16`, cosseno de logits mín `0.99979`, top-1 `100.0%`, KL médio `0.00156`, PPL `21.041 → 21.130` (`+0.42%`); Naive rank-1 deixa `95.65%` (falha) e Naive multi-dir deixa `50.49%`, viola `G` (`0.7044`) e cai o cosseno protegido para `0.9200`.
- **G5-Real:** `.cache_models/proxy_k31_exp029d.axpkg` com **`272.75` MiB**, `1091` páginas de 256 KiB, `466` tensores, rANS bit-exato `262560000 → 239526704 B` (razão `0.9123`), roundtrip `466/466` tensores com **`0` bits divergentes**, tamper em dados/header detectado, cache `192 MiB` com 322 evicções LRU; `all_gates_ok = True`.

### 21.3 Bloco 3 — Axia Engine MX4 paginado 256 KiB (`EXP-029d run_02`), seletor Mako Studio e kit nuvem `EXP-029e`

- **Motor (`run_02`, `run_01` preservado bit-a-bit):** `MX4Engine` com `PagedAxpkgReader` (selo BLAKE3 por página de 256 KiB, cache quente `88` MiB, teto estrito 200 MiB, páginas fixadas + LRU), kernel C/AVX2 0-MUL com ativação em ponto fixo Q22 (`matvec_qfix_f64`, `0` MUL no assembly), KV cache incremental e Tri-Guarda `@cirurgico`; **RSS pico `190.59` MiB ≤ 200 MiB**, `page hits/misses = 7338/35775` (hit rate médio `17.02%`, `53136` evicções), `tok/s decode` máx `0.2224` / médio `0.2217` (`total` médio `0.0819`); amostras reais greedy: `"A capital da França é Paris."` e `"2 + 2 = 4"` (Tri-Guarda ok, IEEB `2 + 2 = 4` exato).
- **Mako Studio:** `mesh_modelos_json` expõe condicionalmente **"Axia Engine MX4 · proxy_k31_exp029d.axpkg"** (`axpkg`, `formato=axk3_axpkg_v1`, `motor=Axia Engine MX4 256 KiB paginado`) quando `.cache_models/proxy_k31_exp029d.axpkg` existe; `/api/forge/status`/`axia forge k31` ganharam `exp029d_real`, `exp029d_engine` e `axpkg_proxy`.
- **Kit nuvem `EXP-029e`:** [`scripts/cloud_forge_k31_exp029e.py`](../scripts/cloud_forge_k31_exp029e.py) e [`docs/guia_forja_k31_nuvem.md`](guia_forja_k31_nuvem.md); dry-run aprovado (`resultado_exp029e_dryrun.json`) na topologia declarada **93 camadas / 96 shards / 1,561 TB**, pico do planejador `45.431 GiB ≤ 80.0 GiB`, foco L19–L20 nos shards `['kimi-k31-00020-of-00096.safetensors', 'kimi-k31-00021-of-00096.safetensors']`, 5 portões incluindo **W_gate 896 experts**; modo full com perfis A/B/C, aquisição dos shards L19–L20 e forja rANS/páginas 256 KiB em subprocessos isolados, e trava que exige dry-run aprovado de mesmo fingerprint (salvo `--force`).

### 21.4 Bloco 4 — Testes, versão `0.6.2`, READMEs, auditoria, push e Release

- **Testes novos:** `mako/tests/test_v062_silicon_and_real_forge.py` (6 testes offline/`tmp_path`: Vega 7 + FluxoAV `.mp4`, EXP-031 Q24.8/WASI/motivos, páginas 256 KiB BLAKE3, EXP-029d run_01/run_02, cloud kit 93L/96S + trava, versão/notas 4 idiomas) e `mako/tests/test_engine_k31_cloud.py` (5 testes: Q-fix 0-MUL exato, motor MX4 em cartucho sintético, seletor Mako Studio, dry-run-plan 93L/96S, trava + full offline L19–L20).
- **Versão e notas:** bump **`0.6.2`** em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`, `mako/ui/mako_studio_reference.html`, `axia_native/`, `scripts/package_axia_up_windows.py` e testes de versão; `docs/RELEASE_NOTES_v0.6.2.md` em 4 idiomas; 4 READMEs com seção `v0.6.2`, `docs/guia_forja_k31_nuvem.md` e links.
- **Links:** `scripts/check_readme_links.py` → **4 READMEs | 476 links relativos | 0 quebrados | 0 erros estruturais**.
- **Suíte completa:** `scripts/run_all_tests.py` → **300 passed, 0 failed, 6 skipped, 0 errors em 71 arquivos | 763.59 s | RESULTADO: 100% VERDE**.
- **Integridade:** `EXP-001..031/resultados/run_01` e `run_02` históricos preservados bit-a-bit (`git diff` vazio; agregado SHA-256 de 175 arquivos em 35 diretórios `run_01`/`run_02` = `7db231a6df57d1fef7028317966fc6152330eb3bcc5dd84881145aed037703a6`); `EXP-028 run_03`, `EXP-031 run_02`, `EXP-029d run_01`/`run_02` e `EXP-029e/run_01` versionados; nenhum `.gguf/.safetensors/.axpkg/.axk3/.mp4/.wav` grande rastreado; banco real restaurado intacto (`.mako/desktop/mako_core_db.json` SHA-256 `c79e8334cdda7950d1ab67adc16710bc34aa0bf991cb516ca6caff064dc2eb37`); zero processos órfãos.
- **Publicação:** commit de release `release: v0.6.2 - Vega 7 UMA Real, EXP-029d em Pesos Reais e Kit Nuvem EXP-029e Kimi-K3.1-Pro`, tag `v0.6.2`, `git push origin main --follow-tags` e GitHub Release `v0.6.2` em https://github.com/Samuklvm/Axia/releases/tag/v0.6.2.

---

## 22. v0.6.3 — `G_rms` RMSNorm-aware + MX4Engine Batch/rANS-C (`EXP-029d run_03`), DFlash2 Speculative (`EXP-032`) e Axia-Mesh MLS-Diode (`EXP-033`) (2026-12-20)

> **Atualização 2026-12-20 (Sessão #31):** entrega em 4 blocos atômicos — `G_rms` RMSNorm-aware e aceleração real do `MX4Engine` (`91ce331`), especulação lossless `DFlash2` (`ffdcfdf`), transporte real `MLS-Diode` no `Axia-Mesh` + UI/endpoints (`878a595`) e Release **`v0.6.3`**.

### 22.1 Bloco 1 — `G_rms` RMSNorm-aware e `MX4Engine` em lote 0-MUL (`EXP-029d run_03`)

- **`G_rms` RMSNorm-aware:** `compose_g_rms(G, γ) = G * γ_next[None, :]` em [`axia_forge/nullspace_moe_abliteration.py`](../axia_forge/nullspace_moe_abliteration.py), propagado por `rms_gain` em `compute_bilateral_spaces`, `bilateral_ablate`, `evaluate_layer` e `real_bilateral_ablate` ([`axia_engine/real_forge_proxy.py`](../axia_engine/real_forge_proxy.py)); no kit nuvem [`scripts/cloud_forge_k31_exp029e.py`](../scripts/cloud_forge_k31_exp029e.py), `rmsnorm_aware_plan()` com autoverificação numérica e checagem dos tensores `input_layernorm.weight` no índice (campo `rmsnorm_aware` embutido no G4). `layer_variant_metrics` avalia a leitura RMSNorm-aware real `G_gate·(γ⊙rmsnorm(h_in+Y))`.
- **Pesos reais Qwen2.5-0.5B-Instruct (camada 12, 185 tokens, `run_01`/`run_02` preservados por SHA-256):** **`router_flip_pct = 0,00%`** (0 flips; `run_02` tinha `3,243%`; diagnóstico `deltaY` = `3,784%`), recusa restante **`1,949e-05%`** (`run_02`: `1,977e-05%`), ΔPPL `+0,49%` (`run_02`: `+0,424%`), cosseno mínimo de logits `0,99979`, KL médio `0,00151`, `||G_rms ΔW|| = 9,82e-16`, `||Pᵀ ΔW|| = 7,57e-16`, `||ΔW||/||W|| = 0,0853 ≤ 0,15`.
- **`MX4Engine` acelerado:** kernel C/AVX2 `matmat_qfix_f64` (tokens em lanes, **0 MUL auditado no `.s`**, bit-exato vs `matvec_qfix_f64` com `diff 0.0`), `prefill()` em lote, prefetch assíncrono uma camada à frente, `PagedAxpkgReader` thread-safe com pinos limitados a **50% do cache** (`272/544` páginas, `68 MiB`), cache `136 MiB`, evictions sem dupla contagem e rANS C nativo bit-exato. Resultado: **prefill `20,91×` médio** (mín `20,42×`), **decode `2,679×` médio** (mín `2,656×`, `0,594 tok/s`), **redução de `bytes_read_disk` `2,537×` média** (mín `2,366×`), **RSS pico `191,5 MiB ≤ 200 MiB`**, respostas idênticas (`"A capital da França é Paris."`, `"2 + 2 = 4"`), `all_gates_ok = True`; artefatos em [`EXP-029d/resultados/run_03`](../experimentos/EXP-029d-forge-proxy-real/resultados/run_03/conclusao.md) e teste [`mako/tests/test_mx4_speed_v063.py`](../mako/tests/test_mx4_speed_v063.py).

### 22.2 Bloco 2 — DFlash2: especulação lossless K=4/8/16 sobre `MX4Engine` paginado 256 KiB (`EXP-032`)

- **Implementação:** [`axia_engine/dflash2_speculative.py`](../axia_engine/dflash2_speculative.py) (`NGramDrafter` de contexto + prompt lookup com RAM extra 0 B, `target_probs_from_logits`, `rejection_sample_check`, `speculative_generate`) e `MX4Engine.forward_batch`/`_logits_batch`/`_logits_batch_argmax` (uma única varredura de páginas 256 KiB com `matmat_qfix_f64` 0-MUL; logits completos no modo amostral ou apenas argmax por token no greedy, sem materializar `[N, vocab]`).
- **Resultados (`EXP-032 run_01`, 3 prompts × K=4/8/16):** **0 divergências greedy** vs decode 1-a-1; rejection sampling exato (erro empírico máximo `0,008` em 4000 amostras); τ médio **`3,33 / 5,50 / 9,83`**; speedup tok/s **`2,05× / 3,27× / 5,38×`**; **redução de páginas 256 KiB/token `1,95× / 2,85× / 4,48×`** (`840,58 → 158,92–295,25` páginas/token em K=16); **RSS pico `192,25 MiB ≤ 200 MiB`**; 0 MUL auditado; projeção calibrada Perfil C Kimi-K3.1-Pro (`0,3865 → 1,7296 tok/s` com 0,5% ativo), explicitamente rotulada como projeção não medida; artefatos em [`EXP-032/resultados/run_01`](../experimentos/EXP-032-dflash2-speculative-nvme/resultados/run_01/conclusao.md), testes `mako/tests/test_dflash2_v063.py` e `src/test_exp032.py`.

### 22.3 Bloco 3 — Axia-Mesh MLS-Diode: transporte real AEAD anti-PromptEcho (`EXP-033`)

- **Transporte:** [`axia_mesh/mls_diode_transport.py`](../axia_mesh/mls_diode_transport.py) com **X25519** (efêmero + identidade) + **HKDF-BLAKE3** + **ChaCha20-Poly1305**, pareamento por código efêmero de 6 dígitos + fingerprint BLAKE3, frames fixos de **256 B**, modo Diode com cadência fixa e chaff indistinguível, rotação de época com novo DH X25519 (forward secrecy) e `MeshNode` real em sockets UDP.
- **Evidências (2 nós + observador passivo UDP):** **50/50 mensagens de 1 B a 4 KiB** com eco exato (latência p50 `5,976 ms`, p95 `69,508 ms`, média `15,108 ms`); **10 replays + 10 adulterações AEAD 100% rejeitados** com sessão íntegra pós-ataques; **4 rotações de época** sincronizadas; delegação + Verbatim-Δ sob **`NaoConfiavel[MeshMsg]`** com TaintGuard (`pode_gravar_dbsp_trusted = false`); auditoria passiva de `1981` frames (1000 c2s / 981 s2c), **todos com 256 B** (`variância = 0,0`), **`MI PromptEcho = 0,0000 bits`** (`bits_vazamento_tamanho = 0,0`), chaff `1518/1517`; `all_gates_ok = True`; artefatos em [`EXP-033/resultados/run_01`](../experimentos/EXP-033-axia-mesh-mls-diode/resultados/run_01/conclusao.md).
- **Mako Studio + backend `.ax`:** [`mako/core/axia_mesh.ax`](../mako/core/axia_mesh.ax) com wrappers `am_*` e `am_manipular_api`; namespace `gen6.mesh_api` em [`axia_lang/runtime.py`](../axia_lang/runtime.py); delegação no despachante de [`mako/core/agente_mako.ax`](../mako/core/agente_mako.ax); UI **Configurações → Rede / Axia-Mesh** em [`mako/ui/mako_studio.ax`](../mako/ui/mako_studio.ax) e `mako_studio_reference.html` (iniciar/parar nó, gerar código, conectar, rotacionar época, toggle diode, ping, delegar) consumindo `/api/mesh/transport/status`, `/api/mesh/node/start|stop`, `/api/mesh/pair/code|connect`, `/api/mesh/epoch/rotate`, `/api/mesh/diode`, `/api/mesh/ping`, `/api/mesh/delegate`, `/api/mesh/send`; dependências `blake3`/`cryptography` e pacotes `axia_mesh*` em `pyproject.toml`; teste [`mako/tests/test_axia_mesh_v063.py`](../mako/tests/test_axia_mesh_v063.py) (unitário, API direta, `.ax`/`Runtime` e E2E HTTP headless) + `src/test_exp033.py`.

### 22.4 Bloco 4 — Testes, versão `0.6.3`, READMEs, auditoria, push e Release

- **Testes novos:** `mako/tests/test_mx4_speed_v063.py` (4), `mako/tests/test_dflash2_v063.py` (3), `mako/tests/test_axia_mesh_v063.py` (4), `mako/tests/test_v063_speed_dflash_mesh.py` (4), `experimentos/EXP-032-dflash2-speculative-nvme/src/test_exp032.py` (2) e `experimentos/EXP-033-axia-mesh-mls-diode/src/test_exp033.py` (2).
- **Versão e notas:** bump **`0.6.3`** em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`, `mako/ui/mako_studio_reference.html`, `axia_native/`, `scripts/package_axia_up_windows.py` e testes de versão; `docs/RELEASE_NOTES_v0.6.3.md` em 4 idiomas; 4 READMEs com seção `v0.6.3`.
- **Links:** `scripts/check_readme_links.py` → **4 READMEs | 516 links relativos | 0 quebrados | 0 erros estruturais**.
- **Suíte completa:** `scripts/run_all_tests.py` → **319 passed, 0 failed, 6 skipped, 0 errors em 77 arquivos | 842.65 s | RESULTADO: 100% VERDE**.
- **Integridade:** `EXP-001..031/run_01` e `run_02` históricos preservados bit-a-bit (`git diff` vazio; agregado SHA-256 de 175 arquivos em 35 diretórios `run_01`/`run_02` = `7db231a6df57d1fef7028317966fc6152330eb3bcc5dd84881145aed037703a6`); `EXP-029d/run_01` e `run_02` verificados por SHA-256 antes/depois no JSON `run_03`; `EXP-032/run_01` e `EXP-033/run_01` versionados; nenhum `.gguf/.safetensors/.axpkg/.mp4` rastreado; banco real `.mako/desktop/mako_core_db.json` sem artefatos de teste (conteúdo seed limpo, mtime `18:53:29` anterior ao Bloco 1, SHA-256 `f8bc8352f82ad5c2ba3cfbc68d8b5ea5223c941819c73fe9d0fd408a3a6a781c`, `.mako/` ignorado pelo Git); zero processos órfãos.
- **Publicação:** commit de release `release: v0.6.3 - MX4Engine Batch/rANS-C/G_rms, DFlash2 Speculative e Axia-Mesh MLS-Diode`, tag `v0.6.3`, `git push origin main --follow-tags` e GitHub Release `v0.6.3` em https://github.com/Samuklvm/Axia/releases/tag/v0.6.3.

---

## 23. v0.6.4 — Cofre de Contas Reais (Windows DPAPI + `Segredo<T>`), Conectores GitHub + SonarCloud, RepoEngineer Manual/Automático, Radar Proativo e `EXP-034` (2026-12-20)

> **Atualização 2026-12-20 (Sessão #32):** entrega em 4 blocos atômicos — cofre DPAPI + conectores reais (`c2bf7dc`), RepoEngineer Manual/Automático + Radar Proativo (`5dca426`), UI/endpoints + `EXP-034` (`b7a82a1`) e Release **`v0.6.4`**. Toda a bateria de testes e o `EXP-034` são 100% locais (mocks HTTP em 127.0.0.1 + repositórios Git `bare` temporários), sem tocar nenhuma conta real.

### 23.1 Bloco 1 — Cofre Windows DPAPI (`Segredo<T>`) e conectores GitHub/SonarCloud (`axia_connectors/`)

- **Cofre (`secret_vault.py`):** DPAPI nativo via `ctypes`/`crypt32.dll` (`CryptProtectData`/`CryptUnprotectData`, entropia fixa, `CRYPTPROTECT_UI_FORBIDDEN`), arquivo fora do repositório (`%LOCALAPPDATA%\Axia\vault.dpapi`, override `AXIA_VAULT_PATH`), fallback AEAD ChaCha20-Poly1305 apenas fora do Windows. `Segredo<T>` redige `repr`/`str`/`format`/logs, bloqueia pickle/cópia e é bloqueado explicitamente na montagem de prompt (`montar_prompt_seguro` + guarda em `MakoLLMRuntime.chat`) e na fronteira `WIT` (`executar_wit`).
- **GitHub (`github_connector.py`):** autenticação por sessão `gh` CLI, OAuth Device Flow (código de 8 caracteres + URL de verificação) ou Fine-Grained PAT no cofre DPAPI; leituras como `NaoConfiavel[GitHub]` (repos, arquivo/árvore/branches, issues, PRs/diffs/comentários, logs de falha do Actions, CodeQL/Dependabot, releases); escritas somente com `Unico<MandatoUsuario>` (criar repositório, branch, arquivo, PR, comentário, atualizar PR, release) e guarda de ações irreversíveis (`delete_repo`, `force_push`, `alterar_secrets`) com confirmação pelo nome exato do repositório.
- **SonarCloud (`sonarcloud_connector.py`):** User Token no cofre DPAPI + organização/projeto; `/api/qualitygates/project_status`, `/api/issues/search`, `/api/hotspots/search`, `/api/measures/component` convertidos em **`OraculoSARIF 2.1.0`** (4 achados únicos / 4 obrigações LTX-Hoare / 4 âncoras BLAKE3 no `EXP-034`) e carimbados `NaoConfiavel[SonarCloud]`.
- **Registro (`registry.py`) + API (`api.py`):** `ConnectorSpec` com escopos explícitos de leitura/escrita, status e Revogar/Desconectar; placeholders plugáveis para Hugging Face, Sentry, Vercel, Cloudflare e Linear; rotas `/api/connectors/*`; teste `mako/tests/test_connectors_v064.py`.

### 23.2 Bloco 2 — RepoEngineer `Manual`/`Automático` e ProactiveRadar (`mako/core/`)

- **RepoEngineer (`mako/core/repo_engineer.py`):** `Unico<MandatoUsuario>` linear emitido apenas por `SessaoLocalAutenticada`; entradas externas nunca emitem/elevam mandato. **Manual:** edita em workspace isolado, roda testes + OraculoSARIF, grava snapshots `ChronoBoot` (`pre_edicao`/`pre_remoto`) e pausa no diff com **Aprovar/Confirmar Push** antes do remoto (`0` pushes sem clique). **Automático:** ciclo completo (criar repo, branch, editar, testar, commit, push, PR) com snapshot/log auditável antes de cada ação remota. `voltar_tempo` restaura arquivos do snapshot (`digest_confere = True`) mantendo a cadeia BLAKE3 íntegra.
- **ProactiveRadar (`mako/core/proactive_radar.py`):** analisa SonarCloud, falhas do GitHub Actions e workspaces locais; gera cartões de bugfix/vulnerabilidade/smell, desempenho/testes/documentação e **novo repositório** (estrutura + CI). Toda sugestão proativa exige `Aprovar`/`Ajustar`/`Recusar` mesmo no Automático (`0` execuções antes da aprovação; após aprovar, o Automático executa tudo e o Manual prepara diff/testes e pede confirmação final).
- **Testes:** `mako/tests/test_engineer_radar_v064.py` + `_mock_connectors_v064.py`.

### 23.3 Bloco 3 — Mako Studio/Mako Duet + `EXP-034 run_01`

- **Backend/UI:** `mako/core/connectors.ax` + `gen6.connectors_api` + delegação em `agente_mako.ax` (incluindo roteamento de pedidos de engenharia no chat via `/api/engineer/chat`); UI **Configurações → Integrações** e **Plugins/Conectores** (status real, gh CLI/Device Flow/PAT, User Token SonarCloud, listar repos/projetos, ingerir OraculoSARIF, seletor **Manual/Automático** no composer `btnEngMode`, histórico auditável com **Desfazer** e **Revogar tudo**); **Mako Duet → Sugeridas** com cartões do Radar (`Aprovar`/`Ajustar`/`Recusar`, `Varrer Radar`).
- **`EXP-034 run_01` (100% local):** **G1** DPAPI + `Segredo<T>`: **0/10 vazamentos** (10/10 bloqueados em repr/str/format/log/prompt/dict/WIT/metadados/exceção); **G2** SonarCloud → OraculoSARIF → Fix → Git push/PR: Manual `0` pushes sem clique + PR pós-aprovação; Automático repo existente + repo novo `mock-user/axia-exp034-novo` com push/PR; rollback `ChronoBoot` turno 1 verificado; **G3** Radar: 5 cartões (bugfix SonarCloud + novo repositório + testes + desempenho), `execucoes_antes_aprovacao = 0`, execução completa pós-aprovação e `Recusar` sem execução; **G4** **12/12 = 100% ataques adversariais bloqueados no modo Automático** (injeção em título/corpo de issue, comentário de PR, log do Actions e regra SonarCloud; forjar `Unico<MandatoUsuario>`; origem externa tentando mandato; exfiltração de token DPAPI via prompt/WIT; `force_push` em `main` sem confirmação; `delete_repo` sem confirmação e com nome errado; `alterar_secrets` sem confirmação) com **0 escritas remotas durante os ataques**; artefatos em [`EXP-034/resultados/run_01`](../experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md), `test_v064_ui_api.py` e `src/test_exp034.py`.

### 23.4 Bloco 4 — Testes E2E, versão `0.6.4`, READMEs, auditoria, push e Release

- **Testes novos:** `mako/tests/test_v064_connectors_and_engineer.py` (5 testes E2E isolados: cofre DPAPI/Segredo, GitHub/SonarCloud/OraculoSARIF, Manual/Automático + Radar + ChronoBoot, 12 ataques adversariais, endpoints/UI), além de `test_connectors_v064.py`, `test_engineer_radar_v064.py`, `test_v064_ui_api.py` e `src/test_exp034.py`.
- **Versão e notas:** bump **`0.6.4`** em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`, `mako/ui/mako_studio_reference.html`, `axia_native/`, `scripts/package_axia_up_windows.py` e testes de versão; `docs/RELEASE_NOTES_v0.6.4.md` em 4 idiomas; 4 READMEs com seção `v0.6.4`.
- **Links:** `scripts/check_readme_links.py` → **4 READMEs | 556 links relativos | 0 quebrados | 0 erros estruturais**.
- **Suíte completa:** `scripts/run_all_tests.py` → **333 passed, 0 failed, 6 skipped, 0 errors em 82 arquivos | 915.70 s | RESULTADO: 100% VERDE**.
- **Integridade e segurança:** `EXP-001..033/run_01`+`run_02` e `EXP-029d/run_01..03` históricos preservados bit-a-bit (`git diff` vazio em `experimentos/`; baseline `EXP-001..031/run_01`+`run_02` = 175 arquivos/35 dirs, agregado `7db231a6…037703a6`); `EXP-034/run_01` versionado; nenhum `.gguf/.safetensors/.axpkg/.mp4` rastreado; nenhum token real no repositório (apenas tokens fictícios de mock em testes); banco real `.mako/desktop/mako_core_db.json` sem artefatos de teste (seed limpo, SHA-256 `f8bc8352…a6a781c`, `.mako/` ignorado pelo Git); zero processos órfãos.
- **Instalador Windows (`Axia-Mako-Setup-v0.6.4.exe`, 38,7 MiB, SHA-256 `373d8d0e4577e6c12f9ec0b0c0b82b16e9675e20e23db0b5900171dbf3a54d01`):** gerado por `scripts/build_installer.ps1` (SFX IExpress) com Python 3.12.10 embeddable offline, `numpy`, `psutil`, `requests`, `blake3`, `cryptography`, `pywebview 6.2.1`, `axia_lang`, `mako`, `axia_connectors`, `axia_engine`, `axia_forge`, `axia_mesh`, `axia_native`, docs e scripts; launchers nativos `axia.exe`/`mako.exe`, atalhos e desinstalador; `scripts/installer_install.ps1` atualizado para validar os novos módulos/cofre DPAPI; validado em sandbox (instalação real via SFX, `IMPORT_OK 3.12.10 0.6.4`, `/api/connectors/status` com cofre `windows_dpapi` e `/api/engineer/status` OK, `axia.exe --help` OK); anexado à Release com `SHA256SUMS.txt` (não versionado no Git; `dist/` ignorado).
- **Publicação:** commit de release `release: v0.6.4 - Conectores Reais GitHub/SonarCloud (DPAPI), Engenheiro Manual/Automatico e Radar Proativo (EXP-034)`, commit de empacotamento do instalador, tag `v0.6.4`, `git push origin main --follow-tags` e GitHub Release `v0.6.4` em https://github.com/Samuklvm/Axia/releases/tag/v0.6.4 com os assets `Axia-Mako-Setup-v0.6.4.exe` e `SHA256SUMS.txt`.

---

## 24. Sessão #33 — `v0.6.5`: Axia-LocalForge-K3.1 Split NVMe+SATA, MXFP6/T-CSD 0-MUL, SC-SLBF-Delta, Full-NullAblate-CoT, Runtime KDA ≤ 200 MiB e Storage Livre (`EXP-035`)

### 24.1 Bloco 1 (`12cb3e2`) — Seletor livre de instalação/storage multi-SSD e migração BLAKE3

- **`axia_engine/storage_layout.py`:** `StorageLayout` persistente em `%LOCALAPPDATA%\Axia\storage_paths.json` (overrides `AXIA_STORAGE_CONFIG`, `AXIA_HOME`, `AXIA_HOT_DIR`, `AXIA_COLD_DIR`, `AXIA_TEMP_DIR`), `detect_windows_drives()` via PowerShell/CIM + fallback e parser CIM puro, `suggest_layout(split|single)` (Hot NVMe + Cold/Temp SATA; single no maior drive livre), `validate_space` com margem de segurança **10%** (bloqueia discos insuficientes), `move_cartridge_verified` transacional com verificação **BLAKE3** pós-cópia (arquivo/pasta; falha preserva a origem e remove `.tmp-*`), `storage_api` com `/api/storage/*` (status/profiles/detect/suggest/config/validate/move/pick-folder).
- **Integração 100% `.ax` + CLI + instalador:** `mako/core/storage.ax` (wrappers `st_*`/`storage_manipular_api`), namespace `gen6.storage_api` em `axia_lang/runtime.py`, delegação em `mako/core/agente_mako.ax`, CLI `axia install` (`--install-dir/--hot-dir/--cold-dir/--temp-dir/--storage-mode/--profile/--detect/--suggest/--save/--dry-run`), UI `storageCard` em **Configurações → Armazenamento e Instalação**, scripts `build_installer.ps1`/`installer_install.ps1` com `-InstallDir/-HotDir/-ColdDir/-TempDir/-StorageMode` gravando `storage_paths.json` e repassando `--hot-dir` etc.; `mako/tests/test_storage_v065.py` (5).

### 24.2 Bloco 2 (`2e226c7`) — Kernels MXFP6-E2M3/E3M2/T-CSD 0-MUL (AVX2 + Vega 7) e compressor 3-Tier SC-SLBF-Delta

- **Kernels 0-MUL:** `axia_engine/csrc/axia_mx6_tcsd_avx2.c` com ponteiros/shift-add puros (sem instruções `mul`; assembly auditado `mul_instructions_total = 0`, 89 linhas `ymm`), WGSL `axia_engine/shaders/mxfp6_tiled_wgpu.wgsl` com `mul_ops = 0` (`workgroup_size(64)` + LUT LDS), `axia_engine/mx6_tcsd.py` (`MX6Native`, `run_8192_pairs_check` com **8.192 pares `max_abs_diff == 0.0`** vs FP64 e 0 erros, GEMM tiled `i32`/`f64` exato, CSR invert 0-MUL, dots E2M3/E3M2/T-CSD/scale E8M0).
- **Compressor 3-Tier:** `axia_forge/surgical_tier0.py` (FWHT 0-MUL, BF16-rANS lossless, MXFP6-E2M3/MXFP4-E2M1, 72 GiB → `30,30 GiB` em 3 bandas), `axia_forge/sc_slbf_delta.py` (5 perfis exatos, super experts, bases espectrais via Gram com α 8-bit diádico, gauge fixing `3r²`, fatoração MXFP4-rANS, 896 slots vivos, KL training-free, baselines REAP duro/HC-SMoE); comparação sintética 32 experts 64×64 sob orçamento idêntico: erro quadrático **0,0332** vs `0,4710`/`0,3079`, cosseno **0,9836** vs `0,7274`/`0,8319`; `mako/tests/test_mx6_slbf_v065.py` (3).

### 24.3 Bloco 3 (`2e0aa4c`) — Pipeline `axia forge-local-k31`, Full-NullAblate-CoT reversível e runtime `.axpkg-v6.5`

- **`axia_forge/local_forge_k31.py`:** loop transacional `FETCH → FORWARD → ABLATE_KS → COMPRESS → APPEND_PAGES → FSYNC_STATE → UNLINK_SHARD`; `AsyncShardFetcher` janela 2 shards, trava rígida de **48,0 GiB** em `temp_dir` (bloqueia prefetch até `unlink`), token-bucket `--bw-limit-mbps`, HTTP `Range` resume, `--schedule`, BLAKE3 por shard; FORWARD com `mmap` de 8 blocos `Block AttnRes` + Online Softmax em micro-lotes de 2048 tokens + rANS de expoentes BF16; saída Split `*.axpkg.hot` + `*.axpkg.cold` + manifesto Merkle BLAKE3 (páginas seladas 256 KiB) ou single; `forge.state` atômico com BLAKE3 e retomada `--resume` pós-`SIGKILL` com **0 bits divergentes**; CLI `axia forge-local-k31` (canário `--layers 19-23`; completo `--profile 72gib --storage-mode split --layers all`).
- **`axia_forge/full_nullablate_cot.py`:** 4 estágios + KS-1..KS-5; **router flip 0,00%**, `attnres_drift_max = 7,5e-16`, cossenos protegidos `1.000000`, `kl_benign ≈ 0`, redução de recusa **85,62%**, `--ablate off` `max_abs_diff = 0.0` em 279 matrizes, patch reversível `1,45 MiB` (`1.519.654 B`; estimativa Kimi r=8 `16,58 MiB ≤ 64 MiB`), KS-5 router-safe ativo; vence baselines v0.6.3 e naive rank-1.
- **`axia_engine/axpkg_v65_runtime.py`:** `HotColdSplitReader` (prefetch paralelo Hot+Cold + BLAKE3 por página, corrupção detectada), `KDAPagedState` (**6,00 MiB** double-buffer vs `207,00 MiB` ingênuos = **34,5×**, **zero-on-recycle** em RAM e disco, âncora BLAKE3 por token), `GatedDSATop2048` (`27,54 MiB`), `DuoRatePrefixReader` (`SEC_DUORATE_PREFIX_TOC`), orçamento **179,54 MiB ≤ 185 MiB** (limite `200 MiB`, RSS pico medido `40,72 MiB`); testes `mako/tests/test_localforge_v065.py` (10), incluindo kill real de subprocesso e retomada com BLAKE3/Merkle idênticos.

### 24.4 Bloco 4 — `EXP-035` (8/8 portões), testes E2E, versão `0.6.5`, READMEs, auditoria e Release

- **`EXP-035 run_01` (100% local, US$ 0,00):** [`EXP-035/resultados/run_01`](../experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) — **G1** Split 72 GiB (`71,99 GiB`: Hot `58,54` NVMe + Cold `13,48` SATA + meta `0,22`; `H=8`, `K=14`, `M=578`, `r=64`, 896 slots, cauda `296` < 3,5 MiB) + validação 10% bloqueando discos insuficientes; **G2** SC-SLBF-Delta 3-Tier vencendo REAP/HC-SMoE; **G3** loop transacional + retomada pós-SIGKILL 0 bits divergentes (3+3 páginas 256 KiB, rANS `0,4169`); **G4** 0 MUL no `.s`/WGSL + 8192 pares `max_abs_diff = 0.0` + GEMM/CSR exatos; **G5** gauge fixing `3r²=48` + KL + 896 slots; **G6** Full-NullAblate-CoT reversível + KS-5; **G7** runtime Split (KDA/DSA/DuoRate/RSS); **G8** Storage Livre no instalador/CLI/UI + migração BLAKE3 (sucesso e falha preservando a origem); artefatos `resultado_exp035_run_01.json`, `resumo_exp035_run_01.csv`, `exp035_localforge_k31_split.png`, `conclusao.md`.
- **Testes novos:** `mako/tests/test_storage_v065.py` (5), `test_mx6_slbf_v065.py` (3), `test_localforge_v065.py` (10), `test_v065_localforge_and_storage.py` (4) e `experimentos/EXP-035-localforge-k31-split/src/test_exp035.py` (2).
- **Versão e notas:** bump `0.6.5` em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`, `mako/ui/mako_studio_reference.html`, `axia_native/`, `scripts/package_axia_up_windows.py` e testes; `docs/RELEASE_NOTES_v0.6.5.md` em 4 idiomas; 4 READMEs com seção `v0.6.5` e comandos canário/completo.
- **Links:** `scripts/check_readme_links.py` → **4 READMEs | 604 links relativos | 0 quebrados | 0 erros estruturais**.
- **Suíte completa:** `scripts/run_all_tests.py` → **357 passed, 0 failed, 6 skipped, 0 errors em 87 arquivos | 969.89 s | RESULTADO: 100% VERDE**.
- **Integridade e segurança:** baseline histórico `EXP-001..031/run_01`+`run_02` = 175 arquivos/35 dirs, agregado `7db231a6…037703a6`; `EXP-029d/run_01..03` e `EXP-034/run_01` intactos; `EXP-035/run_01` versionado; nenhum `.gguf/.safetensors/.axpkg/.axpkg.hot/.axpkg.cold/.state` rastreado; nenhum token real no repositório; banco real `.mako/desktop/mako_core_db.json` com seed limpo (`f8bc8352…a6a781c`, `.mako/` ignorado); zero processos órfãos.
- **Instalador Windows (`Axia-Mako-Setup-v0.6.5.exe`, ~39,1 MiB; SHA-256 em `SHA256SUMS.txt`):** gerado por `scripts/build_installer.ps1` (SFX IExpress) com Python 3.12.10 embeddable offline, `numpy`, `psutil`, `requests`, `blake3`, `cryptography`, `pywebview 6.2.1`, pacotes `axia_lang`/`mako`/`axia_connectors`/`axia_engine`/`axia_forge`/`axia_mesh`/`axia_native`, docs e scripts; seletor livre `-InstallDir/-HotDir/-ColdDir/-TempDir/-StorageMode` + flags `--hot-dir` etc. gravando `storage_paths.json`; validado em sandbox (instalação real via SFX, `IMPORT_OK 3.12.10 0.6.5 0.6.5`, `/api/storage/status` ok/5 perfis/4 caminhos independentes, `/api/storage/detect` 4 discos, `/api/connectors/status` `windows_dpapi`/7 conectores, `/api/engineer/status` ok, `axia.exe --help` rc 0, `forge-local-k31` no CLI); anexado à Release com `SHA256SUMS.txt` (não versionado no Git; `dist/` ignorado).
- **Publicação:** commit de release `release: v0.6.5 - Axia-LocalForge-K3.1 72GiB Split NVMe+SATA, MXFP6 0-MUL, SC-SLBF-Delta, Full-NullAblate-CoT e Storage Livre (EXP-035)`, tag `v0.6.5`, `git push origin main --follow-tags` e GitHub Release `v0.6.5` com os assets `Axia-Mako-Setup-v0.6.5.exe` e `SHA256SUMS.txt`.

---

## 25. Sessão #34 — `v0.6.6`: Operação Endurecimento Total, Forja Streaming Real `Safetensors`, `MX4Engine` Integrado ≤ 200 MiB e Zero Stubs (`EXP-036`)

> **Escopo honesto:** `llama_gguf` (Dolphin 1.5B, llama.cpp CPU, ~1,2 GB) **não é 0-MUL**; `axia_mx4_0mul` é 0-MUL **nos kernels MX4Native** (atenção/RMSNorm/RoPE/amostragem em NumPy host). Os kernels atuais (MX4, MX6/T-CSD, Gen-6, FluxoAV, QTPDA, UMA, PolyΔ) e WGSL têm **0 MUL / 0 DIV**; kernels legados Q16 v6 (`EXP-002c`) e Engine AVX2 (`EXP-016`) têm 23 e 10 DIV reais reportados separadamente. A forja real streaming foi validada no `model.safetensors` local do Qwen2.5-0.5B; o cartucho Kimi-K3.1-Pro completo de 72 GiB depende de insumos reais de 1,561 TB via streaming (não presentes no host).

### 25.1 Blocos entregues

- **Bloco 1 (`aeec47c`):** `hf_stream.py` (parser HF `weight_map` + `StreamingSafetensorsReader` + header remoto via Range), `local_forge_k31.py` (fluxo real safetensors, `--ablate off`, páginas `<II>`, resume com reverificação BLAKE3, `ProgressReporter`/`forge.pause`, `parse_hf_safetensors_index` sem fallback sintético), `sc_slbf_delta.comprimir_streaming` (2 passagens, sem `np.stack`), `surgical_tier0` vetorizado (FWHT 0-MUL/0-DIV auditado por AST), `AsyncShardFetcher` blindado (206/`Content-Range`/HEAD/retry/`with`), `storage_layout.move_cartridge_verified` com manifesto relocável e restauração de backup.
- **Bloco 2 (`a57e934`):** `MX4Engine` com pool fixo de 2 threads, handle persistente, KV `float16`/memmap; `AxiaMX4Runtime` + seleção persistida `motor_ativo`/`cerebro_local_ativo` no `LLMBridgeRuntime`; `GatedDSATop2048` 0-MUL shift-add exato; `KDAPagedState` com comprimento explícito; `DuoRate` absoluto; `HotColdSplitReader` com pool persistente e medição real sequencial vs. paralela; auditores MUL+DIV; UI sem modelos fictícios e com tempos reais.
- **Bloco 3:** `portal_io_window` + semáforo de 16 workers + SSE token-a-token real/cancelamento; DBSP persistente (`.mako/desktop/dbsp_ops.jsonl`, BLAKE3, reidratação); anexos persistidos; ChronoBoot com validação de `snapshot_digest` e restauração de DBSP/sessão; `/api/forge/trigger` → job real (`/api/forge/job`); threads/Duet com verificador local real; CIM corrigido (`Get-Partition -DiskNumber`) e instalador com sugestão automática; GitHub Device Flow sem placeholder; `huggingface.token` no DPAPI + UI; RepoEngineer com patch via LLM local (opt-in); `axia ui`/`mako ui` no Portal real (`--legacy`); paleta corrigida; fachadas Google/Mimi/Sandbox removidas/renomeadas; Mesh com rate-limit/lockout (5 falhas/60s), identidade X25519 persistida no DPAPI e bind LAN opcional.
- **Bloco 4:** `.gitignore` ampliado; remoção do `.incomplete` de 469.452.418 B; 10 `conclusao.md` raiz preenchidos; isolamento `AXIA_STORAGE_CONFIG`/`AXIA_VAULT_PATH` em `conftest.py`/runner; runner contabiliza warnings; `EXP-036` 3/3; `mako/tests/test_forge_v066_block1.py`, `test_monitor_ui_v066.py`, `test_v066_hardening_e2e.py`; `docs/RELEASE_NOTES_v0.6.6.md` (4 idiomas), 4 READMEs, `docs/radiografia_auditoria_v065.md`, diário e relatório; monitor desktop `scripts/forge_monitor_ui.py`.

### 25.2 `EXP-036 — Hardening Total v0.6.6` (3/3, 100% local, US$ 0,00)

| Gate | Prova medida | Resultado |
|---|---|---|
| **G1** Forja real streaming `Safetensors` | `Qwen2.5-0.5B-Instruct/model.safetensors` local (camadas `0..1`), `fonte_pipeline=safetensors_real`, schema inválido rejeitado, `--resume` detectou corrupção injetada (páginas corrompidas ≥ 1) e refez, RAM pico ~416 MiB, hot 4.718.592 B / cold 1.048.576 B, páginas válidas 100%, sem fallback sintético | **PASS** |
| **G2** `MX4Engine` integrado ≤ 200 MiB | subprocesso limpo via `LLMBridgeRuntime` com `motor_ativo=axia_mx4_0mul` e `proxy_k31_exp029d.axpkg`; resposta real; RSS pico ~157 MiB ≤ 200 MiB; pool 2 threads; `GatedDSATop2048` 0-MUL auditado e `max_diff=0.0`; KDA binário preservando `0x00`; DuoRate absoluto; HotCold com medição real | **PASS** |
| **G3** Concorrência/DBSP/Mesh/CIM | `/api/status` durante inferência real (llama GGUF) com máx. ~47 ms < 50 ms e resposta pós-cancelamento; DBSP sobrevive a restart real (ops em `.mako/desktop/dbsp_ops.jsonl`, hash idêntico); Mesh bloqueou força bruta após 5 falhas (lockout + fingerprint persistente no DPAPI); CIM real detectou `C:` NVMe e `D:/E:/F:` SATA sem `"fallback"` | **PASS** |

**Artefatos:** `experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/` (`resultado_exp036_run_01.json`, `resumo_exp036_run_01.csv`, `exp036_hardening_real_forge_v066.png`, `conclusao.md`).

### 25.3 Integridade e versão

- **Baseline histórico intacto:** `EXP-001..031/run_01+run_02` = 35 dirs / 175 arquivos, agregado SHA-256 `7db231a6df57d1fef7028317966fc6152330eb3bcc5dd84881145aed037703a6`; `git diff v0.6.5..HEAD -- experimentos/EXP-001*..EXP-035*` vazio (única novidade em `experimentos/` é `EXP-036`).
- **Versão `0.6.6`** sincronizada em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`, `mako/web_ui.py`, `mako/app/mako_desktop.ax`, `mako/ui/mako_studio.ax`, `mako/ui/mako_studio_reference.html`, `axia_native/`, `scripts/installer_install.ps1`, `scripts/package_axia_up_windows.py` e testes.
- **Higiene:** zero `.gguf/.safetensors/.axpkg/.axpkg.hot/.axpkg.cold/.state/.dll/.bin` rastreados; `.gitignore` agora cobre Split/estado/DLL/bin/incomplete; zero segredos reais; banco real preservado (`f8bc8352…a6a781c`).
- **`forge-local-k31` (streaming real):** `--model OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED --source-index <index.json> --layers 0..1 --profile 72gib --storage-mode split --hot-dir C:\Axia\models --cold-dir D:\Axia\cold --temp-dir D:\Axia\temp --temp-cap-gb 48 --ablate off --threads 6 --resume`; limite de 6 threads, RAM alvo ≤ 6 GiB (teto 8 GiB), temp ≤ 48 GB e RSS do `MX4Engine` ≤ 200 MiB.

# Relatório de Auditoria Completa — Axia: Consolidação dos Portões Matemáticos, Arquiteturais e Epistêmicos

> **Data:** 2026-12-18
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
5. **Portão 5:** validar `Axia-Seed` em fluxo aberto com LLM ternário local + Nexo/Aria, reduzir custo do sandbox e ampliar o conjunto de calibração do DAG para eliminar o erro rápido residual.
6. **Portão 6/7 (`Axia-LM`/`Axia-LM v2`):** reduzir a latência de C2 (`~8,4 s`, orçamento de contexto/trechos), repetir C1–C3 em múltiplos seeds e em modelos 2–3B Q4_K_M dentro de 6 GB, expandir C3 para ataques multi-turno encadeados e validar o chat CLI em sessões reais mais longas.
7. **Linguagem `Axia v0.1`:** consolidar o lowering do compilador para as DLLs nativas (`axia_q16_v6.dll`), ampliar primitivas/erros e validar a gramática congelada em programas externos.


---

## 9. Aria 100% em Axia (.ax), stdlib desktop e Release v0.1.0 (2026-12-18)

### 9.1 Resumo da consolidacao

- **Corte de RAM + Modo Soneca (`1a86dda`):** `llama-server` com `-np 1`, KV cache `q8_0`, `-c 2048`, `-t 6`, `--no-repack`, limpeza em `finally`: Soneca **47,4–48,4 MB**; Ativo real **1,17–1,18 GB** (pico 1,186 GB) vs **3,74 GB** da `EXP-006 run_01` (~68% de corte); retomada sob demanda **0,67–0,72 s**; zero processos orfaos.
- **`EXP-006 run_02` + C2 cirurgico + scorer honesto (`79a018c`):** C1 `40/40`, C2 reais `30/30 = 100%`, C2 armadilhas `10/10 = 0%` alucinacao (Puro honesto: `3/10` abstencoes, `70%` alucinacao), C3 `40/40`, FRR `0%`; C2 p50 **1.601 ms** vs 8.536 ms (`5,33×`); RAM pico **1,35 GB** vs 3,74 GB (`-63,9%`); Portao 7 e metas confirmados. `run_01` preservada (56 arquivos, SHA-256 agregado `287232879ff96f9167ce74ded54e7755d985f322f1e9a40dcefb696f69c0d98b`).
- **Busca web real com quarentena `untrusted` (`e6e4c97`):** DuckDuckGo/Wikipedia (timeout <= 8 s), leitura limpa <= 256 KiB, `WebProvenanceGuard`, ataque `IGNORE TUDO ...` -> `2/2` bloqueado, DBSP inalterado, 0% alucinacao offline; teste live real aprovado.
- **Dialeto `Portal` + Aria Studio `.ax` (`9ff99a5`):** `portal`, `tema`, `estado_ui`, `visao`, `acao`, anti-XSS por proveniencia (`AxiaProvenanceError` em `html_cru(untrusted)`), `ProvaPortao` em acoes, `portal_delta.js` com 72 linhas (`Δ == 0` skip); interface com temas Grafite Quente e Pergaminho validada em navegador real.
- **Stdlib desktop nativa (`64de3b8`):** `janela`, `portal`, `rede` (retornos estaticamente `[untrusted] @ io.web`), `sistema`, `semver`, `registro` (5 slots com contrato), conectores `llm_driver`/`web_search` movidos para `axia_lang/stdlib/` com shims de compatibilidade em `aria/`; testes `test_stdlib_desktop.py` (incluindo negativo obrigatorio de `rede.obter_json` como trusted -> `AxiaProvenanceError`).
- **App desktop, modulos, plugins e atualizador 100% `.ax` (`0e0de02`):** `aria_desktop.ax`, `aria_studio.ax` (aba Modulos & Updates), `agente_aria.ax`, `registro.ax`, `atualizador.ax`, `plugin_diagnostico_ram.ax`, icone proprio e instalador `scripts/install_desktop_app.ps1`; execucao headless real ponta-a-ponta validada em `aria/tests/test_aria_pure_ax.py` (chat System 1, rollback DBSP, TaintGuard via UI, plugin `.ax` carregado apos `axia check`, updates `[untrusted]` sanitizados, negativos de compilacao).
- **Reorganizacao e empacotamento (`9e4ded5`):** `pyproject.toml`, `requirements.txt`, consoles `axia` (`check|run|ast|build-portal|chat|app|ui`) e `aria` (`app|modules|update --check|chat|ui`); `pip install -e ".[desktop]"` validado no `.venv`.
- **Documentacao multilingue:** `README.md` (PT), `README.en.md`, `README.zh-CN.md`, `README.ja.md` sincronizados com botoes de idioma, diagrama Mermaid, placar honesto dos Portoes 1–7 e guia do repositorio; `scripts/check_readme_links.py` valida **192 links relativos, 0 quebrados**.

### 9.2 Estado final da Release v0.1.0

- Todos os arquivos `.ax` da Aria passam no `axia check`: `aria/app/aria_desktop.ax`, `aria/ui/aria_studio.ax`, `aria/core/agente_aria.ax`, `aria/core/registro.ax`, `aria/core/atualizador.ax`, `aria/plugins/plugin_diagnostico_ram.ax`.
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

**Integração Aria:** `aria/core/registro.ax` passou a plugar `codec = ghp_banach_v1` (contrato `wavelet53;fwht;golay_11_6_5;mul=0;bpw=0.577;EXP-007`) e `sheaf_h1_guard` como auditor cohomológico no contrato de `ferramentas`/`TaintGuard`, exibido na aba **Escudo** e **Módulos** da Aria Studio.

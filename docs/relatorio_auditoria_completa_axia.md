# Relatório de Auditoria Completa — Axia: Consolidação dos 5 Portões Matemáticos e Arquiteturais

> **Data:** 2026-12-18
> **Escopo:** Fases 1–5 da madrugada Axia (`EXP-002 run_09`, `EXP-002b run_04`, `EXP-002c run_04`, `EXP-003 run_01`, `EXP-004 run_01`) e fechamento global do repositório.
> **Princípio de auditoria:** honestidade científica — todo critério é reportado com o valor medido e o veredito real (`CONFIRMADO`, `REFUTADO`, `PARCIAL`), incluindo ressalvas, regressões, bugs corrigidos e limitações de validade. Nenhum resultado é arredondado para cima nem maquiado.

## 1. Sumário Executivo

| Portão | Fase / Experimento | Veredito | Evidência central |
| --- | --- | --- | --- |
| **Portão 1** | Fase 1 — `EXP-002 run_09` (`AnisoCSD2-16`/`AnisoShift-8`, perda v9) | **PARCIAL — 2/4** (`B9` + `C9` confirmados; `A9` + `D9` refutados) | `MUL=0` 192/192, `209/209` integridade, `B9 36/36` ($\hat\lambda\approx-0,162$ a $-0,165$), `C9 3/3` (economia 72,6–75,8%, ADDs efetivos `1165,7–1319,0 < Static-v9 1359,4`); mas `A9` falha em dist/LCA/erro base e `D9` fica em redução 80% `37,4–42,8% < 45%`. |
| **Portão 2** | Fase 2 — `EXP-002b run_04` (mundo real + `axia_full_ast_large`, 90 treinos) | **REFUTADO na `run_04`** (histórico: confirmado na `run_03`) | `5852,16 bits = 0,714375 KB = 2,9158%` → **`34,296×` < 35×**; DAG zero-shot `3,61×` < 4×; AST e AST grande ainda atrás de `Static-v9` e `Euc`. `MUL=0` 81/81, `0 NaN`. |
| **Portão 3** | Fase 3 — `EXP-002c run_04` (kernel v4 `AnisoCSD2-16` AVX2, 0-MUL) | **CONFIRMADO e reforçado** | `kernel_axia_q16_v4.s` 26.245 linhas com **`0` multiplicações**; DLL vs PyTorch `7,18e-5 < 1e-3`; vs referência Q16 **`0.0` bit-exato**; Adapt+CF `0,4343 µs` (batch=1) e `0,1087 µs` (batch=64); `21,49M q/s` em 4T; Zero-Delta `0,3484/0,0441 µs`. Ressalvas: queda de escala em 8T e busca E2E mais lenta que Euc. |
| **Portão 4** | Fase 4 — `EXP-003 run_01` (`Verbatim-Δ` DBSP bitemporal, 25k turnos × 3 seeds) | **CONFIRMADO nas 3 seeds** | Literal `500/500` (100%), contradições `200/200`, rollback `50/50`, envenenamento bloqueado `100/100`, RSS máx. `70,4 MB`, p95 máx. `0,0091 ms`, blocos ≥256 KiB (27 blocos, `min_full=262.149 B`), `6,86 MB` vs `102,4 MB` (14,9×), escrita `151×` mais rápida, leitura `1,31–1,35×`. |
| **Portão 5** | Fase 5 — `EXP-004 run_01` (`Axia-Seed` — ciclo fechado neuro-simbólico) | **CONFIRMADO** | Alucinação silenciosa OOD **`0/200 = 0,00%`**; acurácia efetiva nas 800 verificáveis **`799/800 = 99,875% ≥ 98%`**; economia de System 2 **`719/800 = 89,875%`** das verificáveis (`719/1000 = 71,9%` de todas) ≥ 65%. |

**Leitura consolidada:** dos 5 portões, **3 estão confirmados** (P3, P4, P5), **1 está confirmado na rodada histórica `run_03` porém refutado na rodada nova `run_04`** (P2) e **1 está parcial em 2/4** (P1, com avanço real em relação ao 1/4 da `run_08`: `C9` foi fechado). O repositório fecha a madrugada com **65/65 testes verdes**, **209/209 arquivos de resultados anteriores inalterados por SHA-256** e nenhum arquivo de rodadas antigas modificado.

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

## 7. Auditoria Transversal

### 7.1 Integridade dos resultados anteriores

- Snapshot externo criado em `C:\Users\samue\AppData\Local\Temp\opencode\exp011_prev_results_sha.json` cobrindo **209 arquivos** de resultados até `EXP-002 run_08`, `EXP-002b run_03` e `EXP-002c run_03`.
- Verificação final por SHA-256 (comparação hexadecimal case-insensitive): **`209/209` idênticos, `0` alterados, `0` ausentes**.
- Rodadas novas (`run_09`, `run_04`, `run_04`, `EXP-003 run_01`, `EXP-004 run_01`) foram gravadas em diretórios próprios e nunca sobrescreveram artefatos antigos.

### 7.2 Suíte de testes

A suíte completa totaliza **65 testes em 12 arquivos**, todos verdes:

| Grupo | Arquivos de teste | Aprovados |
| --- | --- | ---: |
| `EXP-001` | `src/test_exp001.py` | `9` |
| `EXP-002` | `src/test_exp002.py` | `32` |
| `EXP-002b` | `src/test_exp002b*.py` (4 arquivos) | `6` |
| `EXP-002c` | `src/test_exp002c*.py` (4 arquivos) | `11` |
| `EXP-003` | `src/test_exp003.py` | `4` |
| `EXP-004` | `src/test_exp004.py` | `3` |
| **Total** | **12 arquivos** | **`65/65`** |

- **Nota operacional honesta:** cada experimento tem seu próprio layout `src/` e os testes assumem o diretório do experimento como raiz de importação (por exemplo, `from src.exp001_bridge import ...` ou imports relativos `from .layers_loop import ...`). Por isso a execução canônica é feita **por diretório de experimento** (`python -m pytest src/test_*.py -q` dentro de cada `experimentos/EXP-*`). Uma invocação única de `pytest` na raiz do repositório falha na coleta por `ModuleNotFoundError` (conflito de pacotes `src` entre experimentos); isso é uma limitação de infraestrutura de testes registrada, não uma falha de código dos experimentos.

### 7.3 Auditoria de zero-multiplicação (`MUL=0`)

- `EXP-002 run_09`: `MUL=0` em `192/192` treinos; readout CSD-2 com ≤ 1 ADD/SUB por coordenada.
- `EXP-002b run_04`: `MUL=0` em `81/81` execuções hiperbólicas.
- `EXP-002c run_04`: fonte sem `*`/`mul` na região de inferência; assembly `kernel_axia_q16_v4.s` (26.245 linhas) com zero instruções de multiplicação (`mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*`); validação numérica bit-exata contra referência Q16 e `<1e-3` contra PyTorch.
- A DLL v4 valida e alimenta as Fases 4 e 5 (`model_params_v4.npz`).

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
- **P3:** o ganho do kernel é real em batch=1/64 e multi-thread até 4T, mas 8T regride (`15,41M < 21,49M q/s`) e a busca ponta-a-ponta em Python/NumPy faz o pipeline Axia ser mais lento que Euc no Regime D (`0,1125` vs `0,0693 ms` p50).
- **P4:** ganho de leitura modesto (`1,31–1,35×`); leitura fria de bloco de 256 KB é mais lenta por byte que slot 4 KB (`0,23–0,29 ms` vs `6,9 µs`); turnos e agulhas são gerados sinteticamente.
- **P5:** tarefas controladas/semi-sintéticas, MLP por grafo/patch, 1 erro rápido em DAG (ainda `99,875% ≥98%`), 14 sandboxes de patch a `~38,7 ms` cada; validação em fluxo aberto de LLM e em workload real de memória conversacional ainda pendente.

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
- `docs/relatorio_auditoria_completa_axia.md` — este dossiê.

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
| *(este commit)* | `docs(milestone): consolidacao dos 5 portoes matematicos e arquiteturais da Axia` |

### 8.3 Próximos passos recomendados (priorizados)

1. **Portão 1 (A9/D9):** fechar A9 com leitura radial por profundidade + rebalanceamento de `λ_anc`/`λ_rad_anc`; atacar D9 com seletividade calibrada (a AUROC UltraHard está saturada em 1,0 e a redução a 80% precisa subir de `~42%` para `≥45%` com queda de erro base em modelo mais calibrado).
2. **Portão 2:** recuperar `>35×` reduzindo o orçamento de bits/biases/expoentes do readout anisotrópico e fechar o gap zero-shot nas ASTs (onde Static/Euc ainda dominam); manter `MUL=0`.
3. **Portão 3:** vetorizar a busca top-10 em C/AVX2 para fechar o Regime D em 2.600 nós (hoje Python/NumPy é o gargalo) e investigar a queda de escala em 8T.
4. **Portão 4:** ampliar caracterização de leitura fria e testar em armazenamento/ workloads reais além do gerador sintético.
5. **Portão 5:** validar `Axia-Seed` em fluxo aberto com LLM ternário local + Nexo/Aria, reduzir custo do sandbox e ampliar o conjunto de calibração do DAG para eliminar o erro rápido residual.

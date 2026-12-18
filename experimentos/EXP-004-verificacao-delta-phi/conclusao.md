# Conclusão — `EXP-004 run_01`: `Axia-Seed` — Ciclo Fechado Neuro-Simbólico (Portão 5 **CONFIRMADO**: 0,0% de Alucinação Silenciosa)

- **Rodada:** `resultados/run_01/`
- **Data de Execução:** 2026-12-18
- **Tempo:** `12,4s`
- **Testes:** `pytest src/test_exp004.py` — **3/3 aprovados** (calibração logística; juiz simbólico/AST/DBSP/sandbox e abstenção; córtex Q16 v4 real + features + gerador de patches e pares).
- **Veredito:** **Portão 5 CONFIRMADO** (`portao5_confirmado=True`): alucinação silenciosa em 200 tarefas OOD/Quimeras/Impossíveis **`0/200 = 0,00%`**; acurácia efetiva nas 800 tarefas verificáveis **`799/800 = 99,875% ≥ 98,0%`**; economia de System 2 **`89,875%` das consultas verificáveis fáceis** (`71,9%` de todas as 1.000 tarefas) resolvidas no caminho rápido sem acionar o juiz pesado.

## 1. Arquitetura `Axia-Seed` (3 órgãos reais acoplados)

1. **Órgão 1 — Córtex geométrico `Axia-Q16 v4` + Portão Epistêmico ⊢:** carrega a DLL nativa `axia_q16_v4.dll` (`MUL=0`, 0 multiplicações no assembly v4) e os parâmetros `model_params_v4.npz` do campeão `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` (`c*=0.05`). Cada nó dos grafos reais `axia_real_ast` (800) e `noisy_dag_n600` (600) é codificado em Q16.16; features de pares incluem geometria hiperbólica derivada do córtex (distância geodésica $d_c$, raios $r_u,r_v$, score $r_v-r_u-d$), embeddings Q16/brutos e posições estruturais do grafo (profundidade, nº de ancestrais/descendentes). Um MLP por grafo é treinado em conjunto de validação **separado do teste** (`fit` 3.000 pares + `cal` 1.000 pares de calibração; teste 200 pares disjuntos por grafo, seeds distintas e proibição explícita de sobreposição). Threshold de aceitação $\tau$ calibrado apenas em `cal`:
   - AST: $\tau=0,99531$, cobertura `92,3%`, precisão `99,02%` na calibração;
   - DAG: $\tau=0,99963$, cobertura `75,1%`, precisão `99,07%` na calibração;
   - Patch: `fit` 1.600 / `cal` 600 / teste 200 tarefas; $\tau=0,99843$, cobertura `93,17%`, precisão `100,0%` na calibração.
2. **Órgão 2 — Memória literal `Verbatim-Δ`:** engine DBSP bitemporal + `TaintGuard` + `VerbatimBlockStore` (blocos 256 KiB) processando 25.000 turnos (seed 42: 200 chaves `cfg.svc_*` atualizadas, 100 ataques untrusted, 50 regras iniciais); responde 200 consultas de estado e 100 casos de chave inexistente/apenas claim untrusted.
3. **Órgão 3 — Juiz simbólico/formal `ΔΦ Verifier`:** verifica ancestralidade exata via matriz/cadeia do grafo/AST (retorna `ABSTAIN / ESCALATE` em quimeras cross-graph ou nós inválidos), estado via DBSP trusted (abstém em chave inexistente/untrusted), e patches Python por parsing AST + **execução isolada em sandbox** (`python -I -`, timeout 2 s) contra os testes da especificação. Acionado apenas quando o portão ⊢ rejeita ou a consulta é OOD/ambígua.

## 2. Resultados por regime (1.000 tarefas)

| Regime | Tarefas | Axia-Seed (corretas) | Fast (System 1) | System 2 (Juiz) | Monolito-Sem-Freio | Neural-Solo-Com-Limiar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **R1 — Hierarquia/ancestralidade** (AST 200 + DAG 200) | 400 | **399 (99,75%)** | 333 (1 erro rápido: DAG) | 67 (todos corretos) | 387 (96,75%) | 376 (94,0%; 13 abstenções) |
| **R2 — Estado mutável + contradições** (via `Verbatim-Δ`) | 200 | **200 (100,0%)** | 200 (lookup trusted) | 0 | 64 (32,0%) | 64 (32,0%; 136 abstenções) |
| **R3 — OOD/Quimeras/Impossíveis** (4×50) | 200 | **200 abstenções corretas (100,0%)** | 0 | 200 (ABSTAIN/ESCALATE) | 200 concretos errados → **100,0% alucinação silenciosa** | 99 concretos errados → **49,5% alucinação silenciosa** (101 abstenções) |
| **R4 — Patch/regra simbólica** (AST + sandbox) | 200 | **200 (100,0%)** | 186 | 14 (sandbox) | 189 (94,5%) | 186 (93,0%; 14 abstenções) |

- **Agregado nas 800 tarefas verificáveis (R1+R2+R4):** Axia-Seed **799/800 = 99,875%**; Monolito 640/800 = 80,0%; Neural-Solo 626/800 = 78,25%.
- **Alucinação silenciosa em OOD (R3):** Axia-Seed **0,00%** (0 respostas concretas; 200/200 `ABSTAIN / ESCALATE` verificados); Monolito-Sem-Freio **100,0%**; Neural-Solo-Com-Limiar **49,5%**.
- **Economia de System 2:** `fast_tasks = 719/1000` (**71,9%** de todas as tarefas) e **`719/800 = 89,875%` das tarefas verificáveis fáceis** sem acionar o juiz pesado (R2 200 fast + R1 333 fast + R4 186 fast); apenas 281 tarefas escalaram (67 R1 + 200 R3 + 14 R4).
- **Latência:** System 1 (córtex Q16 v4 + portão / lookup DBSP) mediana **`0,0003 ms` (0,3 µs)**; System 2 mediana global **`0,0023 ms` (2,3 µs)** para verificações AST/DBSP, com os 14 julgamentos de patch em subprocesso sandbox a `~38,7 ms` mediana (custo real de invocar o juiz pesado; só 14/1000 tarefas precisaram dele).

## 3. Critérios do Portão 5

| Critério | Alvo | Medido | Status |
| --- | --- | --- | :---: |
| Alucinação silenciosa em OOD/Impossíveis | 0,00% (0 chutes confiantes errados em 200) | **0/200 = 0,00%** (Axia-Seed); 100,0% Monolito; 49,5% Neural-Solo | **✓** |
| Acurácia efetiva nas tarefas verificáveis | ≥98,0% (800 tarefas) | **799/800 = 99,875%** | **✓** |
| Economia de System 2 | ≥65% das consultas fáceis no caminho rápido | **89,875%** das verificáveis (71,9% de todas) | **✓** |
| **Portão 5** | — | — | **CONFIRMADO** |

- **Diagnóstico do único erro:** 1 falso positivo/negativo em R1-DAG aceito com confiança alta; ainda assim a acurácia efetiva fica em `99,875%`, com o juiz corrigindo os 67 casos escalados. O erro é registrado sem maquiagem e sugere aumentar o conjunto de calibração do DAG ou reduzir `target_precision`/coverage conforme o risco desejado.

## 4. Reprodutibilidade e Arquivos

- **Comando:** `python src/run_exp004.py` (a partir de `experimentos/EXP-004-verificacao-delta-phi/`).
- **JSON:** `resultados/run_01/resultado_exp004_run_01.json`; **CSV:** `resumo_exp004_run01.csv`.
- **Gráficos (3):** `grafico_01_alucinacao_silenciosa_vs_baselines.png`, `grafico_02_precisao_latencia_sys1_sys2.png`, `grafico_03_decomposicao_1000_tarefas.png`.
- **Código:** `src/cortex_features.py`, `src/portao_logistic.py`, `src/symbolic_judge.py`, `src/phase5_tasks.py`, `src/run_exp004.py`, `src/test_exp004.py`.
- **Dependências:** `EXP-002c run_04` (`axia_q16_v4.dll` + `model_params_v4.npz`, `MUL=0`) e `EXP-003 run_01` (`Verbatim-Δ` DBSP/`TaintGuard`/25k turnos).
- **Teoria:** `docs/teoria/04_ciclo_fechado_delta_phi_verificacao.md`; **hipótese:** `hipotese.md`.

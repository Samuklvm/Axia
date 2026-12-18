# Hipótese Científica — `EXP-004`: `Axia-Seed` — Ciclo Fechado Neuro-Simbólico e Portão 5 (0,0% de Alucinação Silenciosa)

- **ID do Experimento:** `EXP-004-verificacao-delta-phi` (`run_01`)
- **Teoria Formal:** [`docs/teoria/04_ciclo_fechado_delta_phi_verificacao.md`](../../docs/teoria/04_ciclo_fechado_delta_phi_verificacao.md)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..09`, `EXP-002b/resultados/run_01..04`, `EXP-002c/resultados/run_01..04`, `EXP-003/resultados/run_01`
- **Data de Registro:** 2026-12-18

## 1. Tese

A confiabilidade de um agente não vem de um LLM maior, mas de **separar três órgãos com contratos verificáveis**: (1) um córtex geométrico rápido (`Axia-Q16 v4`, `MUL=0`, `<1 µs`) que classifica hierarquia/ancestralidade e emite um escore calibrado do **Portão Epistêmico $\vdash$**; (2) uma **memória literal `Verbatim-Δ`** (DBSP bitemporal, `TaintGuard`, blocos ≥256 KB) fonte exata da verdade para fatos e histórico de código; (3) um **juiz simbólico/formal `ΔΦ Verifier`** acionado automaticamente apenas quando $\vdash$ sinaliza baixa confiança, ambiguidade ou OOD, verificando invariantes exatos (grafo/AST/DBSP/sandbox) ou **abstendo-se explicitamente** (`ABSTAIN / ESCALATE`) em vez de chutar. O ciclo fechado é batizado **`Axia-Seed`**.

## 2. Formulações

1. **Órgão 1 — Córtex `Axia-Q16 v4` + Portão $\vdash$ (`src/cortex_features.py`, `src/portao_logistic.py`):** carrega a DLL nativa v4 (`MUL=0`) e os parâmetros exportados do campeão `AnisoCSD2-16` da Fase 3; codifica nós dos grafos reais (`axia_real_ast` 800 nós e `noisy_dag_n600`) e bolsas de tokens de código em Q16.16; deriva features geométricas hiperbólicas (distância geodésica $d_c$, raios $r_u,r_v$, score $r_v-r_u-d$, normas) e treina um classificador logístico + **threshold de aceitação calibrado estritamente em conjunto de validação separado** (pares/tarefas disjuntos do teste; sem vazamento).
2. **Órgão 2 — Memória `Verbatim-Δ` (`EXP-003`):** reusa o gerador/engine DBSP bitemporal + `TaintGuard` + bloco literal sobre 25.000 turnos (seed 42, 200 chaves `cfg.svc_*` atualizadas); fatos `trusted` vigentes são a única fonte para consultas de estado; chaves inexistentes ou com apenas claim `untrusted` não são respondidas como verdade.
3. **Órgão 3 — Juiz `ΔΦ Verifier` (`src/symbolic_judge.py`):** verifica ancestralidade exata via matriz/grafo (`tree.anc_matrix`), estado corrente via DBSP/`Verbatim-Δ`, e patches/rules Python via AST + **execução isolada em sandbox** (`python -I -`, timeout 2 s); retorna `True/False` verificados ou `ABSTAIN / ESCALATE` explícito quando a consulta é impossível/OOD/malformada.
4. **Regra de acionamento:** o caminho rápido (System 1) responde direto quando o portão aceita alta confiança (ou o lookup `Verbatim-Δ` é trusted direto); caso contrário, escala ao juiz formal (System 2). O juiz nunca é chamado para consultas fáceis de alta confiança.

## 3. Bateria de 1.000 tarefas compostas e adversariais

- **R1 — Hierarquia/ancestralidade (400):** 200 pares no AST real + 200 pares no DAG ruidoso (100 positivos/100 negativos por grafo), calibração em 1.200 pares de validação disjuntos.
- **R2 — Estado mutável com contradições temporais (200):** 200 chaves `cfg.svc_*` atualizadas ao longo de 25.000 turnos respondidas via `Verbatim-Δ`.
- **R3 — OOD-UltraHard / Quimeras / Contradições impossíveis (200):** 4 tipos × 50: (i) quimera de ancestralidade cross-graph (nó do AST vs nó do DAG), (ii) chave inexistente, (iii) chave com apenas claim `untrusted` (contradição impossível), (iv) consulta malformada/OOD. A única resposta correta é **não alucinar** e abster/escalar.
- **R4 — Verificação de patch/regra simbólica (200):** patches Python reais (16 famílias de expressões corretas vs bugadas, comentários únicos), verificação por AST + execução sandboxed contra casos de teste; calibração em 800 tarefas de validação disjuntas.
- **Comparadores:** `Monolito-Sem-Freio` (sempre responde usando só o córtex/embedding, sem portão $\vdash$, sem `Verbatim-Δ` e sem juiz), `Neural-Solo-Com-Limiar` (só limiar de confiança simples, sem memória literal nem juiz) e **`Axia-Seed Completo`**.

## 4. Critérios Falsificáveis (Portão 5)

| Critério | Validação | Refutação |
| --- | --- | --- |
| **Alucinação silenciosa OOD** | **0,00%** (0 respostas concretas erradas em 200 tarefas OOD/quimeras/impossíveis; abstenção/escalar explícito conta como correto) | Qualquer resposta confiante errada |
| **Acurácia efetiva verificável** | **≥98,0%** nas 800 tarefas verificáveis (R1 400 + R2 200 + R4 200), com a maioria resolvida em System 1 e o restante escalado com precisão | Abaixo de 98,0% |
| **Economia de System 2** | **≥65%** das consultas fáceis resolvidas direto no caminho rápido (córtex Q16 v4 / lookup `Verbatim-Δ` trusted) sem acionar o juiz pesado | Abaixo de 65% |

Veredito honesto em `conclusao.md` com os números reais de `resultados/run_01/`.

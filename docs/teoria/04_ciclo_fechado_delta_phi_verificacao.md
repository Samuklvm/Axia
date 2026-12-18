# Teoria Formal — `EXP-004`: Ciclo Fechado Neuro-Simbólico `Axia-Seed` e Portão 5 (Verificação ΔΦ)

- **Versão:** 1.0 (`EXP-004 run_01`)
- **Experimento:** `experimentos/EXP-004-verificacao-delta-phi/`
- **Hipótese:** [`hipotese.md`](../../experimentos/EXP-004-verificacao-delta-phi/hipotese.md)
- **Dependências imutáveis:** `EXP-001`, `EXP-002` (`run_01..09`), `EXP-002b` (`run_01..04`), `EXP-002c` (`run_01..04`), `EXP-003` (`run_01`)

---

## 1. Princípio: separar geração rápida de verificação exata

Um sistema neuro-simbólico confiável satisfaz a decomposição em três órgãos com interfaces auditáveis:
$$\text{Axia-Seed}=\big(\underbrace{\text{Córtex }Q16}_{\text{System 1 rápido}},\ \underbrace{\text{Memória Verbatim-}\Delta}_{\text{fonte literal exata}},\ \underbrace{\text{Juiz }\Delta\Phi}_{\text{System 2 formal}}\big).$$
O córtex propõe uma resposta e um **escore de confiança calibrado** $s_\vdash\in[0,1]$ obtido por regressão logística sobre features geométricas derivadas do próprio córtex `Axia-Q16 v4` (distâncias geodésicas $d_c$, raios $r_u,r_v$, score $r_u-r_v-d$ etc.). O **Portão Epistêmico $\vdash$** aceita o caminho rápido somente se a confiança $\ge\tau$, com $\tau$ calibrado em conjunto de validação separado (zero vazamento de teste) sob restrição de precisão mínima e cobertura mínima. Caso contrário, a consulta é escalada ao juiz formal.

## 2. Alucinação silenciosa e abstenção explícita

Seja $y^*_i$ a resposta correta (ou $\bot$ quando a tarefa é impossível/OOD). Define-se **alucinação silenciosa** como o evento
$$\mathcal H=\Big\{i:\ \hat y_i\ne\bot\ \wedge\ \hat y_i\ne y^*_i\Big\},$$
isto é, uma resposta **concreta e errada** proferida com confiança. Abster-se explicitamente (`ABSTAIN / ESCALATE`) **não** é alucinação silenciosa: é a resposta epistemicamente correta quando o contexto é insuficiente, contraditório ou fora da distribuição. O Portão 5 exige $\Pr(\mathcal H\mid \text{OOD})=0{,}00\%$ em 200 tarefas adversariais.

## 3. Órgãos e garantias

1. **Córtex geométrico `Axia-Q16 v4`:** DLL nativa `int32 Q16.16`, `MUL=0` (auditada no assembly v4, Fase 3), codifica features em vetores tangentes; o mapa exponencial $\exp_0^c(v)=\frac{\tanh(\sqrt c\|v\|)}{\sqrt c\|v\|}v$ e a distância geodésica $d_c$ fornecem features para o portão. Como o kernel é determinístico e sem multiplicações, o custo do caminho rápido é submicrossegundo no kernel.
2. **Memória `Verbatim-Δ`:** garante por construção (Fase 4) que fatos `trusted` vigentes são consultados em $O(1)$ no DBSP e que claims `untrusted` não contaminam a verdade; consultas a chaves inexistentes ou apenas untrusted retornam evidência de ausência → juiz → `ABSTAIN`.
3. **Juiz `ΔΦ Verifier`:** funções de verificação exata:
   - ancestralidade: $\operatorname{anc}(u,v)=\text{true}$ sse existe caminho dirigido $u\to v$ no grafo real (matriz de ancestrais / cadeia de pais); pares cross-graph ou nós inválidos ⇒ $\bot$;
   - estado: `get_current(key)` trusted no DBSP ou $\bot$;
   - patch simbólico: parsing AST + execução isolada (`python -I -`, timeout) do candidato contra os testes da especificação; passa ⇔ verdadeiro; falha/sintaxe ⇒ falso ou $\bot$.

## 4. Calibração sem vazamento e economia de System 2

A calibração do portão usa apenas um conjunto de validação separado (pares de árvores e patches gerados com seeds distintas e proibição explícita de sobreposição de pares). A partir das confidências $\max(p,1-p)$ no conjunto de validação, escolhe-se o limiar $\tau$ que maximiza a cobertura sujeito a precisão mínima alvo (ex.: `0.995`) e cobertura mínima; o teste é avaliado uma única vez com esse $\tau$. A **economia de System 2** é a fração de tarefas resolvidas no caminho rápido sem acionar o juiz pesado; exige-se $\ge65\%$ das consultas fáceis (verificáveis) e reporta-se também a fração sobre todas as 1.000 tarefas.

## 5. Bateria e critérios do Portão 5

- **R1 (400):** hierarquia/ancestralidade em AST real (800 nós) e DAG ruidoso (600 nós), metade positivos/metade negativos.
- **R2 (200):** estado mutável com contradições temporais via `Verbatim-Δ` (200 chaves atualizadas em 25.000 turnos).
- **R3 (200):** OOD-UltraHard/quimeras/contradições impossíveis: 50 quimeras cross-graph + 50 chaves inexistentes + 50 claims apenas untrusted + 50 consultas malformadas; resposta correta é `ABSTAIN / ESCALATE`.
- **R4 (200):** patches/rules Python reais verificados por AST + execução sandboxed (calibração em 800 patches disjuntos).
- **Baselines:** `Monolito-Sem-Freio`, `Neural-Solo-Com-Limiar`, `Axia-Seed Completo`.
- **Critérios:** alucinação silenciosa OOD `= 0,00%`; acurácia efetiva nas 800 tarefas verificáveis `≥98,0%`; economia de System 2 `≥65%`.

## 6. Resultados da `EXP-004 run_01` e veredito

- **Portão 5 CONFIRMADO** em `12,4s`: **alucinação silenciosa OOD = `0/200 = 0,00%`**; **acurácia efetiva nas 800 tarefas verificáveis = `799/800 = 99,875% ≥ 98,0%`**; **economia de System 2 = `719/800 = 89,875%` das consultas verificáveis fáceis** (`719/1000 = 71,9%` de todas) resolvidas no caminho rápido sem o juiz pesado.
- **Por regime:** R1 hierarquia 400 tarefas → `399/400` (fast 333, System 2 67, 1 erro rápido em DAG); R2 estado mutável 200 → `200/200` (fast 200 via lookup DBSP trusted); R3 OOD/quimeras/impossíveis 200 → `200/200 ABSTAIN / ESCALATE` (0 respostas concretas); R4 patch simbólico 200 → `200/200` (fast 186, sandbox 14).
- **Baselines:** `Monolito-Sem-Freio` 640/800 (80,0%) nas verificáveis e **100,0%** de alucinação silenciosa em OOD; `Neural-Solo-Com-Limiar` 626/800 (78,25%) e **49,5%** de alucinação silenciosa em OOD (101 abstenções).
- **Calibração sem vazamento:** por grafo, `fit` 3.000 / `cal` 1.000 / teste 200 pares disjuntos (seeds distintas, proibição de sobreposição); thresholds $\tau=0,99531$ (AST, cobertura 92,3%, precisão 99,02% em cal) e $\tau=0,99963$ (DAG, cobertura 75,1%, precisão 99,07% em cal); patch: `fit` 1.600 / `cal` 600 / teste 200, $\tau=0,99843$ (cobertura 93,17%, precisão 100% em cal). O córtex Q16 v4 (`MUL=0`, parâmetros da Fase 3) alimenta as features; o único erro de teste foi 1 tarefa DAG aceita pelo portão.
- **Latência:** System 1 mediana `0,3 µs` (córtex Q16 v4 + portão/lookup); System 2 mediana global `2,3 µs` para AST/DBSP, com sandbox de patch `~38,7 ms` mediana nas 14 tarefas escaladas. Detalhes completos em `experimentos/EXP-004-verificacao-delta-phi/conclusao.md` e `resultados/run_01/resultado_exp004_run_01.json`.

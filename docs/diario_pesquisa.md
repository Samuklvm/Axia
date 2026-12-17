# Diário de Pesquisa — Projeto Axia

> **Regra de Imutabilidade:** Este documento é um log cronológico *append-only*. Entradas anteriores jamais devem ser apagadas ou reescritas para esconder hipóteses refutadas ou erros experimentais. Correções posteriores devem ser registradas em novas sessões referenciando a sessão anterior.

---

## 2026-12-17 | Sessão #0 — Fundação do Laboratório Científico

- **Contexto:** Inicialização do repositório `Samuklvm/Axia` como ambiente de pesquisa fundamental para o Cálculo $\Delta\Phi$ e a linguagem **Axia** (`.ax`).
- **Decisões Arquiteturais:**
  1. Separação estrita entre teoria formal (`docs/teoria/`), invariantes empíricos (`docs/constantes_invariantes.md`), design futuro da linguagem (`docs/linguagem/`) e experimentos isolados e numerados (`experimentos/EXP-XXX-nome/`).
  2. Regra de *Zero Perda de Histórico*: resultados imutáveis versionados por rodada (`resultados/run_01/`, `run_02/`, ...).
  3. Regra de *Reprodutibilidade Total*: metadados obrigatórios (`git_commit`, `timestamp`, `seeds`, `hardware`, `versoes_bibliotecas`, `hiperparametros`, `tempo_execucao_segundos`) gravados automaticamente no `.json` de cada experimento.
  4. Ambiente computacional detectado na infraestrutura atual: CPU Intel Xeon 4 núcleos @ 2.30 GHz, 15 GB RAM, sem GPU CUDA, Python 3.12.16. Planejamento de execução do `EXP-001` deverá respeitar gestão de orçamento computacional em CPU sem comprometer o rigor estatístico (3 seeds fixas `[42, 137, 2026]`).
- **Próximo Passo:** Formalizar matematicamente a camada **Tropical-Ternária Bipolar Hiperbólica ($\mathbb{T}_3\text{-}\mathbb{H}^n$)** em `docs/teoria/01_camada_tropical_ternaria_hiperbolica.md`, especificar a hipótese falsificável do `EXP-001`, implementar os 5 competidores com testes unitários automatizados e executar a `run_01`.

---

## 2026-12-17 | Sessão #1 — Execução da `run_01` do `EXP-001`

- **Correções de estabilidade:** blindagem do operador `SoftTropicalMaxFn` contra underflow de `exp(-M/tau)` em neurônios com suporte vazio ($S_i^\pm = \emptyset$) e deslocamentos positivos grandes, com novo teste de regressão `NaN`-free e igualdade soft/hard. Suíte `pytest src/test_exp001.py`: **6/6 aprovados**.
- **Orquestração:** criados `src/run_experiment.py`, `src/parallel_worker.py` e `src/plot_results.py`, com metadados obrigatórios, CSV/JSON brutos, política de orçamento CPU e geração dos 4 gráficos.
- **Execução:** `resultados/run_01/` — política de orçamento aplicada (`1985.2s` estimados > `1200s`): varredura completa de $c$ em $d \in \{4,8,16\}$ (936 execuções) + $d \in \{32,64\}$ nos melhores $c^*$ por modelo/árvore (120 execuções) = **1.056 execuções**, `0` `NaN`/`Inf`.
- **Resultados:** Critério 1 **refutado** (melhor ternário `Hyp-T3-Lin d=16`: mAP `0.5393` vs. `Euc-FP32 d=64` `0.8654`, apesar de `1,15%` dos bits e `MUL=0`); Critério 2 **refutado** (CV de $\chi^*$ entre `26,5%` e `69,7%`, todos $\ge 15\%$). Ver `experimentos/EXP-001-tropical-ternario-hiperbolico/conclusao.md`.
- **Lição:** compressão ternária sem multiplicações foi atingida, mas a restrição de escala/quantização degrada a preservação métrica em baixa dimensão; $\chi^*$ não se mostrou invariante sob a grade testada.

---

## 2026-12-17 | Sessão #2 — `run_02` do `EXP-001`: bit-shift diádico e auditoria de $\tilde{r}^*$

- **Auditoria retroativa (`run_01`, sem retreinar):** `resultados/run_02/auditoria_r_tilde_run01.json`. $\tilde{r}^*=\sqrt{c^*}\,r_{\text{med}}$ reduz o CV de `Hyp-FP32` de `26,51%` para `7,19%` ($d\le16$, todas) e `2,46%` (todas $d$, balanceadas), mas `Hyp-T3-Lin` e `Hyp-T3-Trop` permanecem com CV `~24–52%`. $\sqrt{c^*}R_{\text{hyp}}$ é ainda menos estável (`27–137%`). A hipótese de que o fator $\ln(b)$ explicava toda a instabilidade foi **parcialmente refutada**.
- **Novos modelos (`src/layers.py`):** `Hyp-T3-Shift` (escala diádica $2^{k_i}$ aprendível por neurônio, STE monotônico sem zona morta, `MUL=0`, $m$ shifts/camada), `Hyp-T3-Shift-RMS` (normalização RMS por potência de 2 antes de $\exp_0^c$) e `Hyp-T3-MaxBlock` (max-pooling em 2 blocos ternários). Testes `pytest`: **9/9 aprovados**.
- **Execução `run_02`:** 936 novas execuções (`864` estágio 1 + `72` estágio 2, `0 NaN`) + 432 baselines de `run_01` reutilizados; política de orçamento aplicada (`2359,1s` projetados > `1200s`; total `1084,7s`). `run_01` verificada intacta por SHA-256. 4 gráficos e `conclusao_run02.md` gerados.
- **Critério 1 (original, $d\le16$):** **refutado** — melhor `Hyp-T3-Shift d=16` mAP `0.7984` vs. `0.8654` de `Euc-FP32 d=64` (`1,23%` dos bits, `MUL=0`).
- **Critério 1b (Pareto puro):** **confirmado via mAP** — `Hyp-T3-Shift d=32`: mAP `0.8864` ≥ `0.8654`, `0.7066 KB` (`2,88%` dos bits), `MUL=0`. Ressalva: distorção `0.4909` e AUC `0.9858` ainda piores que a referência (`0.1485`, `0.9997`).
- **Critério 2b (CV($\tilde{r}^*$) < 15%):** **misto** — confirmado para `Hyp-FP32` (`2,99–7,19%`) e `Hyp-T3-MaxBlock` (`10,75–12,15%`, porém mAP ≤ 0,28); refutado para `Hyp-T3-Shift` (`26,6–34,6%`) e `Hyp-T3-Shift-RMS` (`38,2–51,5%`).
- **Diagnóstico:** bit-shift diádico resolve o colapso de escala do `Hyp-T3-Lin` e entrega o primeiro ponto ternário `MUL=0` com `<5%` dos bits acima da referência em mAP; RMS colapsa e MaxBlock piora o operador tropical. Próximo foco: calibrar distorção geométrica do `Hyp-T3-Shift` sem multiplicações.

---

## 2026-12-17 | Sessão #3 — `EXP-002` `run_01`: Atrator Hiperbólico Ternário em Laço (`Hyp-T3-Loop`)

- **Teoria e protocolo:** formalização em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md` e hipótese pré-registrada em `experimentos/EXP-002-atrator-hiperbolico-laco/hipotese.md`. Núcleo `Hyp-T3-Shift` único compartilhado iterado $R$ vezes com $u_t=\Phi_{\text{core}}(h_{t-1})+h_0$, $h_t=h_{t-1}+2^{-2}(\operatorname{clip}(u_t,-4,4)-h_{t-1})$, projeção de entrada ternária, `MUL=0` estrito, parada adaptativa por $\delta_t$ em norma $L_1$ e invariância zero-delta.
- **Implementação e determinismo:** `src/layers_loop.py`, `src/train_exp002.py`, `src/run_experiment_exp002.py`, `src/plot_results_exp002.py` e `src/test_exp002.py`; utilitários da `EXP-001` importados via `src/exp001_bridge.py` sem alterar a `EXP-001`. CPU determinística (1 thread BLAS por worker, `torch.use_deterministic_algorithms(True)`, seeds `[42, 137, 2026]`) após diagnóstico de que a quantização ternária com STE amplifica diferenças de redução em FP. `pytest src/test_exp002.py`: **5/5 aprovados** (6 smoke tests obrigatórios, incluindo `0 NaN` até $R=32$, $\|h_{32}\|_\infty\le\Lambda$, `MUL=0`, bits idênticos `Static` vs. `Loop-R8`, gradiente não-nulo em pesos `0` e zero-delta com `0` ops).
- **Execução:** `resultados/run_01/` — **408** treinos (288 laços + 96 `Hyp-T3-Shift-Static` + 12 `Euc-FP32-Loop-R4` + 12 `Euc-FP32-Static`) + **24** pós-treinos do `Hyp-T3-Loop-R8` selecionado em $c^*_J$, com `0 NaN` e `0` campos não-finitos; tempo total `768.4s` (~12,8 min) em 8 workers, dentro do orçamento de `1200s`. `EXP-001` (`run_01` e `run_02`) verificada intacta por `git status` e SHA-256 antes/depois. O `Euc-FP32-Static d=64` retreinado reproduziu exatamente a referência histórica (`mAP=0.8654`, `dist=0.1485`).
- **Resultados principais:** `Hyp-T3-Loop-R8 d=32` atinge o melhor mAP do experimento (`0.9690 ± 0.0299`), superando `Hyp-T3-Shift-Static d=32` (`0.8897 ± 0.0576`) e `Euc-FP32-Static d=64` (`0.8654 ± 0.0719`) com iso-memória exata (`0.7066 KB`, `2.88%` dos bits) e `MUL=0`; porém a distorção piora (`0.3730` vs. `0.2469` do estático e `0.1485` do FP32) e o MAE de LCA é `1.357` (vs. `1.048` e `0.631`). Em $d=16$ os laços ficam abaixo do estático em mAP (`0.6330–0.7921` vs. `0.8027`) e têm alta variância por seed/árvore.
- **Critério A (profundidade sem RAM extra + fim da distorção): REFUTADO** — nenhum laço em $d\in\{16,32\}$ (`1.23%`/`2.88%` dos bits, `MUL=0`) combina superar o estático em mAP com reduzir distorção em $\ge35\%$ ou atingir distorção $\le0.22$ com mAP $\ge0.8654$; `0/4` árvores passam em todos os casos. Melhor redução isolada: `bal_b4_L5 d=32 Loop-R8` (`22.1%`, distorção `0.2846`, mAP `0.9954`).
- **Critério B (extrapolação $R=8\to32$): REFUTADO** — limite de norma confirmado em 24/24 (`max||h_32||_inf = 3.9988 <= 4`), $\hat\lambda$ médio `-0.0478 ± 0.0365` (faixa `[-0.1377, +0.0092]`, negativo em 23/24; 12/12 em $d=32$), mas queda média de mAP `0.1256 ± 0.1927` (máx. `0.7750`), com saturação em `irregular_n600 d=32` (norma ~`3.999`, queda `0.0875–0.2097`) e degradação em $d=16$. Regime estável parcial: 3 árvores balanceadas em $d=32$ têm queda média `0.0013 ± 0.0033`, $\hat\lambda$ negativo em 9/9 e norma $\le2.791$.
- **Critério C (economia por $\Delta$): REFUTADO** — nenhum $\varepsilon\in\{0.01,0.03,0.05,0.10\}$ atinge economia média $\ge30\%$ com perda de mAP $\le0.015$; o melhor é $\varepsilon=0.10$ com `6.330` passos médios (`20.88%` de economia), queda média de mAP `0.0117 ± 0.0146` (máx. `0.0410`) e 5/24 execuções individuais aprovadas. Spearman médio fraco (`0.072–0.161` em $\varepsilon\ge0.03$). A invariância zero-delta foi **confirmada em 24/24** (`0` passos, `0` ops de núcleo, saída idêntica ao cache).
- **Invariantes:** $\tilde{r}^*=\sqrt{c^*}\,r_{\text{med}}$ permanece `em_teste` — sob a perda com saturação suave, `Hyp-T3-Shift-Static d=16` tem CV `3.15%` (`2.35%` balanceadas), `Static d=32` tem `15.16%` (`1.65%` balanceadas; `irregular_n600` puxa para `0.636`) e os laços têm CV `13.80%–28.05%` (todas) / `6.07%–29.72%` (balanceadas). Faixa de $\hat\lambda$ registrada em `docs/constantes_invariantes.md`.
- **Lição:** profundidade em laço sem custo de memória aumenta mAP em $d=32$, mas não resolve a distorção geodésica e introduz instabilidade por seed/saturação; o limite de norma é robusto, a estabilidade funcional em 4× não é universal; a parada por $\delta_t$ com os limiares testados é conservadora demais e não se correlaciona de forma útil com a profundidade do nó. Próximo foco: regularização geométrica explícita por passo, contração/amortecimento aprendível sem multiplicações e recalibração dos limiares de parada, em nova rodada sem tocar a `run_01`.

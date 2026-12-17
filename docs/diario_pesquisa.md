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

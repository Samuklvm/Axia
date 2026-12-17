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

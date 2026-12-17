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

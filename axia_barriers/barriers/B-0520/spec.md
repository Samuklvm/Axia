# B-0520 — Parede de Crescimento de Parâmetros em Redes Dinâmicas

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Parede de Crescimento de Parâmetros em Redes Dinâmicas

### Natureza da afirmação

Redes dinamicas crescem P0+T*dP parametros por tarefa, estourando orcamento de memoria; o mecanismo Axia poda/consolida crescimento por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p0 | parametros iniciais | p0 > 0 | params | 1000000 |
| tarefas | tarefas sequenciais | tarefas >= 1 inteiro | tarefas | 10 |
| dP | crescimento por tarefa | dP > 0 | params | 100000 |
| orcamento | orcamento de memoria | orcamento > 0 | params | 2000000 |
| consolidacao | reducao Axia do crescimento | 2 <= consolidacao <= 10 inteiro | fator | 4 |

### Equações e modelo

\[ p_total = p0 + tarefas * dP \]

\[ overflow = (p0 + tarefas * dP) / orcamento \]

\[ p_axia = p0 + tarefas * dP / consolidacao \]

### Hipóteses

- **H1:** As variáveis e saídas pertencem aos domínios declarados na tabela.
- **H2:** A aritmética é exata em Q para a derivação simbólica e avaliada em precisão arbitrária (≥100 dígitos) no nível numérico.
- **H3:** O programa Axia reproduz o modelo com aritmética f64 determinística e asserções de faixa.

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, formalização, domínios, hipóteses e mecanismo |
| L2 | `verify_symbolic.py` | Derivação simbólica SymPy + provas SMT Z3 |
| L3 | `verify_numeric.py` | mpmath ≥100 dps, `mpmath.iv` e dupla via (mpmath vs Fraction exata) |
| L4 | `verify_adversarial.py` | ≥1.000 casos aleatórios/fronteira com seed fixa contra invariantes |
| L5 | `verify_axia.py` | Programa Axia real compilado pelo compilador nativo e executado com asserções |
| L6 | `benchmark_axia.py` | Tipo A determinístico: bits f64 reais vs referência mpmath de 100 dígitos, 3 execuções idênticas |
| L7 | `verify_regression.py` | Ledger `--check`, autocompilação determinística, suíte CI, paridade PT/EN, barreiras anteriores |

## Mecanismo

O programa Axia calcula 2.000.000 parametros (10 tarefas x 100k + 1M), exatamente 100% do orcamento; com 11 tarefas estoura. O mecanismo Axia consolida 4x o crescimento: 1.250.000 parametros (62.5% do orcamento, ganho 1.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

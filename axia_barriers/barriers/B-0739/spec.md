# B-0739 — Minimização de Runs de BWT, Macro Schemes e Dicionário Estático Ótimo

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Minimização de Runs de BWT, Macro Schemes e Dicionário Estático Ótimo

### Natureza da afirmação

O numero de runs de BWT e tamanho/run_medio; o transform run-aware Axia multiplica o run medio por fator (runs_axia = runs_base/fator).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| tamanho | tamanho do texto BWT | tamanho >= 1 inteiro | bytes | 1000000 |
| run_medio | comprimento medio de run base | run_medio >= 1 inteiro | bytes | 4 |
| fator | ampliacao Axia do run medio | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ runs_base = tamanho / run_medio \]

\[ runs_axia = tamanho / (run_medio * fator) \]

\[ indice_base = tamanho / run_medio \]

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

O programa Axia calcula 250000 runs com 1M de bytes e run medio 4 (indice 250000). O transform Axia 4x reduz para 62500 runs e indice 62500 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

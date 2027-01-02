# B-0543 — Falha de Generalização de Comprimento (Length Extrapolation Failure)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Falha de Generalização de Comprimento (Length Extrapolation Failure)

### Natureza da afirmação

Erro cresce com o fator de extrapolacao L_teste/L_treino: erro_base = base*max(1, Ltest/Ltrain); o mecanismo Axia divide o excesso por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| l_train | comprimento de treino | l_train > 0 | tokens | 2048 |
| l_test | comprimento de teste | l_test > 0 | tokens | 8192 |
| base | erro base | base > 0 | un | 1 |
| fator | reducao Axia do excesso | 2 <= fator <= 16 inteiro | divisor | 4 |

### Equações e modelo

\[ extrap = max(1, l_test / l_train) \]

\[ erro_base = base * max(1, l_test / l_train) \]

\[ erro_axia = base * (1 + (max(1, l_test / l_train) - 1) / fator) \]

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

O programa Axia calcula extrapolacao 4x e erro 4.0 (base 1.0). O mecanismo Axia com RoPE escalonado divide o excesso por 4: erro 1.75 (ganho 2.286x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

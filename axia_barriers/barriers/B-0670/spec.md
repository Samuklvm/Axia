# B-0670 — Quebra de Coerência em Cadeias Longas de Planejamento (Error Snowballing)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Quebra de Coerência em Cadeias Longas de Planejamento (Error Snowballing)

### Natureza da afirmação

Erro por passo cresce com o indice do passo: deriva = p*H*(H+1)/2; o mecanismo Axia divide p por fator e reduz a deriva normalizada.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p | erro base por passo | p > 0 | erro/passo | 0.01 |
| horizonte | comprimento do plano | horizonte >= 2 inteiro | passos | 20 |
| fator | reducao Axia do erro | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ deriva_base = p * horizonte * (horizonte + 1) / 2 \]

\[ deriva_axia = p * horizonte * (horizonte + 1) / (2 * fator) \]

\[ normalizada_base = (p * horizonte * (horizonte + 1) / 2) / (1 + p * horizonte * (horizonte + 1) / 2) \]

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

O programa Axia calcula deriva 2.1 e normalizada 0.677 com p=0.01 e horizonte 20. O mecanismo Axia reduz p por 4: normalizada 0.344 (ganho 1.967x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

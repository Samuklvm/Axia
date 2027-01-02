# B-0628 — Viés de Simplicidade Extrema e Fenômeno de Dying ReLU

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Viés de Simplicidade Extrema e Fenômeno de Dying ReLU

### Natureza da afirmação

Unidades ReLU mortas deixam de contribuir: a fracao ativa e 1-dead/100; a inicializacao/leaky Axia reduz a fracao morta por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| dead | unidades mortas base (%) | 0 < dead < 100 | percentual | 40 |
| reducao | reducao Axia das mortas | 2 <= reducao <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ morta_base = dead / 100 \]

\[ morta_axia = dead / 100 / reducao \]

\[ ativa_base = 1 - dead / 100 \]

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

O programa Axia calcula 40% de unidades mortas e 60% ativas. A inicializacao Axia divide as mortas por 4: 10% mortas e 90% ativas (ganho 1.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

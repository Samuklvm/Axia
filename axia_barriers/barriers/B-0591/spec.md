# B-0591 — Outliers de Ativação e Fenômeno de Ativações Massivas em LLMs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Outliers de Ativação e Fenômeno de Ativações Massivas em LLMs

### Natureza da afirmação

Ativacoes massivas crescem com a dimensao: magnitude = alpha*d e excedem o range fixo R em alpha*d/R; separar outliers pelo mecanismo Axia reduz a magnitude por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| alpha | coeficiente de outlier | alpha > 0 | un/dim | 10 |
| d | dimensao da ativacao | d >= 1 inteiro | dim | 4096 |
| range | range representavel | range > 0 | un | 4096 |
| fator | reducao Axia do outlier | 2 <= fator <= 32 inteiro | fator | 8 |

### Equações e modelo

\[ magnitude_base = alpha * d \]

\[ overflow_base = (alpha * d) / range \]

\[ overflow_axia = ((alpha * d) / fator) / range \]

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

O programa Axia calcula magnitude 40960 e overflow 10x com d=4096, alpha=10, range=4096. A separacao de outliers Axia divide a magnitude por 8: overflow 1.25x (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

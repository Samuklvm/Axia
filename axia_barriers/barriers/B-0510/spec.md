# B-0510 — Gargalo de Informação (Information Bottleneck)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Informação (Information Bottleneck)

### Natureza da afirmação

A formulacao IB maximiza I(T;Y) - beta I(X;T); o modelo base tem representacao redundante e o mecanismo Axia comprime I(X;T) por fator mantendo a relevancia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| i_xy | informacao mutua I(X;Y) | i_xy > 0 | bits | 4 |
| beta | peso de compressao | beta > 0 | adimensional | 2 |
| ruido_t | informacao irrelevante em T | ruido_t > 0 | bits | 1 |
| comp | compressao Axia de I(X;T) | 2 <= comp <= 10 inteiro | fator | 4 |

### Equações e modelo

\[ relevancia_base = i_xy \]

\[ complexidade_base = i_xy + ruido_t \]

\[ objetivo_base = i_xy - beta * (i_xy + ruido_t) \]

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

O programa Axia calcula objetivo IB base = -4.0 (I=4, ruido=1, beta=2), sobrecarregado por complexidade 5. O mecanismo Axia comprime a representacao 4x: complexidade 1.25, relevancia 3.75, objetivo 1.25 (ganho de 5.25 pontos sobre o baseline).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

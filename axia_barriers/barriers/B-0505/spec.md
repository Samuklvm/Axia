# B-0505 — Maldição da Dimensionalidade (em dados reais com variedade intrínseca de baixa dimensão)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Maldição da Dimensionalidade (em dados reais com variedade intrínseca de baixa dimensão)

### Natureza da afirmação

A distancia relativa entre vizinhos colapsa com a dimensao d; com variedade intrinseca k << d, o fator de concentracao de volumes cresce como d/k e a fracao de casca aproximada x/(1+x) tende a 1.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| d | dimensao ambiente | d >= 1 inteiro | dims | 200 |
| d_intr | dimensao intrinseca | d_intr >= 1 inteiro | dims | 10 |
| log_ratio | ln(R/r) da casca | log_ratio > 0 | nats | 2 |

### Equações e modelo

\[ amplificacao = d / d_intr \]

\[ x_ambiente = d * log_ratio \]

\[ frac_casca = (d * log_ratio) / (d * log_ratio + 1) \]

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

O programa Axia calcula amplificacao de 20x (d=200, k=10) e fracao de casca 0.9975 no ambiente contra 0.9524 na variedade intrinseca. O mecanismo Axia aprende a metrica intrinseca de dimensao 10 e reduz a concentracao para 0.9524 (ganho 20x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0007 — Lei de Amdahl Estendida para Sistemas Assimétricos / Heterogêneos (Hill-Marty)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lei de Amdahl Estendida para Sistemas Assimétricos / Heterogêneos (Hill-Marty)

### Natureza da afirmação

A Lei de Amdahl Estendida de Hill-Marty generaliza o limite para sistemas heterogêneos: o tempo normalizado é a soma ponderada das frações de trabalho divididas pelo produto velocidade×contagem de cada classe de unidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ws | fração de trabalho serial | 0 < ws < 1 | — | 0.15 |
| w1 | fração de trabalho na classe 1 | 0 < w1 < 1 | — | 0.5 |
| w2 | fração de trabalho na classe 2 | 0 < w2 < 1 | — | 0.35 |
| c1 | velocidade relativa da classe 1 | c1 >= 1 | — | 1.0 |
| n1 | número de unidades da classe 1 | n1 >= 1 inteiro | — | 8 |
| c2 | velocidade relativa da classe 2 | c2 >= 1 | — | 1.5 |
| n2 | número de unidades da classe 2 | n2 >= 1 inteiro | — | 4 |

### Equações e modelo

\[ t_total = ws + w1 / (c1 * n1) + w2 / (c2 * n2) \]

\[ speedup = 1 / (ws + w1 / (c1 * n1) + w2 / (c2 * n2)) \]

\[ teto_serial = 1 / ws \]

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

O programa Axia avalia a soma ponderada t_total=0.15+0.5/(1*8)+0.35/(1.5*4)=0.270833 e o speedup 3.6923, verificando speedup<=1/ws=6.6667 e que o ganho é limitado pela classe mais lenta. O mecanismo Axia rebalanceia trabalho para a classe 2 mais rápida (w2 cresce para 0.55, w1 cai para 0.30), reduzindo t_total e elevando o speedup.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

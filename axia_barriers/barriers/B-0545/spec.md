# B-0545 — Saturação de Extrapolação de Viés Posicional (ALiBi / T5 Bias)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Saturação de Extrapolação de Viés Posicional (ALiBi / T5 Bias)

### Natureza da afirmação

Vies posicional linear m*distancia satura o logit quando excede o limite util; reduzir a inclinacao pelo mecanismo Axia preserva a curva de decaimento.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| slope | inclinacao do vies ALiBi | slope > 0 | un/token | 2 |
| slope_axia | inclinacao ajustada Axia | slope_axia > 0 | un/token | 1 |
| dist | distancia relativa | dist > 0 | tokens | 512 |
| limite | limite util de vies | limite > 0 | un | 64 |

### Equações e modelo

\[ bias_base = slope * dist \]

\[ bias_axia = slope_axia * dist \]

\[ overflow_base = (slope * dist) / limite \]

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

O programa Axia calcula vies 1024 para distancia 512 com inclinacao 2, excedendo o limite 64 em 16x (saturado). O mecanismo Axia reduz a inclinacao para 1: vies 512, overflow 8x e ganho de faixa 2x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

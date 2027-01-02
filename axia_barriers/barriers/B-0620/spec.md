# B-0620 — Colapso de Posto (Rank Collapse) e Colapso de Representação (Dimensional Collapse)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso de Posto (Rank Collapse) e Colapso de Representação (Dimensional Collapse)

### Natureza da afirmação

A profundidade colapsa o posto efetivo da representacao: eff_rank = d/(1+collapse*layers); a ortogonalizacao Axia reduz collapse e preserva o posto.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| d | dimensao da representacao | d >= 1 inteiro | dim | 512 |
| collapse | taxa de colapso base | collapse > 0 | 1/camada | 0.1 |
| layers | profundidade | layers >= 1 inteiro | camadas | 20 |
| collapse_axia | taxa de colapso Axia | collapse_axia > 0 | 1/camada | 0.01 |

### Equações e modelo

\[ rank_base = d / (1 + collapse * layers) \]

\[ rank_axia = d / (1 + collapse_axia * layers) \]

\[ frac_rank_base = 1 / (1 + collapse * layers) \]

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

O programa Axia calcula posto efetivo 170.7 de 512 apos 20 camadas com collapse 0.1 (fracao 0.333). A ortogonalizacao Axia reduz collapse para 0.01: posto 426.7 (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

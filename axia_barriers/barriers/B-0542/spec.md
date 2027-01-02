# B-0542 — Gargalo de Softmax (Softmax Bottleneck)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Softmax (Softmax Bottleneck)

### Natureza da afirmação

A matriz de logits de posto d nao cobre a matriz completa de posto N: a fracao de capacidade e d/N e a lacuna 1-d/N; elevar o posto Axia reduz a lacuna.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | numero de contextos | n > 0 | contextos | 1000 |
| d | posto da matriz de logits | d > 0 | rank | 64 |
| mult | expansao de posto Axia | 2 <= mult <= 4 inteiro | fator | 4 |

### Equações e modelo

\[ cap_base = d / n \]

\[ lacuna_base = 1 - d / n \]

\[ cap_axia = (d * mult) / n \]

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

O programa Axia calcula capacidade 6.4% e lacuna 93.6% com rank 64 em N=1000. O mecanismo Axia quadruplica o rank para 256: lacuna cai para 74.4% (ganho 1.258x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

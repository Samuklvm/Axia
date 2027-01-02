# B-0506 — Dilema Viés-Variância (Bias-Variance Tradeoff)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Dilema Viés-Variância (Bias-Variance Tradeoff)

### Natureza da afirmação

O erro de teste decompoe em vies^2 + variancia + ruido; regularizacao Axia troca aumento de vies por queda maior de variancia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| vies | vies do modelo base | vies > 0 | un | 2 |
| variancia | variancia do modelo base | variancia > 0 | un | 3 |
| ruido | ruido irredutivel | ruido > 0 | un | 1 |
| up_vies | fator de aumento do vies (11/10) | up_vies >= 10 | decimos | 11 |
| down_var | fator de queda da variancia (2/5) | 1 <= down_var < 5 inteiro | decimos | 2 |

### Equações e modelo

\[ erro_treino = vies * vies + ruido \]

\[ erro_teste = vies * vies + variancia + ruido \]

\[ vies_axia = vies * up_vies / 10 \]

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

O programa Axia calcula erro de teste 8.0 (vies^2=4, variancia=3, ruido=1). Com regularizacao que eleva o vies 10% e corta a variancia para 2/5, o erro cai para 7.24 (ganho 1.105x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

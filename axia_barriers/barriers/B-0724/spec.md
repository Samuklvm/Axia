# B-0724 — Explosão de Variância em Importance Sampling Off-Policy (Curse of Horizon)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Explosão de Variância em Importance Sampling Off-Policy (Curse of Horizon)

### Natureza da afirmação

Importance sampling em 8 passos tem variancia (1+rho)^8; o clipping Axia reduz rho por fator e amortece a variancia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| rho | taxa de importancia base | rho > 0 | razao | 0.5 |
| fator | reducao Axia de rho | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ var_base = (1 + rho) * (1 + rho) * (1 + rho) * (1 + rho) * (1 + rho) * (1 + rho) * (1 + rho) * (1 + rho) \]

\[ var_axia = (1 + rho / fator) * (1 + rho / fator) * (1 + rho / fator) * (1 + rho / fator) * (1 + rho / fator) * (1 + rho / fator) * (1 + rho / fator) * (1 + rho / fator) \]

\[ rho_axia = rho / fator \]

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

O programa Axia calcula variancia 25.63 em 8 passos com rho=0.5. O clipping Axia reduz rho para 0.125: variancia 2.566 (ganho 9.989x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

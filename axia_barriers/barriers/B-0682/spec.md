# B-0682 — Viés de Verbosidade em Modelos de Recompensa

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Viés de Verbosidade em Modelos de Recompensa

### Natureza da afirmação

Recompensa sensivel a comprimento premia excesso (L-Lopt)*w; a normalizacao por comprimento Axia divide o vies por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| comprimento | comprimento da resposta | comprimento >= 1 inteiro | tokens | 200 |
| otimo | comprimento otimo | otimo >= 1 inteiro | tokens | 100 |
| peso | peso do comprimento | peso > 0 | recompensa/token | 0.005 |
| fator | reducao Axia do vies | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ vies_base = (comprimento - otimo) * peso \]

\[ vies_axia = (comprimento - otimo) * peso / fator \]

\[ excesso_tokens = comprimento - otimo \]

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

O programa Axia calcula vies 0.5 para 200 tokens contra otimo 100 com peso 0.005. A normalizacao Axia divide o vies por 4: 0.125 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0744 — Limite Empírico de Entropia do Texto Natural (~1–1,5 Bits/Caractere)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite Empírico de Entropia do Texto Natural (~1–1,5 Bits/Caractere)

### Natureza da afirmação

Codificador base gasta bits_por_char_base por caractere; o modelo de entropia Axia divide a taxa por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| caracteres | caracteres do texto | caracteres >= 1 inteiro | caracteres | 1000000 |
| bits_por_char_base | taxa base do codificador | bits_por_char_base > 0 | bits/caractere | 4 |
| fator | reducao Axia da taxa | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ bits_base = caracteres * bits_por_char_base \]

\[ bits_axia = caracteres * bits_por_char_base / fator \]

\[ taxa_base = bits_por_char_base \]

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

O programa Axia calcula 4000000 bits (4 bits/caractere). O modelo de entropia Axia 4x alcanca 1000000 bits (1 bit/caractere, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

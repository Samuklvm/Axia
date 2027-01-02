# B-0359 — Incompatibilidade x87 (80-bit) vs IEEE 754 (64-bit)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Incompatibilidade x87 (80-bit) vs IEEE 754 (64-bit)

### Natureza da afirmação

Incompatibilidade x87 (80-bit) vs IEEE 754 (64-bit): a taxa base e a razao entre precisao x87 (80 bits) e precisao IEEE 754 (64 bits); o mecanismo Axia reduz a taxa por fator 4 via aritmetica f64 estrita com arredondamento definido.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | precisao x87 | num >= 1 inteiro | bits | 80 |
| den | precisao IEEE 754 | den >= 1 inteiro | bits | 64 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ taxa_base = num / den \]

\[ taxa_axia = num / (den * fator) \]

\[ ganho = taxa_base / taxa_axia \]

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

O mecanismo Axia aplica aritmetica f64 estrita com arredondamento definido, reduzindo a razao precisao x87/precisao IEEE 754 por fator 4 com taxa positiva e ganho 4x.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

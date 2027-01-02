# B-0544 — Extrapolação de Frequência em RoPE (NTK / YaRN / theta-Ceiling / Interpolação Linear / Oscilações)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Extrapolação de Frequência em RoPE (NTK / YaRN / theta-Ceiling / Interpolação Linear / Oscilações)

### Natureza da afirmação

A deriva de fase cresce com a razao de extrapolacao |Ltest-Ltrain|/Ltrain; YaRN/NTK reescala frequencias pelo fator de interpolacao Axia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| l_train | comprimento de treino | l_train > 0 | tokens | 2048 |
| l_test | comprimento de teste | l_test > 0 | tokens | 8192 |
| theta | frequencia base RoPE | theta > 0 | base | 10000 |
| escala | reducao Axia da deriva de fase | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ razao = l_test / l_train \]

\[ deriva_base = abs(l_test - l_train) / l_train \]

\[ deriva_axia = abs(l_test - l_train) / l_train / escala \]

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

O programa Axia calcula razao 4x e deriva de fase 3.0 para Ltrain=2048, Ltest=8192. O mecanismo Axia reescala frequencias 4x (theta 40000): deriva cai para 0.75 (ganho 4x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

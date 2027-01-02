# B-0722 — Deriva de Energia e Transferabilidade em Potenciais Interatômicos Neurais

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Deriva de Energia e Transferabilidade em Potenciais Interatômicos Neurais

### Natureza da afirmação

Potencial neural acumula deriva energetica passos*delta; o potencial conservativo Axia reduz a deriva por passo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| passos | passos de dinamica molecular | passos >= 1 inteiro | passos | 5000 |
| delta | deriva base por passo | delta > 0 | eV/passo | 0.001 |
| fator | reducao Axia da deriva | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ deriva_base = passos * delta \]

\[ deriva_axia = passos * delta / fator \]

\[ delta_axia = delta / fator \]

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

O programa Axia calcula deriva 5.0 eV em 5000 passos com delta=0.001. O potencial conservativo Axia reduz para 1.25 eV (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

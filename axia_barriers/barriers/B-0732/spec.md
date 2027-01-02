# B-0732 — Problema de Escape em PPM (Cleary-Witten)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Problema de Escape em PPM (Cleary-Witten)

### Natureza da afirmação

O escape PPM cresce com simbolos unicos/(total+unicos); o escape adaptativo Axia divide os simbolos unicos por fator e reduz a probabilidade de escape.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| unicos | simbolos unicos no contexto | unicos >= 1 inteiro | simbolos | 64 |
| total | ocorrencias totais no contexto | total >= 1 inteiro | simbolos | 128 |
| fator | reducao Axia dos unicos | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ escape_base = unicos / (total + unicos) \]

\[ escape_axia = (unicos / fator) / (total + unicos / fator) \]

\[ eficiencia_base = 1 - escape_base \]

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

O programa Axia calcula escape 0.333 com 64 unicos em 128 ocorrencias. O escape adaptativo Axia reduz os unicos por 4: escape 0.111 (ganho 3x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

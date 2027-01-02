# B-0599 — Divergência de Treino em QAT Sub-4-Bit (Gradient Oscillation)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Divergência de Treino em QAT Sub-4-Bit (Gradient Oscillation)

### Natureza da afirmação

A oscilacao de gradiente no QAT cresce com a razao k/niveis; o mecanismo Axia com mais niveis de quantizacao reduz a oscilacao por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| k | sensibilidade a ruido | k > 0 | un | 2 |
| levels | niveis QAT base | levels > 0 | niveis | 8 |
| levels_axia | niveis QAT Axia | levels_axia > 0 | niveis | 32 |

### Equações e modelo

\[ drift_base = k / levels \]

\[ drift_axia = k / levels_axia \]

\[ razao_niveis = levels_axia / levels \]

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

O programa Axia calcula drift de gradiente 0.25 com 8 niveis. O mecanismo Axia com 32 niveis reduz o drift para 0.0625 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

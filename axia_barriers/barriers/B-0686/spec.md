# B-0686 — Lacuna de Generalização Fraco-para-Forte (Weak-to-Strong Gap)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lacuna de Generalização Fraco-para-Forte (Weak-to-Strong Gap)

### Natureza da afirmação

Supervisor fraco com ruido n contamina o aluno forte; a ponderacao por confianca Axia reduz o ruido efetivo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ruido | ruido do supervisor fraco | 0 < ruido < 1 | fracao | 0.3 |
| fator | reducao Axia do ruido | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ erro_base = ruido \]

\[ erro_axia = ruido / fator \]

\[ acerto_base = 1 - ruido \]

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

O programa Axia calcula acerto 0.7 com ruido 0.3. A ponderacao Axia reduz o ruido por 4: acerto 0.925 (ganho 1.321x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

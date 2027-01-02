# B-0694 — Memorização Verbatim Não-Intencional e Extração de Dados

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Memorização Verbatim Não-Intencional e Extração de Dados

### Natureza da afirmação

Registros duplicados em N amostras geram fracao memorizavel duplicatas/N; a deduplicacao Axia reduz a fracao por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| total | total de amostras | total >= 1 inteiro | amostras | 1000000 |
| duplicatas | amostras duplicadas | duplicatas >= 1 inteiro | amostras | 400000 |
| fator | reducao Axia das duplicatas | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ risco_base = duplicatas / total \]

\[ risco_axia = duplicatas / (total * fator) \]

\[ duplicatas_efetivas = duplicatas / fator \]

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

O programa Axia calcula risco 0.4 com 400000 duplicatas em 1M de amostras. A deduplicacao Axia reduz para 0.1 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

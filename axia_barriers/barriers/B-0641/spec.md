# B-0641 — Barreira de Sincronização de Pipeline Parallelism (Pipeline Bubble)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Sincronização de Pipeline Parallelism (Pipeline Bubble)

### Natureza da afirmação

Pipeline com P estagios e M microbatches tem bolha (P-1)/(M+P-1); o mecanismo Axia multiplica microbatches por fator e reduz a bolha.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| estagios | estagios do pipeline | estagios >= 2 inteiro | estagios | 8 |
| microbatches | microbatches base | microbatches >= 1 inteiro | microbatches | 16 |
| fator | ampliacao Axia de microbatches | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ bolha_base = (estagios - 1) / (microbatches + estagios - 1) \]

\[ bolha_axia = (estagios - 1) / (microbatches * fator + estagios - 1) \]

\[ microbatches_axia = microbatches * fator \]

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

O programa Axia calcula bolha 0.304 com 8 estagios e 16 microbatches. O mecanismo Axia multiplica microbatches por 4: bolha 0.0986 (ganho 3.087x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0527 — Colisão de Chaves na Quantização de KV Cache e Distorção de Outliers INT2/INT4

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colisão de Chaves na Quantização de KV Cache e Distorção de Outliers INT2/INT4

### Natureza da afirmação

Um outlier de 60 estica o range do KV cache e amplifica o erro de quantizacao Delta/2; separar o outlier pelo mecanismo Axia restaura a resolucao nos valores normais.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| range_norm | range normal dos valores | range_norm > 0 | un | 6 |
| outlier | valor outlier | outlier > range_norm | un | 60 |
| levels2 | niveis INT2 (2 bits) | levels2 >= 1 inteiro | niveis | 3 |
| levels4 | niveis INT4 (4 bits) | levels4 >= 1 inteiro | niveis | 15 |

### Equações e modelo

\[ range_total = range_norm + outlier \]

\[ erro_int4_base = (range_norm + outlier) / (2 * levels4) \]

\[ erro_int4_sep = range_norm / (2 * levels4) \]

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

O programa Axia calcula erro INT4 de 2.2 com range total 66 (outlier 60), contra 0.2 separando o outlier (ganho 11x). O outlier representa 90.9% do range e causa colisoes de chaves.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

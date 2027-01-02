# B-0528 — Incompatibilidade de FlashAttention com Esparsidade Dinâmica Arbitrária

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Incompatibilidade de FlashAttention com Esparsidade Dinâmica Arbitrária

### Natureza da afirmação

FlashAttention usa tiles densos fixos; esparsidade dinamica arbitraria desperdica tiles vazios, com eficiencia ops_dense/ops_sparse = 1/(densidade*overhead).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | comprimento | n >= 1 inteiro | tokens | 4096 |
| densidade | percentual de atencao nao nula | 0 < densidade <= 100 | percentual | 10 |
| overhead | custo de indices dinamicos | overhead > 0 | fator | 3 |
| densidade_axia | densidade em blocos Axia | 0 < densidade_axia <= 100 | percentual | 40 |

### Equações e modelo

\[ ops_denso = n * n \]

\[ ops_esparso = n * n * densidade / 100 * overhead \]

\[ ganho_potencial = (n * n) / (n * n * densidade / 100 * overhead) \]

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

O programa Axia calcula 16.78M ops densas; com densidade 10% e overhead 3 o caminho esparso faz 5.03M ops (ganho 3.333x). O mecanismo Axia usa blocos com densidade agregada 40%, fazendo 6.71M ops (ganho 2.5x) com hardware regular.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

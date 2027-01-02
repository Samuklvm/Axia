# B-0548 — Colapso de Variância em MQA / GQA

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso de Variância em MQA / GQA

### Natureza da afirmação

Compartilhar cabecas KV reduz a diversidade efetiva: a fracao de cabecas KV e kv/heads; GQA com mais cabecas KV Axia restaura a diversidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| heads | cabecas de consulta | heads >= 1 inteiro | cabecas | 32 |
| kv | cabecas KV compartilhadas | kv >= 1 inteiro | cabecas | 4 |
| kv_axia | cabecas KV no GQA Axia | kv_axia >= 1 inteiro | cabecas | 8 |

### Equações e modelo

\[ diversidade_base = kv / heads \]

\[ diversidade_axia = kv_axia / heads \]

\[ var_por_cabeca = 1 / kv \]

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

O programa Axia calcula diversidade de 0.125 com 4 cabecas KV para 32 cabecas, contra 1.0 em MHA (variancia por cabeca 0.25). O mecanismo Axia usa GQA com 8 cabecas KV: diversidade 0.25 (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

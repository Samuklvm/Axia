# B-0643 — Gargalo de Comunicação em ZeRO / FSDP e All-Reduce em Tensor Parallelism

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Comunicação em ZeRO / FSDP e All-Reduce em Tensor Parallelism

### Natureza da afirmação

All-reduce em anel tem custo 2(p-1)S/p; o mecanismo Axia agrupa mensagens hierarquicamente e reduz o trafego por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| dispositivos | numero de nos | dispositivos >= 2 inteiro | dispositivos | 64 |
| mensagem | tamanho da mensagem | mensagem >= 1 inteiro | MB | 1000 |
| fator | reducao Axia do trafego | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ trafego_base = 2 * (dispositivos - 1) * mensagem / dispositivos \]

\[ trafego_axia = (2 * (dispositivos - 1) * mensagem / dispositivos) / fator \]

\[ overhead_frac = (dispositivos - 1) / dispositivos \]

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

O programa Axia calcula trafego all-reduce 1968.75 MB para 64 nos e mensagem 1000 MB. O agrupamento Axia reduz para 492.19 MB (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

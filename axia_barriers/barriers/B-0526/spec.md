# B-0526 — Barreira de Recomputação de Prefill em Contexto Infinito Sem Cache Persistente

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Recomputação de Prefill em Contexto Infinito Sem Cache Persistente

### Natureza da afirmação

Sem cache persistente, cada turno recomputa todo o contexto: custo T*C; o mecanismo Axia persiste o cache e paga C + T*novo.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| contexto | contexto acumulado | contexto > 0 | tokens | 100000 |
| turnos | turnos de dialogo | turnos >= 1 inteiro | turnos | 50 |
| novo | tokens novos por turno | novo > 0 | tokens | 100 |

### Equações e modelo

\[ custo_base = turnos * contexto \]

\[ custo_axia = contexto + turnos * novo \]

\[ economia = turnos * contexto - (contexto + turnos * novo) \]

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

O programa Axia calcula custo de 5.000.000 tokens recomputados em 50 turnos com contexto 100k. Com cache persistente Axia o custo cai para 105.000 tokens (ganho 47.62x, economia 97.9%).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

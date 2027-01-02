# B-0571 — Barreira de Atualização Atômica em Índices HNSW / IVF-PQ

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Atualização Atômica em Índices HNSW / IVF-PQ

### Natureza da afirmação

Durante atualizacoes nao atomicas o indice fica indisponivel pela fracao window/period; o double-buffer Axia divide a janela por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| window | janela de atualizacao | window > 0 | ms | 10 |
| period | periodo entre atualizacoes | period > 0 | ms | 100 |
| fator | reducao Axia da janela | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ downtime_base = window / period \]

\[ downtime_axia = (window / fator) / period \]

\[ disponibilidade_base = 1 - window / period \]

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

O programa Axia calcula downtime de 10% (janela 10 ms em periodo 100 ms), disponibilidade 0.9. O double-buffer Axia divide a janela por 4: downtime 2.5%, disponibilidade 0.975 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

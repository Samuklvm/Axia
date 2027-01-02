# B-0555 — Barreira de Recuperação Associativa Multi-Consulta (MQAR) em SSMs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Recuperação Associativa Multi-Consulta (MQAR) em SSMs

### Natureza da afirmação

Recuperacao associativa multi-consulta decai com pares/ capacidade: recall = C/(C+P); ampliar a capacidade Axia recupera recall.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| capacidade | capacidade associativa | capacidade > 0 | pares | 64 |
| pares | pares chave-valor | pares > 0 | pares | 128 |
| escala | ampliacao Axia da capacidade | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ recall_base = capacidade / (capacidade + pares) \]

\[ recall_axia = (capacidade * escala) / (capacidade * escala + pares) \]

\[ erro_base = 1 - capacidade / (capacidade + pares) \]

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

O programa Axia calcula recall MQAR de 0.333 com capacidade 64 e 128 pares. O mecanismo Axia quadruplica a capacidade (256): recall 0.667 (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

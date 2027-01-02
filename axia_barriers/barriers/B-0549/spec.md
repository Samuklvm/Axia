# B-0549 — Gargalo de Compressão Latente em MLA (Multi-Head Latent Attention Rank Limit)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Compressão Latente em MLA (Multi-Head Latent Attention Rank Limit)

### Natureza da afirmação

A compressao latente MLA de posto r contra a dimensao completa D deixa erro de reconstrucao 1-r/D; elevar o rank Axia reduz o erro.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| rank | posto latente | rank > 0 | dim | 128 |
| full_dim | dimensao completa KV | full_dim > 0 | dim | 1024 |
| rank_axia | posto latente Axia | rank_axia > 0 | dim | 256 |

### Equações e modelo

\[ compressao = rank / full_dim \]

\[ erro_base = 1 - rank / full_dim \]

\[ erro_axia = 1 - rank_axia / full_dim \]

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

O programa Axia calcula compressao latente de 0.125 e erro de reconstrucao 0.875 para rank 128 de 1024. O mecanismo Axia usa rank 256: erro 0.75 (ganho 2x de rank, reducao de erro 0.125).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

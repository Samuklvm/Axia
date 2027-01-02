# B-0565 — Limite de Posto de Produto Interno em Recuperação Densa

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Posto de Produto Interno em Recuperação Densa

### Natureza da afirmação

O produto interno em embeddings de posto r nao cobre todas as direcoes de D: a fracao capturada e r/D e o residuo 1-r/D; elevar o posto pelo mecanismo Axia reduz o residuo.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| rank | posto dos embeddings | rank > 0 | dim | 64 |
| full_dim | dimensao completa | full_dim > 0 | dim | 4096 |
| rank_axia | posto Axia | rank_axia > 0 | dim | 256 |

### Equações e modelo

\[ cap_base = rank / full_dim \]

\[ cap_axia = rank_axia / full_dim \]

\[ residuo_base = 1 - rank / full_dim \]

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

O programa Axia calcula captura de 1.56% das direcoes com posto 64 em D=4096 (residuo 98.4%). O mecanismo Axia eleva o posto para 256: captura 6.25%, ganho 4x de posto.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

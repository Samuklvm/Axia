# B-0731 — Limite de Profundidade em Context-Tree Weighting (CTW)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Profundidade em Context-Tree Weighting (CTW)

### Natureza da afirmação

A profundidade da arvore CTW e limitada pela RAM disponivel: profundidade = memoria/custo_no; o no compacto Axia multiplica a profundidade efetiva por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| memoria | memoria disponivel | memoria >= 1 inteiro | unidades | 4096 |
| custo_no | custo por no da arvore | custo_no >= 1 inteiro | unidades | 16 |
| profundidade_alvo | profundidade desejada | profundidade_alvo >= 1 inteiro | niveis | 512 |
| fator | compactacao Axia dos nos | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ profundidade_base = memoria / custo_no \]

\[ profundidade_axia = memoria * fator / custo_no \]

\[ cobertura_base = min(1, profundidade_base / profundidade_alvo) \]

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

O programa Axia calcula profundidade 256 para 4096 unidades e custo 16 (cobertura 0.5 de 512). A compactacao Axia 4x atinge 1024 (cobertura 1.0, ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

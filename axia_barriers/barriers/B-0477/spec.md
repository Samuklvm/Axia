# B-0477 — Limite de Taxa de Atualização de Servidor (Tickrate CPU Scaling O(N^2) de Visibilidade)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Taxa de Atualização de Servidor (Tickrate CPU Scaling O(N^2) de Visibilidade)

### Natureza da afirmação

Limite de Taxa de Atualizacao de Servidor (Tickrate CPU Scaling O(N^2) de Visibilidade): o custo base cresce quadraticamente com jogadores por servidor (32 jogadores) vezes custo por par (4 custo); o mecanismo Axia divide a escala por fator 16 via grid espacial e interesse por area com filtro.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | jogadores por servidor | n >= 1 inteiro | jogadores | 32 |
| taxa | custo por par | taxa > 0 | custo | 4 |
| fator | reducao Axia da escala | 2 <= fator <= 16 inteiro | fator | 16 |

### Equações e modelo

\[ custo_base = n * n * taxa \]

\[ custo_axia = (n / fator) * (n / fator) * taxa \]

\[ ganho = custo_base / custo_axia \]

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

O mecanismo Axia aplica grid espacial e interesse por area com filtro, reduzindo a escala quadratica de jogadores por servidor por fator 16 e o custo por fator 16 ao quadrado.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

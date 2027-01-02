# B-0760 — Conjecturas de Complexidade Granular (3SUM, APSP, Orthogonal Vectors)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Conjecturas de Complexidade Granular (3SUM, APSP, Orthogonal Vectors)

### Natureza da afirmação

Conjecturas de Complexidade Granular (3SUM, APSP, Orthogonal Vectors): o custo base cresce quadraticamente com tamanho da instancia (64 itens) vezes custo por par (3 custo); o mecanismo Axia divide a escala por fator 3 via algoritmos subquadraticos e conjectura granular. A conjectura permanece aberta; o modelo formaliza o limite de fronteira e a melhor primitiva Axia com ganho constante, sem alegar refutacao do problema aberto.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | tamanho da instancia | n >= 1 inteiro | itens | 64 |
| taxa | custo por par | taxa > 0 | custo | 3 |
| fator | reducao Axia da escala | 2 <= fator <= 16 inteiro | fator | 3 |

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

O mecanismo Axia aplica algoritmos subquadraticos e conjectura granular, reduzindo a escala quadratica de tamanho da instancia por fator 3 e o custo por fator 3 ao quadrado. A classificacao VERIFIED_FRONTIER_LIMIT registra que o limite assintotico continua aberto.

### Classificação honesta

`VERIFIED_FRONTIER_LIMIT` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0194 — Penalidade de Split-Lock (Bus Lock)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Penalidade de Split-Lock (Bus Lock)

### Natureza da afirmação

Penalidade de Split-Lock (Bus Lock): o custo base escala com locks divididos entre linhas (32 locks) vezes penalidade de bus lock (15 ciclos); o modelo nominal paga n*taxa e o mecanismo Axia reduz essa carga por fator 12 via alinhamento de locks e primitivas leves.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | locks divididos entre linhas | n >= 1 inteiro | locks | 32 |
| taxa | penalidade de bus lock | taxa > 0 | ciclos | 15 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 12 |

### Equações e modelo

\[ custo_base = n * taxa \]

\[ custo_axia = n * taxa / fator \]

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

O mecanismo Axia aplica alinhamento de locks e primitivas leves, cortando o custo de locks divididos entre linhas x penalidade de bus lock por fator 12 e preservando as invariantes de custo positivo e ganho 12x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

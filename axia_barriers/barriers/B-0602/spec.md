# B-0602 — Teto de Quantização de Reticulados (E8 / Leech — QuIP# / QTIP Floor)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Teto de Quantização de Reticulados (E8 / Leech — QuIP# / QTIP Floor)

### Natureza da afirmação

O piso de quantizacao em reticulado escala com a dimensao D sobre os niveis L: erro = D/L; o reticulado Axia melhora o piso por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| dim | dimensao do reticulado | dim >= 1 inteiro | dim | 8 |
| levels | niveis de quantizacao | levels > 0 | niveis | 4096 |
| fator | ganho Axia do reticulado | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ erro_base = dim / levels \]

\[ erro_axia = dim / (levels * fator) \]

\[ erro_por_dim = 1 / levels \]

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

O programa Axia calcula piso 0.001953 para dimensao 8 e 4096 niveis. O reticulado Axia com ganho 4 reduz o piso para 0.000488 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

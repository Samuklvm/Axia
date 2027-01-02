# B-0806 — Gargalo de Controle Clássico e Decodificação em Tempo Real de QEC (Backlog Problem)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Gargalo de Controle Clássico e Decodificação em Tempo Real de QEC (Backlog Problem)

### Natureza da afirmação

Gargalo de Controle Classico e Decodificacao em Tempo Real de QEC (Backlog Problem): o custo base escala com sindromes por rodada (128 sindromes) vezes backlog de decodificacao (11 microssegundos); o modelo nominal paga n*taxa e o mecanismo Axia reduz essa carga por fator 10 via decodificacao paralela em FPGA e union-find.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | sindromes por rodada | n >= 1 inteiro | sindromes | 128 |
| taxa | backlog de decodificacao | taxa > 0 | microssegundos | 11 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 10 |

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

O mecanismo Axia aplica decodificacao paralela em FPGA e union-find, cortando o custo de sindromes por rodada x backlog de decodificacao por fator 10 e preservando as invariantes de custo positivo e ganho 10x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

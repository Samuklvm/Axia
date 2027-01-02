# B-0165 — Contenção de Fila de Execução em Escalonadores Globais (Runqueue Lock)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Contenção de Fila de Execução em Escalonadores Globais (Runqueue Lock)

### Natureza da afirmação

Contencao de Fila de Execucao em Escalonadores Globais (Runqueue Lock): o custo base escala com tarefas prontas (16 tarefas) vezes contencao de runqueue (8 ciclos); o modelo nominal paga n*taxa e o mecanismo Axia reduz essa carga por fator 16 via runqueues por CPU e roubo de trabalho.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | tarefas prontas | n >= 1 inteiro | tarefas | 16 |
| taxa | contencao de runqueue | taxa > 0 | ciclos | 8 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 16 |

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

O mecanismo Axia aplica runqueues por CPU e roubo de trabalho, cortando o custo de tarefas prontas x contencao de runqueue por fator 16 e preservando as invariantes de custo positivo e ganho 16x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

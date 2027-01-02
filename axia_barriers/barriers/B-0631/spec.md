# B-0631 — Limite de Estabilidade de Taxa de Aprendizado (Edge of Stability)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Estabilidade de Taxa de Aprendizado (Edge of Stability)

### Natureza da afirmação

Acima do lr critico a instabilidade cresce como lr/lr_max; o mecanismo Axia limita o lr abaixo do limiar e reduz a razao de instabilidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| lr | taxa de aprendizado base | lr > 0 | taxa | 0.02 |
| lr_max | limite de estabilidade | lr_max > 0 | taxa | 0.01 |
| lr_axia | taxa Axia abaixo do limite | lr_axia > 0 | taxa | 0.008 |

### Equações e modelo

\[ instab_base = lr / lr_max \]

\[ instab_axia = lr_axia / lr_max \]

\[ overshoot_base = max(0, lr - lr_max) / lr_max \]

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

O programa Axia calcula razao de instabilidade 2.0 com lr=0.02 e limite 0.01. A taxa Axia 0.008 reduz a razao para 0.8 (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

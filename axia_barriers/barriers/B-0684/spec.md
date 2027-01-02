# B-0684 — Colapso de Entropia de Política em GRPO / PPO

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso de Entropia de Política em GRPO / PPO

### Natureza da afirmação

Entropia da politica decai com passos*taxa: fracao remanescente = 1/(1+passos*taxa); o bonus de entropia Axia reduz a taxa por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| passos | passos de otimizacao | passos >= 1 inteiro | passos | 100 |
| taxa | taxa de colapso base | taxa > 0 | 1/passo | 0.05 |
| fator | reducao Axia da taxa | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ entropia_base_frac = 1 / (1 + passos * taxa) \]

\[ entropia_axia_frac = 1 / (1 + passos * taxa / fator) \]

\[ colapso_base = passos * taxa \]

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

O programa Axia calcula fracao de entropia 0.167 com 100 passos e taxa 0.05. O bonus Axia reduz a taxa por 4: fracao 0.444 (ganho 2.667x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

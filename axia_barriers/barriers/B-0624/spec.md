# B-0624 — Crescimento de Variância Pre-LN e Instabilidade de Gradiente Post-LN

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Crescimento de Variância Pre-LN e Instabilidade de Gradiente Post-LN

### Natureza da afirmação

Em Pre-LN a variancia cresce por camada: var = 1 + growth*layers; o pos-LN Axia limita o crescimento e estabiliza o gradiente.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| layers | profundidade | layers >= 1 inteiro | camadas | 24 |
| growth | crescimento base por camada | growth > 0 | 1/camada | 0.1 |
| growth_axia | crescimento Axia por camada | growth_axia > 0 | 1/camada | 0.02 |

### Equações e modelo

\[ var_base = 1 + growth * layers \]

\[ var_axia = 1 + growth_axia * layers \]

\[ excesso_base = growth * layers \]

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

O programa Axia calcula variancia 3.4 apos 24 camadas com growth 0.1. O pos-LN Axia com growth 0.02 reduz para 1.48 (ganho 2.297x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

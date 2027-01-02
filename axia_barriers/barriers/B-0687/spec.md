# B-0687 — Efeito Cascata e Colapso em Edição de Conhecimento (ROME / MEMIT)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Efeito Cascata e Colapso em Edição de Conhecimento (ROME / MEMIT)

### Natureza da afirmação

Edicao de conhecimento propaga erro por passos*ripple: falha = x/(1+x); a localidade Axia reduz a taxa de ripple por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| passos | passos de cascata | passos >= 1 inteiro | passos | 10 |
| taxa | taxa de ripple base | taxa > 0 | 1/passo | 0.1 |
| fator | reducao Axia do ripple | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ falha_base = (passos * taxa) / (1 + passos * taxa) \]

\[ falha_axia = (passos * taxa / fator) / (1 + passos * taxa / fator) \]

\[ ripple_base = passos * taxa \]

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

O programa Axia calcula falha 0.5 com 10 passos e taxa 0.1. A localidade Axia reduz a taxa por 4: falha 0.2 (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

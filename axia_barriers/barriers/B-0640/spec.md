# B-0640 — Stale Gradients em Treino Distribuído Assíncrono

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Stale Gradients em Treino Distribuído Assíncrono

### Natureza da afirmação

Gradientes atrasados por tau passos geram erro tau*taxa; o sincronismo limitado Axia reduz o atraso efetivo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| tau | atraso de gradiente | tau >= 1 inteiro | passos | 8 |
| taxa | taxa de deriva por passo | taxa > 0 | 1/passo | 0.1 |
| fator | reducao Axia do atraso | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ atraso_base = tau * taxa \]

\[ atraso_axia = tau * taxa / fator \]

\[ razao = tau / (tau / fator) \]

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

O programa Axia calcula atraso 0.8 com tau=8 e taxa=0.1. O sincronismo Axia divide o atraso por 4: 0.2 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

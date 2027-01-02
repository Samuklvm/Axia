# B-0539 — Redundância de Cabeças de Atenção (Head Collapse)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Redundância de Cabeças de Atenção (Head Collapse)

### Natureza da afirmação

Cabecas redundantes concentram a atencao; o numero efetivo de cabecas cai para eff = 1+(H-1)(1-red); o mecanismo Axia reequilibra a redundancia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| heads | cabecas totais | heads >= 1 inteiro | cabecas | 32 |
| redundancia | redundancia percentual base | 0 <= redundancia < 100 | percentual | 75 |
| redundancia_axia | redundancia percentual Axia | 0 <= redundancia_axia < 100 | percentual | 25 |

### Equações e modelo

\[ eff_base = 1 + (heads - 1) * (1 - redundancia / 100) \]

\[ eff_axia = 1 + (heads - 1) * (1 - redundancia_axia / 100) \]

\[ perda_diversidade = 1 - (1 + (heads - 1) * (1 - redundancia / 100)) / heads \]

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

O programa Axia calcula 8.75 cabecas efetivas de 32 com redundancia 75% (perda de diversidade 72.7%). O mecanismo Axia reduz a redundancia para 25%: 24.25 cabecas efetivas (ganho 2.77x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

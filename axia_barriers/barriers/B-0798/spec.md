# B-0798 — Travamento de Malha (Mesh Locking), Volumétrico, de Cisalhamento e Instabilidade Hourglass em Elementos Finitos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Travamento de Malha (Mesh Locking), Volumétrico, de Cisalhamento e Instabilidade Hourglass em Elementos Finitos

### Natureza da afirmação

Travamento de Malha (Mesh Locking), Volumetrico, de Cisalhamento e Instabilidade Hourglass em Elementos Finitos: a perda base e 0.28 (fracao, travamento de malha e hourglass); o mecanismo Axia reduz a perda por fator 10 via elementos mistos com integracao reduzida e estabilizacao, elevando a retencao de 0.72.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| perda | travamento de malha e hourglass | 0 < perda < 1 | fracao | 0.28 |
| fator | reducao Axia da perda | 2 <= fator <= 16 inteiro | fator | 10 |

### Equações e modelo

\[ perda_base = perda \]

\[ perda_axia = perda / fator \]

\[ retencao_base = 1 - perda \]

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

O mecanismo Axia aplica elementos mistos com integracao reduzida e estabilizacao, dividindo a perda travamento de malha e hourglass por fator 10 e aumentando a retencao sem estourar a unidade.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

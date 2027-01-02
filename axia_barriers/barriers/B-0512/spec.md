# B-0512 — Colapso de Generalização sob Contaminação de Dados Sintéticos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso de Generalização sob Contaminação de Dados Sintéticos

### Natureza da afirmação

Contaminacao sintetica c = synth/real eleva o erro de teste por k*c/(1+c)^2; o mecanismo Axia filtra a contaminacao antes do treino.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| real | dados reais | real > 0 | GB | 1 |
| synth | dados sinteticos | synth >= 0 | GB | 1 |
| k | sensibilidade do erro | k > 0 | un | 4 |
| base | erro base | base > 0 | un | 1 |
| filtro | reducao Axia da contaminacao | 2 <= filtro <= 10 inteiro | fator | 4 |

### Equações e modelo

\[ contam = synth / (real + synth) \]

\[ erro = base + k * synth / (real + synth) \]

\[ erro_axia = base + k * (synth / filtro) / (real + synth / filtro) \]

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

O programa Axia calcula contaminacao 0.5 e erro 3.0 (base 1, k=4). O mecanismo Axia filtra 4x os sinteticos: contaminacao 0.2 e erro 1.8 (ganho 1.667x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

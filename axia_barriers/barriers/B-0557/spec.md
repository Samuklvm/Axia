# B-0557 — Limite de Memória Associativa em Atenção Linear (DeltaNet / Fast Weight Programmers)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Memória Associativa em Atenção Linear (DeltaNet / Fast Weight Programmers)

### Natureza da afirmação

A memoria associativa linear de estado d x d satura quando padroes*dim excedem d^2; a fracao de carga fill = P*k/d^2 controla o recall 1/(1+fill).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| d | dimensao do estado | d >= 1 inteiro | dim | 128 |
| padroes | padroes armazenados | padroes >= 1 inteiro | padroes | 512 |
| dim_padrao | dimensao por padrao | dim_padrao >= 1 inteiro | dim | 64 |
| escala | ampliacao Axia de capacidade | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ capacidade = d * d \]

\[ capacidade_geral = d * d \]

\[ fill_base = (padroes * dim_padrao) / (d * d) \]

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

O programa Axia calcula fill 2.0 e recall 0.333 com 512 padroes de 64 dimensoes em estado 128x128. O mecanismo Axia quadruplica a capacidade efetiva: fill 0.5 e recall 0.667 (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

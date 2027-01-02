# B-0561 — Saturação de Slots em Neural Turing Machines / DNC

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Saturação de Slots em Neural Turing Machines / DNC

### Natureza da afirmação

Memoria externa com S slots satura quando itens I excedem S: acuracia = min(1,S/I); ampliar slots pelo mecanismo Axia recupera capacidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| slots | slots de memoria | slots >= 1 inteiro | slots | 32 |
| itens | itens armazenados | itens >= 1 inteiro | itens | 128 |
| escala | ampliacao Axia de slots | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ uso_base = min(1, itens / slots) \]

\[ acuracia_base = min(1, slots / itens) \]

\[ acuracia_axia = min(1, (slots * escala) / itens) \]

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

O programa Axia calcula acuracia de 0.25 com 32 slots para 128 itens (96 excedentes). O mecanismo Axia quadruplica os slots (128): acuracia 1.0 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

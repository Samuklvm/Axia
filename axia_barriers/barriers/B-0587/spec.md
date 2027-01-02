# B-0587 — Barreira de Profundidade Fixa sem Chain-of-Thought

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Profundidade Fixa sem Chain-of-Thought

### Natureza da afirmação

Sem CoT a acuracia cai em cadeias longas: acuracia = 1/(1+hops); o encadeamento Axia reduz os saltos efetivos por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| hops | hops de raciocinio | hops >= 1 inteiro | saltos | 10 |
| chain | divisao Axia dos hops | 2 <= chain <= 20 inteiro | fator | 5 |

### Equações e modelo

\[ acuracia_base = 1 / (1 + hops) \]

\[ acuracia_axia = 1 / (1 + hops / chain) \]

\[ hops_efetivos = hops / chain \]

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

O programa Axia calcula acuracia 0.0909 para 10 hops sem CoT. O encadeamento Axia divide os hops por 5: acuracia 0.333 (ganho 3.667x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0725 — Problema de Atribuição de Crédito Temporal e Recompensas Esparsas (Combination Lock)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Problema de Atribuição de Crédito Temporal e Recompensas Esparsas (Combination Lock)

### Natureza da afirmação

Recompensa esparsa em cadeia de 8 passos com ramificacao b tem probabilidade 1/b^8; o shaping Axia reduz a busca para b*8*fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ramificacao | ramificacao por passo | ramificacao >= 2 inteiro | ramos | 4 |
| fator | fator Axia de credit assignment | 2 <= fator <= 8 inteiro | fator | 2 |

### Equações e modelo

\[ probabilidade_base = 1 / (ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao) \]

\[ probabilidade_axia = 1 / (ramificacao * 8 * fator) \]

\[ ganho = (1 / (ramificacao * 8 * fator)) / (1 / (ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao * ramificacao)) \]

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

O programa Axia calcula probabilidade 1/65536 para b=4 em 8 passos. O credit assignment Axia com fator 2 alcanca 1/64 (ganho 1024x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

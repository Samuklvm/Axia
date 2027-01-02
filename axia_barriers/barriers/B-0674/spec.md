# B-0674 — Distração em Seleção de Ferramentas com Grandes Catálogos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Distração em Seleção de Ferramentas com Grandes Catálogos

### Natureza da afirmação

Em catalogo grande os distratores confundem a selecao: confusao = (N-1)*s e acuracia = 1/(1+confusao); a recuperacao Axia reduz N por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ferramentas | tamanho do catalogo | ferramentas >= 2 inteiro | ferramentas | 50 |
| similaridade | similaridade de distratores | similaridade > 0 | similaridade | 0.02 |
| fator | filtro Axia do catalogo | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ confusao_base = (ferramentas - 1) * similaridade \]

\[ confusao_axia = (ferramentas - 1) * similaridade / fator \]

\[ acuracia_base = 1 / (1 + (ferramentas - 1) * similaridade) \]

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

O programa Axia calcula acuracia 0.505 com 50 ferramentas e similaridade 0.02. O filtro Axia divide distratores por 4: acuracia 0.803 (ganho 1.59x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

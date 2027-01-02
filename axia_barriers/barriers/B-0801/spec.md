# B-0801 — Matrizes Densas O(N^2) em BEM e Tradeoff Ordem-Custo no Método Multipolo Rápido (FMM)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Matrizes Densas O(N^2) em BEM e Tradeoff Ordem-Custo no Método Multipolo Rápido (FMM)

### Natureza da afirmação

Matrizes Densas O(N^2) em BEM e Tradeoff Ordem-Custo no Metodo Multipolo Rapido (FMM): a taxa base e a razao entre custo denso BEM O(N^2) (16 pares) e aproximacao FMM (4 pares); o mecanismo Axia reduz a taxa por fator 4 via metodo multipolo rapido e H-matrizes hierarquicas.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | custo denso BEM O(N^2) | num >= 1 inteiro | pares | 16 |
| den | aproximacao FMM | den >= 1 inteiro | pares | 4 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ taxa_base = num / den \]

\[ taxa_axia = num / (den * fator) \]

\[ ganho = taxa_base / taxa_axia \]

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

O mecanismo Axia aplica metodo multipolo rapido e H-matrizes hierarquicas, reduzindo a razao custo denso BEM O(N^2)/aproximacao FMM por fator 4 com taxa positiva e ganho 4x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

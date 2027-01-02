# B-0603 — Fragilidade de Embeddings e LM-Head sob Quantização Extrema

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Fragilidade de Embeddings e LM-Head sob Quantização Extrema

### Natureza da afirmação

Com vocabulario V e poucos niveis L no LM-head, a carga de desambiguacao e V/L; manter o LM-head em alta precisao pelo mecanismo Axia reduz a carga por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| vocab | tamanho do vocabulario | vocab >= 1 inteiro | tokens | 50000 |
| levels | niveis do LM-head base | levels > 0 | niveis | 16 |
| levels_axia | niveis do LM-head Axia | levels_axia > 0 | niveis | 256 |

### Equações e modelo

\[ carga_base = vocab / levels \]

\[ carga_axia = vocab / levels_axia \]

\[ razao_precisao = levels_axia / levels \]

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

O programa Axia calcula carga de 3125 com vocabulario 50000 e 16 niveis. O LM-head Axia com 256 niveis reduz a carga para 195.3 (ganho 16x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

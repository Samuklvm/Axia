# B-0740 — Barreira de Acesso Aleatório em Dados Comprimidos (Rank/Select / SLP / Índice FM / r-Index / Árvores de Sufixos Comprimidas / LZ77 / Grafos de Wheeler)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Acesso Aleatório em Dados Comprimidos (Rank/Select / SLP / Índice FM / r-Index / Árvores de Sufixos Comprimidas / LZ77 / Grafos de Wheeler)

### Natureza da afirmação

A busca em dados comprimidos custa espacamento/2 sem checkpoints densos; o indice Axia divide o espacamento por fator e o custo por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| tamanho | tamanho dos dados comprimidos | tamanho >= 1 inteiro | bytes | 1000000 |
| espacamento | intervalo entre checkpoints base | espacamento >= 1 inteiro | bytes | 1024 |
| fator | densidade Axia de checkpoints | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ custo_base = espacamento / 2 \]

\[ custo_axia = (espacamento / fator) / 2 \]

\[ entradas_base = tamanho / espacamento \]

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

O programa Axia calcula custo de acesso 512 bytes com espacamento 1024 (976 entradas de indice). O indice denso Axia 4x reduz o custo para 128 bytes (3906 entradas, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

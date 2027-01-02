# B-0733 — Limite de Redundância de Huffman

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Redundância de Huffman

### Natureza da afirmação

Huffman por simbolo tem redundancia proxima de p_max; o bloco Axia de fator simbolos reduz a redundancia por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p_max | probabilidade do simbolo mais provavel | 0 < p_max < 1 | probabilidade | 0.5 |
| entropia | entropia da fonte | entropia > 0 | bits/simbolo | 4.5 |
| fator | tamanho do bloco Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ redundancia_base = p_max \]

\[ redundancia_axia = p_max / fator \]

\[ comprimento_base = entropia + p_max \]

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

O programa Axia calcula redundancia 0.5 bit/simbolo com p_max=0.5 (comprimento 5.0). O bloco Axia 4x reduz a redundancia para 0.125 (comprimento 4.625, ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

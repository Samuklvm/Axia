# B-0728 — Redundância de Lempel-Ziv (em dados reais estruturados)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Redundância de Lempel-Ziv (em dados reais estruturados)

### Natureza da afirmação

LZ phrases crescem com simbolos*(1-repeticao); o dicionario gramatical Axia reduz o numero de frases por fator e eleva a compressao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| simbolos | simbolos de entrada | simbolos >= 1 inteiro | simbolos | 1000000 |
| repeticao | taxa de repeticao estruturada | 0 < repeticao < 1 | fracao | 0.7 |
| fator | reducao Axia das frases | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ frases_base = simbolos * (1 - repeticao) \]

\[ frases_axia = simbolos * (1 - repeticao) / fator \]

\[ compressao_base = simbolos / frases_base \]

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

O programa Axia calcula compressao 3.333 com 1M de simbolos e repeticao 0.7 (300000 frases). O dicionario gramatical Axia reduz as frases para 75000: compressao 13.333 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

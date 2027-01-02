# B-0173 — Misprediction de Desvio Indireto em Interpretadores de Bytecode

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Misprediction de Desvio Indireto em Interpretadores de Bytecode

### Natureza da afirmação

Misprediction de Desvio Indireto em Interpretadores de Bytecode: a taxa base e a razao entre indiretos mal previstos (18 despachos) e despachos uteis (5 despachos); o mecanismo Axia reduz a taxa por fator 16 via superinstrucoes e dispatch direto em pares.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| num | indiretos mal previstos | num >= 1 inteiro | despachos | 18 |
| den | despachos uteis | den >= 1 inteiro | despachos | 5 |
| fator | reducao Axia | 2 <= fator <= 16 inteiro | fator | 16 |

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

O mecanismo Axia aplica superinstrucoes e dispatch direto em pares, reduzindo a razao indiretos mal previstos/despachos uteis por fator 16 com taxa positiva e ganho 16x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

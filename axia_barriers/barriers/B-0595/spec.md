# B-0595 — Teto de Sensibilidade da Hessiana em Quantização (OBQ / GPTQ / AWQ)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Teto de Sensibilidade da Hessiana em Quantização (OBQ / GPTQ / AWQ)

### Natureza da afirmação

Otimizacao de quantizacao de segunda ordem so atualiza os k pesos mais sensiveis de P: a fracao coberta e min(1,k/P); o mecanismo Axia amplia k por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| total | pesos na camada | total >= 1 inteiro | pesos | 1000 |
| top_k | pesos corrigidos por OBQ base | top_k >= 1 inteiro | pesos | 50 |
| fator | ampliacao Axia do top-k | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, top_k / total) \]

\[ cobertura_axia = min(1, (top_k * fator) / total) \]

\[ erro_base = 1 - min(1, top_k / total) \]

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

O programa Axia calcula cobertura de 5% dos pesos sensiveis (50 de 1000). O top-k Axia 4x cobre 20% (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

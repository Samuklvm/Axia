# B-0601 — Barreira de Escala de Codebook em Quantização Vetorial Sub-1-Bit

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Escala de Codebook em Quantização Vetorial Sub-1-Bit

### Natureza da afirmação

Com codebook de K vetores para V vetores-alvo, a fracao representavel e min(1,K/V); o mecanismo Axia amplia o codebook por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| codebook | tamanho do codebook base | codebook >= 1 inteiro | vetores | 2 |
| alvos | vetores-alvo | alvos >= 1 inteiro | vetores | 1000000 |
| fator | ampliacao Axia do codebook | 2 <= fator <= 16 inteiro | fator | 8 |

### Equações e modelo

\[ cobertura_base = min(1, codebook / alvos) \]

\[ cobertura_axia = min(1, (codebook * fator) / alvos) \]

\[ ganho_codebook = codebook * fator \]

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

O programa Axia calcula cobertura de 0.000002 com codebook 2 para 1M de vetores. O codebook Axia 8x cobre 16 vetores (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

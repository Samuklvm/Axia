# B-0433 — Estouro de Cache de Sombreamento por Material Complexo em Visibility Buffer

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Estouro de Cache de Sombreamento por Material Complexo em Visibility Buffer

### Natureza da afirmação

Estouro de Cache de Sombreamento por Material Complexo em Visibility Buffer: a perda base e 0.28 (fracao, estouro de cache de sombreamento); o mecanismo Axia reduz a perda por fator 6 via sombreamento agrupado por material e cache, elevando a retencao de 0.72.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| perda | estouro de cache de sombreamento | 0 < perda < 1 | fracao | 0.28 |
| fator | reducao Axia da perda | 2 <= fator <= 16 inteiro | fator | 6 |

### Equações e modelo

\[ perda_base = perda \]

\[ perda_axia = perda / fator \]

\[ retencao_base = 1 - perda \]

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

O mecanismo Axia aplica sombreamento agrupado por material e cache, dividindo a perda estouro de cache de sombreamento por fator 6 e aumentando a retencao sem estourar a unidade.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

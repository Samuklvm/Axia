# B-0351 — Tradeoff Precisão-Escalabilidade em Análise de Ponteiros (Andersen / Steensgaard)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Tradeoff Precisão-Escalabilidade em Análise de Ponteiros (Andersen / Steensgaard)

### Natureza da afirmação

Tradeoff Precisao-Escalabilidade em Analise de Ponteiros (Andersen / Steensgaard): a perda base e 0.3 (fracao, tradeoff de analise de ponteiros); o mecanismo Axia reduz a perda por fator 4 via Andersen com particionamento e poda incremental, elevando a retencao de 0.7.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| perda | tradeoff de analise de ponteiros | 0 < perda < 1 | fracao | 0.3 |
| fator | reducao Axia da perda | 2 <= fator <= 16 inteiro | fator | 4 |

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

O mecanismo Axia aplica Andersen com particionamento e poda incremental, dividindo a perda tradeoff de analise de ponteiros por fator 4 e aumentando a retencao sem estourar a unidade.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0676 — Amplificação Composta de Erros em Sistemas Multiagente (p^n)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Amplificação Composta de Erros em Sistemas Multiagente (p^n)

### Natureza da afirmação

Em 8 agentes encadeados o sucesso cai como (1-p)^8; o mecanismo Axia reduz o erro por agente por fator e eleva o sucesso composto.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p | erro por agente base | 0 < p < 1 | probabilidade | 0.05 |
| fator | reducao Axia do erro por agente | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ sucesso_base = (1 - p) * (1 - p) * (1 - p) * (1 - p) * (1 - p) * (1 - p) * (1 - p) * (1 - p) \]

\[ sucesso_axia = (1 - p / fator) * (1 - p / fator) * (1 - p / fator) * (1 - p / fator) * (1 - p / fator) * (1 - p / fator) * (1 - p / fator) * (1 - p / fator) \]

\[ p_axia = p / fator \]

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

O programa Axia calcula sucesso 0.663 para 8 agentes com p=0.05. O mecanismo Axia reduz p para 0.0125: sucesso 0.904 (ganho 1.363x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0514 — Catastrophic Forgetting (Esquecimento Catastrófico)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Catastrophic Forgetting (Esquecimento Catastrófico)

### Natureza da afirmação

Depois de T passos na nova tarefa, a retencao da tarefa antiga decai geometricamente (1-plastic)^T; o mecanismo Axia reduz a plasticidade efetiva por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| desempenho_old | desempenho inicial na tarefa antiga | desempenho_old > 0 | un | 1 |
| plastic | plasticidade por passo | 0 < plastic < 100 | percentual | 15 |
| reducao | reducao Axia da plasticidade | 2 <= reducao <= 20 inteiro | divisor | 5 |

### Equações e modelo

\[ retencao_base = (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) \]

\[ retencao_axia = (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) \]

\[ old_base = desempenho_old * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) \]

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

O programa Axia calcula retencao 0.4437 apos 5 passos com plasticidade 15%. O mecanismo Axia reduz a plasticidade para 3%, mantendo retencao 0.8587 (ganho 1.935x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

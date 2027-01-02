# B-0009 — Fim da Escala de Dennard

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Fim da Escala de Dennard

### Natureza da afirmação

A escala de Dennard mantinha a densidade de potência constante porque C, V e f escalavam com o fator k. O fim da redução de tensão faz a densidade crescer como 1/k, bloqueando o aumento de frequência.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| k | fator de redução dimensional | 0 < k < 1 | — | 0.7 |
| v_scale | fator de tensão efetivo (ideal = k) | 0.5 <= v_scale <= 1.5 | — | 1.0 |
| f_scale | fator de frequência efetivo (ideal = 1/k) | 0.5 <= f_scale <= 2.0 | — | 1.0 |

### Equações e modelo

\[ area_ratio = k * k \]

\[ p_ratio = k * v_scale * v_scale * f_scale \]

\[ density_ratio = (k * v_scale * v_scale * f_scale) / (k * k) \]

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

O programa Axia calcula a área 0.49, a potência relativa 0.7 e a densidade 0.7/0.49=1.4286: com tensão estagnada em v_scale=1, a densidade excede o ideal constante (1.0) em 42.86%, forçando dark silicon. O mecanismo Axia aplica redução de tensão efetiva v_scale=k=0.7 e frequência 1/k, restaurando densidade 1.0.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

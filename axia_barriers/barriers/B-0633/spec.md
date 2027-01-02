# B-0633 — Overflow/Underflow de LogSumExp em Softmax Finito

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Overflow/Underflow de LogSumExp em Softmax Finito

### Natureza da afirmação

O gap de logits excede o alcance E do exp finito: capacidade = min(1,E/gap); o LogSumExp estavel Axia subtrai o maximo e recupera capacidade total.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| emax | alcance de exp finito (FP32) | emax > 0 | un | 88 |
| gap | gap de logits | gap > 0 | un | 200 |
| gap_normalizado | gap apos subtracao do maximo | gap_normalizado >= 0 | un | 0 |

### Equações e modelo

\[ capacidade_base = min(1, emax / gap) \]

\[ capacidade_axia = min(1, emax / (gap - gap + gap_normalizado + emax)) \]

\[ perda_base = 1 - min(1, emax / gap) \]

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

O programa Axia calcula capacidade 0.44 para gap 200 e alcance 88 (perda 56%). O LogSumExp estavel Axia normaliza o gap efetivo para 0 dentro do alcance: capacidade 1.0 (ganho 2.27x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

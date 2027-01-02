# B-0578 — Sensibilidade a Distratores Contextuais (GSM-IC)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sensibilidade a Distratores Contextuais (GSM-IC)

### Natureza da afirmação

Sentencas irrelevantes diluem a atencao: acuracia = 1/(1+alpha*d); o filtro Axia de distratores reduz d e recupera acuracia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| alpha | sensibilidade a distratores | alpha > 0 | 1/distrator | 0.1 |
| d | distratores no prompt base | d >= 0 | distratores | 20 |
| d_axia | distratores apos filtro Axia | d_axia >= 0 | distratores | 2 |

### Equações e modelo

\[ acuracia_base = 1 / (1 + alpha * d) \]

\[ acuracia_axia = 1 / (1 + alpha * d_axia) \]

\[ diluicao = alpha * d \]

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

O programa Axia calcula acuracia 0.333 com 20 distratores (alpha=0.1). O filtro Axia reduz para 2 distratores: acuracia 0.833 (ganho 2.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

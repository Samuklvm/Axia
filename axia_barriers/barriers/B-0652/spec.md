# B-0652 — Overconfidence / Miscalibration em Redes Profundas

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Overconfidence / Miscalibration em Redes Profundas

### Natureza da afirmação

Confianca acima da acuracia gera erro de calibracao ECE = conf - acc; a calibracao Axia aproxima a confianca da acuracia real.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| conf | confianca media base | 0 < conf <= 1 | probabilidade | 0.95 |
| acc | acuracia real | 0 < acc < 1 | probabilidade | 0.7 |
| conf_axia | confianca calibrada Axia | 0 < conf_axia <= 1 | probabilidade | 0.72 |

### Equações e modelo

\[ ece_base = conf - acc \]

\[ ece_axia = abs(conf_axia - acc) \]

\[ excesso_confianca = conf - acc \]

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

O programa Axia calcula ECE 0.25 com confianca 0.95 e acuracia 0.70. A calibracao Axia conf=0.72 reduz ECE para 0.02 (ganho 12.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0598 — Viés de Calibração de Dados em Quantização Pós-Treino (PTQ Overfitting)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Viés de Calibração de Dados em Quantização Pós-Treino (PTQ Overfitting)

### Natureza da afirmação

Conjunto de calibracao pequeno sobreajusta a quantizacao: erro = ref/(ref+C); ampliar a calibracao pelo mecanismo Axia reduz o erro.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| ref | escala de referencia | ref > 0 | amostras | 128 |
| calib | amostras de calibracao base | calib > 0 | amostras | 128 |
| calib_axia | amostras de calibracao Axia | calib_axia > 0 | amostras | 1024 |

### Equações e modelo

\[ erro_base = ref / (ref + calib) \]

\[ erro_axia = ref / (ref + calib_axia) \]

\[ ganho_calibracao = calib_axia / calib \]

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

O programa Axia calcula erro de calibracao 0.5 com 128 amostras. O mecanismo Axia com 1024 amostras reduz o erro para 0.111 (ganho 4.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

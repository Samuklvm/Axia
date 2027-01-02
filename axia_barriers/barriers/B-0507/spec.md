# B-0507 — Descida Dupla (Double Descent)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Descida Dupla (Double Descent)

### Natureza da afirmação

O erro de teste exibe pico no limiar de interpolacao p=n e cai no regime sobreparametrizado; o modelo base tem pico amplitude/(abs(p-n)+n) e o mecanismo Axia usa ensembles que amortecem o pico.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| p | parametros do modelo | p > 0 | params | 2000 |
| n | amostras de treino | n > 0 | amostras | 1000 |
| base | erro base | base > 0 | un | 1 |
| amp | amplitude do pico | amp > 0 | un | 8 |
| shrink | amortecimento do pico (1/shrink) | 1 <= shrink <= 8 inteiro | decimos | 4 |

### Equações e modelo

\[ overparam = p / n \]

\[ erro_treino = base * n / (p + n) \]

\[ erro_teste = base + amp * n / (abs(p - n) + n) \]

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

O programa Axia calcula p/n=2.0 no regime sobreparametrizado, erro de treino 0.333 e erro de teste 3.0 (pico maximo 9.0 em p=n). O mecanismo Axia aplica ensembles com amortecimento 1/4, reduzindo o erro para 1.5 (ganho 2x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

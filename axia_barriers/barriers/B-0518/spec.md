# B-0518 — Deriva de Representação em Replay de Memória Finita

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Deriva de Representação em Replay de Memória Finita

### Natureza da afirmação

Drift de representacao em replay finito e lr*steps*(1-replay/buffer); ampliar a janela de replay pelo mecanismo Axia reduz a taxa de drift.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| lr | taxa de aprendizado (x1e-3) | lr > 0 | escala | 1 |
| steps | passos de treino | steps > 0 | passos | 1000 |
| replay | amostras em replay | replay >= 1 | amostras | 100 |
| buffer | capacidade do buffer | buffer > replay | amostras | 1000 |
| replay_axia | replay ampliado Axia | replay_axia > 0 | amostras | 400 |

### Equações e modelo

\[ drift_base = lr / 1000 * steps * (1 - replay / buffer) \]

\[ drift_axia = lr / 1000 * steps * (1 - replay_axia / buffer) \]

\[ fator_esquecimento = 1 - replay / buffer \]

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

O programa Axia calcula drift 0.9 com buffer 1000 e replay 100. O mecanismo Axia amplia o replay para 400 amostras no mesmo buffer: drift 0.6 (ganho 1.5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

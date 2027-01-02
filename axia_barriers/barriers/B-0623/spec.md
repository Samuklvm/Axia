# B-0623 — Deriva de Estatísticas de Batch Normalization e Saturação de LayerNorm

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Deriva de Estatísticas de Batch Normalization e Saturação de LayerNorm

### Natureza da afirmação

Estatisticas de BatchNorm derivam com passos de treino: drift = rate*steps; a recalibracao Axia reduz a taxa e limita a saturacao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| rate | taxa de deriva base | rate > 0 | 1/passo | 0.05 |
| steps | passos de treino | steps >= 1 inteiro | passos | 1000 |
| rate_axia | taxa de deriva Axia | rate_axia > 0 | 1/passo | 0.01 |

### Equações e modelo

\[ drift_base = rate * steps \]

\[ drift_axia = rate_axia * steps \]

\[ saturacao_base = min(1, (rate * steps) / (rate * steps + 1)) \]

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

O programa Axia calcula drift 50 com rate 0.05 em 1000 passos (saturacao 0.98). A recalibracao Axia com rate 0.01 reduz o drift para 10 (ganho 5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

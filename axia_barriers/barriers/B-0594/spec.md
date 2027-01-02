# B-0594 — Degradação Pós-Quantização por Overtraining

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Degradação Pós-Quantização por Overtraining

### Natureza da afirmação

Pouco pre-treino deixa a degradacao pos-quantizacao alta: erro = k/pretrain; o overtraining Axia multiplica os tokens de pre-treino e reduz o erro.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| k | coeficiente de degradacao | k > 0 | nats*tokens | 100 |
| pretrain | tokens de pre-treino base | pretrain > 0 | tokens | 1000 |
| fator | overtraining Axia | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ erro_base = k / pretrain \]

\[ erro_axia = k / (pretrain * fator) \]

\[ degradacao_percentual = 100 * k / pretrain \]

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

O programa Axia calcula erro pos-quantizacao 0.1 com 1000 tokens de pre-treino (degradacao 10%). O overtraining Axia 4x reduz o erro para 0.025 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

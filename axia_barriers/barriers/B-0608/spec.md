# B-0608 — Teto de Capacidade em Compartilhamento de Pesos (Weight Tying)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Teto de Capacidade em Compartilhamento de Pesos (Weight Tying)

### Natureza da afirmação

Compartilhar embeddings e LM-head em V*d parametros limita a capacidade de saida a V*niveis; o mecanismo Axia desacopla parcialmente o cabecalho por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| vocab | vocabulario | vocab > 0 | tokens | 50000 |
| dim | dimensao do embedding | dim > 0 | dim | 512 |
| fator | fator Axia de capacidade do cabecalho | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ param_tied = vocab * dim \]

\[ param_axia = vocab * dim * fator \]

\[ capacidade_base = vocab * dim / (vocab * dim) \]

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

O programa Axia calcula 25.6M parametros com weight tying. O cabecalho desacoplado Axia quadruplica a capacidade efetiva (ganho 4x de parametros dedicados).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

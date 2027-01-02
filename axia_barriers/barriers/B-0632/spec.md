# B-0632 — Estagnação de Gradiente em BFloat16 e Erro de Arredondamento FP4/FP8/INT4

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Estagnação de Gradiente em BFloat16 e Erro de Arredondamento FP4/FP8/INT4

### Natureza da afirmação

O erro de arredondamento e inversamente proporcional aos niveis da mantissa: erro = 1/levels; o acumulador de maior precisao Axia reduz o erro.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| levels_base | niveis de mantissa BF16 (7 bits) | levels_base > 0 | niveis | 128 |
| levels_axia | niveis FP32 (23 bits) | levels_axia > 0 | niveis | 8388608 |

### Equações e modelo

\[ erro_base = 1 / levels_base \]

\[ erro_axia = 1 / levels_axia \]

\[ erro_relativo = levels_axia / levels_base \]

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

O programa Axia calcula erro de arredondamento 0.0078125 em BF16 (128 niveis). O acumulador FP32 Axia com 8388608 niveis reduz o erro para 1.19e-7 (ganho 65536x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

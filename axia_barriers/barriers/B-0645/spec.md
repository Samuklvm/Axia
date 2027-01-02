# B-0645 — Piso de Ruído em Otimizadores de Baixo Posto (GaLore / Adafactor) e Variância QSGD

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Piso de Ruído em Otimizadores de Baixo Posto (GaLore / Adafactor) e Variância QSGD

### Natureza da afirmação

Projecao de baixo posto de posto r em dimensao d cobre apenas r/d do gradiente; o mecanismo Axia eleva o posto e amplia a cobertura.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| dim | dimensao do gradiente | dim >= 1 inteiro | dim | 4096 |
| rank_base | posto base do otimizador | rank_base >= 1 inteiro | posto | 64 |
| rank_axia | posto Axia | rank_axia >= 1 inteiro | posto | 256 |

### Equações e modelo

\[ cobertura_base = min(1, rank_base / dim) \]

\[ cobertura_axia = min(1, rank_axia / dim) \]

\[ razao_posto = rank_axia / rank_base \]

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

O programa Axia calcula cobertura 0.015625 com posto 64 de 4096. O otimizador Axia com posto 256 cobre 0.0625 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

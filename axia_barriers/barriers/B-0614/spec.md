# B-0614 — Custo de Comunicação All-to-All em MoE Esparso

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Custo de Comunicação All-to-All em MoE Esparso

### Natureza da afirmação

Cada token e enviado a k especialistas remotos: volume = tokens*k*d*bytes; o agrupamento Axia por especialista reduz o trafego por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| tokens | tokens no lote | tokens >= 1 inteiro | tokens | 4096 |
| top_k | especialistas por token | top_k >= 1 inteiro | especialistas | 2 |
| dim | dimensao do token | dim >= 1 inteiro | dim | 4096 |
| bytes | bytes por elemento (FP16) | bytes > 0 | bytes | 2 |
| agrupamento | agrupamento Axia | 2 <= agrupamento <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ volume_base = tokens * top_k * dim * bytes \]

\[ volume_axia = tokens * top_k * dim * bytes / agrupamento \]

\[ volume_gb_base = tokens * top_k * dim * bytes / 1000000000 \]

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

O programa Axia calcula volume de 67.1 MB por passo all-to-all (4096 tokens, top2, dim 4096, FP16). O agrupamento Axia 4x reduz o trafego para 16.8 MB (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

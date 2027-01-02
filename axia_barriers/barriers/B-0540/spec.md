# B-0540 — Degeneração de Atenção por Saturação de Norma de Chaves e Consultas

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Degeneração de Atenção por Saturação de Norma de Chaves e Consultas

### Natureza da afirmação

Sem normalizacao, a norma de Q/K cresce por camada e os logits explodem por (growth)^L; QK-norm Axia fixa o score no nivel base.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| qk_base | score base Q.K/d | qk_base > 0 | un | 16 |
| growth_pct | crescimento da norma por camada | growth_pct > 100 | percentual | 150 |
| growth_axia_pct | crescimento com QK-norm Axia | growth_axia_pct > 0 | percentual | 100 |

### Equações e modelo

\[ score_base = qk_base \]

\[ score_explodido = qk_base * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100) \]

\[ score_axia = qk_base * (growth_axia_pct / 100) * (growth_axia_pct / 100) * (growth_axia_pct / 100) * (growth_axia_pct / 100) \]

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

O programa Axia calcula score 81 (base 16) apos 4 camadas com crescimento 150% (excesso 5.06x). QK-norm Axia mantem crescimento 100%: score 16 (ganho 5.06x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

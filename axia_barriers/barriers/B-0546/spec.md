# B-0546 — Perda de Sensibilidade Posicional Absoluta em NoPE

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Perda de Sensibilidade Posicional Absoluta em NoPE

### Natureza da afirmação

Sem codificacao posicional a sensibilidade a posicao absoluta decai com a distancia: 1/(1+pos); o mecanismo Axia injeta posicao e restaura sensibilidade unitaria.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| pos | posicao absoluta | pos > 0 | posicoes | 512 |
| ctx | comprimento do contexto | ctx > 0 | tokens | 4096 |

### Equações e modelo

\[ sens_nope = 1 / (1 + pos) \]

\[ sens_axia = 1 \]

\[ pos_relativa = pos / ctx \]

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

O programa Axia calcula sensibilidade NoPE de 0.00195 na posicao 512 (perda 99.8%). O mecanismo Axia injeta posicao relativa/absoluta e restaura sensibilidade 1.0 (ganho 513x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0615 — Descarte de Tokens em MoE (Token Dropping / Capacity Factor)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Descarte de Tokens em MoE (Token Dropping / Capacity Factor)

### Natureza da afirmação

Com fator de capacidade abaixo da carga, tokens excedentes sao descartados: queda = (load-capacity)/load; ampliar a capacidade Axia reduz o descarte.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| load | carga por especialista | load > 0 | tokens | 4 |
| capacity | capacidade base | capacity > 0 | tokens | 2 |
| capacity_axia | capacidade Axia | capacity_axia > 0 | tokens | 3 |

### Equações e modelo

\[ drop_base = max(0, load - capacity) / load \]

\[ drop_axia = max(0, load - capacity_axia) / load \]

\[ descartados_base = max(0, load - capacity) \]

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

O programa Axia descarta 50% dos tokens com carga 4 e capacidade 2 (2 tokens descartados). O mecanismo Axia eleva a capacidade para 3: descarte 25% (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

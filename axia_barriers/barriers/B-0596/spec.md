# B-0596 — Barreira de Capacidade de 1 Bit (BitNet), 1,58 Bit (Ternária), 2 Bits e 3,6 Bits por Parâmetro

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Capacidade de 1 Bit (BitNet), 1,58 Bit (Ternária), 2 Bits e 3,6 Bits por Parâmetro

### Natureza da afirmação

A capacidade representacional cresce com os niveis por peso: fracao = levels_base/levels_full; o mecanismo Axia com mais bits por peso amplia a fracao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| levels_base | niveis por peso base (1 bit) | levels_base > 0 | niveis | 2 |
| levels_axia | niveis por peso Axia (4 bits) | levels_axia > 0 | niveis | 16 |
| levels_full | niveis de referencia FP16-like | levels_full > 0 | niveis | 16 |

### Equações e modelo

\[ cap_base = levels_base / levels_full \]

\[ cap_axia = levels_axia / levels_full \]

\[ bits_ganhos = levels_axia / levels_base \]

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

O programa Axia calcula capacidade de 0.125 com 2 niveis (1 bit) contra 16 de referencia. O mecanismo Axia com 16 niveis (4 bits) atinge capacidade 1.0 (ganho 8x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

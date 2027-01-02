# B-0593 — Degradação de Cauda e Quantization Reasoning Cliff

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Degradação de Cauda e Quantization Reasoning Cliff

### Natureza da afirmação

A acuracia de raciocinio cai abaixo do limiar de bits: acc = min(1, bits/threshold); a precisao mista Axia eleva os bits efetivos e recupera a acuracia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| bits | bits efetivos base | bits > 0 | bits | 2 |
| threshold | limiar de bits para raciocinio | threshold > 0 | bits | 4 |
| bits_axia | bits efetivos Axia | bits_axia > 0 | bits | 4 |

### Equações e modelo

\[ acuracia_base = min(1, bits / threshold) \]

\[ acuracia_axia = min(1, bits_axia / threshold) \]

\[ lacuna_bits = max(0, threshold - bits) \]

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

O programa Axia calcula acuracia de 0.5 com 2 bits contra limiar 4 (lacuna 2 bits). A precisao mista Axia com 4 bits recupera acuracia 1.0 (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

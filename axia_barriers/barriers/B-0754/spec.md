# B-0754 — Desenrolamento de Fase (Phase Unwrapping)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Desenrolamento de Fase (Phase Unwrapping)

### Natureza da afirmação

Salto de fase salto acima do limite limite deixa cobertura min(1, limite/salto); o desdobramento multi-escala Axia amplia o limite por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| limite | limite de salto base | limite > 0 | rad | 3.14 |
| salto | salto de fase entre vizinhos | salto > 0 | rad | 9.42 |
| fator | ampliacao Axia do limite | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, limite / salto) \]

\[ cobertura_axia = min(1, limite * fator / salto) \]

\[ limite_axia = limite * fator \]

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

O programa Axia calcula cobertura 0.333 com limite 3.14 e salto 9.42. O desdobramento Axia 4x amplia o limite para 12.56: cobertura 1.0 (ganho 3x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

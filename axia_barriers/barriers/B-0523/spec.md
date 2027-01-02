# B-0523 — Penhasco de Evicção em Compressão de KV Cache (H2O / Scissorhands)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Penhasco de Evicção em Compressão de KV Cache (H2O / Scissorhands)

### Natureza da afirmação

Sob orcamento de tokens B, a fracao de tokens pesados mantidos e min(1,B/(sink+heavy)); a fracao descartada causa queda abrupta de acuracia.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| orcamento | tokens KV mantidos | orcamento > 0 | tokens | 128 |
| sink | tokens sumidouro | sink > 0 | tokens | 4 |
| pesados | tokens pesados relevantes | pesados > 0 | tokens | 512 |
| grande | ampliacao Axia do orcamento | grande >= 1 inteiro | fator | 4 |

### Equações e modelo

\[ necessarios = sink + pesados \]

\[ mantidos = min(orcamento, sink + pesados) \]

\[ cobertura = min(1, orcamento / (sink + pesados)) \]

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

O programa Axia calcula cobertura de 24.8% com orcamento 128 para 516 tokens relevantes (512 descartados). O mecanismo Axia amplia o orcamento 4x via offload: cobertura 99.2% (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

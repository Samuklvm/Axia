# B-0697 — Super-suavização, Super-compressão, Heterofilia, Contagem de Ciclos, 1-WL, Subgrafos, Curvatura de Ricci e Rewiring em GNNs

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Super-suavização, Super-compressão, Heterofilia, Contagem de Ciclos, 1-WL, Subgrafos, Curvatura de Ricci e Rewiring em GNNs

### Natureza da afirmação

Camadas suavizam atributos: retencao = 1/(1+camadas*alpha); o rewiring Axia reduz alpha por fator e preserva o sinal.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| camadas | camadas da GNN | camadas >= 1 inteiro | camadas | 10 |
| alpha | taxa de suavizacao base | alpha > 0 | 1/camada | 0.1 |
| fator | reducao Axia da suavizacao | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ retencao_base = 1 / (1 + camadas * alpha) \]

\[ retencao_axia = 1 / (1 + camadas * alpha / fator) \]

\[ suavizacao_base = camadas * alpha \]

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

O programa Axia calcula retencao 0.5 com 10 camadas e alpha=0.1. O rewiring Axia reduz alpha por 4: retencao 0.8 (ganho 1.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0619 — Desvanecimento e Explosão de Gradiente e Platôs Estéreis

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Desvanecimento e Explosão de Gradiente e Platôs Estéreis

### Natureza da afirmação

A taxa de contração/expansao por camada afasta o gradiente de 1: estabilidade = 1/(1+|rate-1|*layers); a normalizacao Axia aproxima rate de 1.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| rate | ganho de gradiente por camada base | rate > 0 | fator/camada | 0.9 |
| layers | profundidade | layers >= 1 inteiro | camadas | 50 |
| rate_axia | ganho de gradiente Axia | rate_axia > 0 | fator/camada | 1.0 |

### Equações e modelo

\[ estab_base = 1 / (1 + abs(rate - 1) * layers) \]

\[ estab_axia = 1 / (1 + abs(rate_axia - 1) * layers) \]

\[ desvio_base = abs(rate - 1) * layers \]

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

O programa Axia calcula estabilidade 0.1667 com rate 0.9 em 50 camadas (desvio 5). A normalizacao Axia com rate 1.0 elimina o desvio: estabilidade 1.0 (ganho 6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0622 — Quebra de Isometria Dinâmica em Redes Profundas

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Quebra de Isometria Dinâmica em Redes Profundas

### Natureza da afirmação

Cada camada desvia os valores singulares por eps: o desvio acumulado e layers*eps; a ortonormalizacao Axia reduz eps e preserva a isometria dinamica.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| layers | profundidade | layers >= 1 inteiro | camadas | 20 |
| eps | desvio base por camada | eps > 0 | desvio/camada | 0.1 |
| eps_axia | desvio Axia por camada | eps_axia > 0 | desvio/camada | 0.02 |

### Equações e modelo

\[ desvio_base = layers * eps \]

\[ desvio_axia = layers * eps_axia \]

\[ isometria_base = 1 - min(1, layers * eps) \]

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

O programa Axia calcula desvio acumulado 2.0 apos 20 camadas com eps=0.1. A ortonormalizacao Axia com eps=0.02 reduz o desvio para 0.4 (ganho 5x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0563 — Capacidade de Memória Associativa de Hopfield (0,138N)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Capacidade de Memória Associativa de Hopfield (0,138N)

### Natureza da afirmação

A capacidade classica de Hopfield e 0.138N padroes; a carga acima disso colapsa o recall, e o mecanismo Axia usa Hopfield moderno com 4x capacidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | numero de neuronios | n >= 1 inteiro | neuronios | 1024 |
| padroes | padroes armazenados | padroes >= 1 inteiro | padroes | 200 |
| escala | ampliacao Axia da capacidade | 2 <= escala <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cap_base = 138 * n / 1000 \]

\[ cap_axia = 138 * n / 1000 * escala \]

\[ carga = padroes / n \]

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

O programa Axia calcula capacidade classica de 141.3 padroes para N=1024 (carga 0.195) e recall de 0.7067 com 200 padroes. O mecanismo Axia quadruplica a capacidade: 565.2 padroes, recall 1.0 (ganho 1.415x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0662 — Lacuna de Generalização Fluida e Abstração (ARC-AGI)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Lacuna de Generalização Fluida e Abstração (ARC-AGI)

### Natureza da afirmação

Busca direta sobre cores^celulas explode como c^n; a DSL composicional Axia reduz a busca para c*n programas.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| cores | numero de cores | cores >= 2 inteiro | cores | 4 |
| celulas | celulas do grid | celulas >= 2 inteiro | celulas | 9 |
| fator | fator Axia da DSL | 2 <= fator <= 8 inteiro | fator | 2 |

### Equações e modelo

\[ busca_base = cores * cores * cores * cores * cores * cores * cores * cores * cores \]

\[ busca_axia = cores * celulas / fator \]

\[ reducao = (cores * cores * cores * cores * cores * cores * cores * cores * cores) / (cores * celulas / fator) \]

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

O programa Axia calcula 262144 programas para 4 cores em 9 celulas. A DSL composicional Axia com fator 2 busca 18 programas (reducao 14563.6x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

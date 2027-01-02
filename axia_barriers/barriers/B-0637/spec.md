# B-0637 — Explosão Combinatória de Busca de Hiperparâmetros

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Explosão Combinatória de Busca de Hiperparâmetros

### Natureza da afirmação

Busca em grade com g valores por hiperparametro e k dimensoes explode como g^k; a otimizacao bayesiana Axia explora g*k pontos.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| g | valores por hiperparametro | g >= 2 inteiro | valores | 5 |
| k | numero de hiperparametros | k >= 2 inteiro | dimensoes | 8 |

### Equações e modelo

\[ pontos_base = g * g * g * g * g * g * g * g \]

\[ pontos_axia = g * k \]

\[ reducao = (g * g * g * g * g * g * g * g) / (g * k) \]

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

O programa Axia calcula 390625 pontos de grade (5^8). A busca bayesiana Axia avalia 40 pontos (5*8): reducao 9765.6x.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

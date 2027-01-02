# B-0661 — Limite de Generalização Composicional (SCAN) e Sistemática (CFQ)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Limite de Generalização Composicional (SCAN) e Sistemática (CFQ)

### Natureza da afirmação

Generalizacao composicional cobre min(1, K/L) das composicoes de comprimento L; a gramatica composicional Axia amplia K por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| primitivas | combinacoes vistas no treino | primitivas >= 1 inteiro | combinacoes | 20 |
| comprimento | composicoes exigidas | comprimento >= 1 inteiro | composicoes | 100 |
| fator | ampliacao Axia das primitivas | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ cobertura_base = min(1, primitivas / comprimento) \]

\[ cobertura_axia = min(1, primitivas * fator / comprimento) \]

\[ lacuna_base = 1 - min(1, primitivas / comprimento) \]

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

O programa Axia calcula cobertura 0.2 com 20 primitivas para 100 composicoes. A gramatica composicional Axia amplia para 0.8 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

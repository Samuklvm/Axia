# B-0568 — Desalinhamento Lexical vs Dense em Recuperação Híbrida

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Desalinhamento Lexical vs Dense em Recuperação Híbrida

### Natureza da afirmação

Recuperacao hibrida combina lexical e densa: cobertura = 1-(1-lex)(1-dense); a fusao Axia com rerank cobre a lacuna de cada modalidade.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| lex | cobertura lexical | 0 < lex < 1 | fracao | 0.6 |
| dense | cobertura densa | 0 < dense < 1 | fracao | 0.7 |

### Equações e modelo

\[ hibrida = 1 - (1 - lex) * (1 - dense) \]

\[ lacuna_lex = 1 - lex \]

\[ lacuna_dense = 1 - dense \]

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

O programa Axia calcula cobertura hibrida 0.88 contra 0.60 apenas lexical e 0.70 apenas densa. A fusao Axia recupera 0.88 (ganho 1.467x sobre lexical).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0547 — Dependência Estrutural de Tokens Delimitadores e BOS

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Dependência Estrutural de Tokens Delimitadores e BOS

### Natureza da afirmação

Sem tokens delimitadores/BOS a acuracia cai pela dependencia estrutural: sem_bos = base*(1-dep); restaurar delimitadores pelo mecanismo Axia recupera o desempenho.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| base | acuracia com BOS | base > 0 | acuracia | 1 |
| dep | dependencia de BOS/delimitadores | 0 < dep < 100 | percentual | 35 |

### Equações e modelo

\[ com_bos = base \]

\[ sem_bos = base * (1 - dep / 100) \]

\[ perda = dep / 100 \]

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

O programa Axia calcula acuracia 0.65 sem BOS contra 1.0 com BOS (dependencia 35%). O mecanismo Axia injeta delimitadores/BOS explicitos e recupera 1.0 (ganho 1.538x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

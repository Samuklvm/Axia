# B-0691 — Ilusão de Aprendizado de Rótulos em ICL

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Ilusão de Aprendizado de Rótulos em ICL

### Natureza da afirmação

Com K exemplos e capacidade C o modelo memoriza K/(K+C); a inducao de regras Axia reduz a memorizacao por fator.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| exemplos | exemplos no contexto | exemplos >= 1 inteiro | exemplos | 400 |
| capacidade | capacidade de memorizacao | capacidade >= 1 inteiro | exemplos | 100 |
| fator | reducao Axia da memorizacao | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ memorizacao_base = exemplos / (exemplos + capacidade) \]

\[ memorizacao_axia = (exemplos / (exemplos + capacidade)) / fator \]

\[ inducao_axia = 1 - (exemplos / (exemplos + capacidade)) / fator \]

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

O programa Axia calcula memorizacao 0.8 com 400 exemplos e capacidade 100. A inducao de regras Axia reduz para 0.2 (ganho 4x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

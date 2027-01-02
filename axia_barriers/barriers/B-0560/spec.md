# B-0560 — Barreira de Paralelismo Temporal em RNNs Não-Lineares (O(T))

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Barreira de Paralelismo Temporal em RNNs Não-Lineares (O(T))

### Natureza da afirmação

Recorrencia nao linear exige T passos sequenciais; a aproximacao em blocos do mecanismo Axia reduz a profundidade sequencial por fator de bloco.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| t | comprimento temporal | t >= 1 inteiro | passos | 1024 |
| bloco | paralelismo de bloco Axia | bloco >= 1 inteiro | passos | 64 |

### Equações e modelo

\[ passos_serial = t \]

\[ passos_bloco = t / bloco \]

\[ dependencia_serial = t / t \]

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

O programa Axia calcula 1024 passos sequenciais para T=1024. O mecanismo Axia processa em blocos de 64 com 16 passos sequenciais (ganho 64x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

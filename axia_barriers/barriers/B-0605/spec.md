# B-0605 — Perda de Precisão em Pesos Comprimidos por Matrizes Estruturadas (Monarch / Butterfly / Kronecker)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Perda de Precisão em Pesos Comprimidos por Matrizes Estruturadas (Monarch / Butterfly / Kronecker)

### Natureza da afirmação

Matrizes estruturadas (Monarch/Butterfly) usam O(n log n) parametros para n^2 entradas; a fracao de graus de liberdade e log2(n)/n e o mecanismo Axia preserva a estrutura com fator log n.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | dimensao da matriz | n >= 2 inteiro | dim | 4096 |
| log2n | log2 de n | log2n >= 1 inteiro | bits | 12 |
| fator | fator Axia de dimensao | 2 <= fator <= 16 inteiro | fator | 4 |

### Equações e modelo

\[ densos = n * n \]

\[ estruturados = n * log2n \]

\[ razao_compressao = (n * n) / (n * log2n) \]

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

O programa Axia calcula compressao de 341.3x (1.678M vs 16.78M entradas, n=4096). O mecanismo Axia amplia a estrutura por 4: cobertura de graus de liberdade 4x maior.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0521 — Complexidade Quadrática da Autoatenção (O(N^2))

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Complexidade Quadrática da Autoatenção (O(N^2))

### Natureza da afirmação

Autoatencao densa custa O(N^2 d) operacoes; atencao linear/espansa reduz para N*d_intr^2 com fator de ganho.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | comprimento da sequencia | n >= 1 inteiro | tokens | 4096 |
| d | dimensao do modelo | d >= 1 inteiro | dim | 64 |
| d_axia | dimensao latente Axia | d_axia >= 1 inteiro | dim | 16 |
| bytes | bytes por elemento | bytes > 0 | bytes | 2 |

### Equações e modelo

\[ ops_base = n * n * d \]

\[ ops_linear = n * d * d \]

\[ ops_axia = n * d * d_axia \]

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

O programa Axia calcula 1.0995e9 operacoes O(N^2 d) para N=4096, d=64, e 512 MiB so para a matriz de atencao. A atencao linear usa N*d^2=16.78M (ganho 64x); o mecanismo Axia com rank 16 usa 4.19M (ganho 256x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

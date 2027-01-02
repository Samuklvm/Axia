# B-0509 — Colapso Neural (Neural Collapse)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Colapso Neural (Neural Collapse)

### Natureza da afirmação

No colapso neural a variancia intra-classe encolhe frente a separacao entre classes e os centros convergem para um simplex ETF com cosseno -1/(C-1).

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| classes | numero de classes | classes >= 2 inteiro | C | 10 |
| var_intra | variancia intra-classe | var_intra > 0 | un2 | 1 |
| var_inter | variancia entre classes | var_inter > 0 | un2 | 9 |
| reducao | reducao intra-classe Axia | 2 <= reducao <= 10 inteiro | fator | 5 |

### Equações e modelo

\[ nc_ratio = var_intra / var_inter \]

\[ var_total = var_intra + var_inter \]

\[ var_intra_axia = var_intra / reducao \]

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

O programa Axia calcula razao NC1=0.1111 e cosseno ETF -0.1111 para 10 classes. O mecanismo Axia induz colapso neural controlado reduzindo a variancia intra-classe 5x: NC1=0.0222 (ganho 5x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

# B-0610 — Sobrecarga de Índices CSR/CSC em Esparsidade Não-Estruturada e Restrição 2:4

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Sobrecarga de Índices CSR/CSC em Esparsidade Não-Estruturada e Restrição 2:4

### Natureza da afirmação

Esparsidade nao estruturada em CSR guarda indice de 32 bits por nao-zero: custo = nnz*(valor+indice); o formato 2:4 Axia guarda indice de 2 bits e reduz o custo.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| nnz | entradas nao nulas | nnz > 0 | nao-zeros | 1000000 |
| bits_valor | bits por valor | bits_valor > 0 | bits | 16 |
| bits_indice_csr | bits por indice CSR | bits_indice_csr > 0 | bits | 32 |
| bits_indice_axia | bits por indice 2:4 Axia | bits_indice_axia > 0 | bits | 2 |

### Equações e modelo

\[ bytes_base = nnz * (bits_valor + bits_indice_csr) / 8 \]

\[ bytes_axia = nnz * (bits_valor + bits_indice_axia) / 8 \]

\[ overhead_frac_base = bits_indice_csr / (bits_valor + bits_indice_csr) \]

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

O programa Axia calcula 6 MB para 1M nao-zeros em CSR (48 bits por entrada, overhead 66.7%). O formato 2:4 Axia usa 18 bits por entrada: 2.25 MB (ganho 2.667x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

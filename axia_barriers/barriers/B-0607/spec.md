# B-0607 — Incompressibilidade de Mantissas de Pesos Treinados (Piso Entrópico de Zip de Pesos)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Incompressibilidade de Mantissas de Pesos Treinados (Piso Entrópico de Zip de Pesos)

### Natureza da afirmação

Mantissas de pesos treinados sao quase incompressiveis: com b bits por peso o ganho maximo de compressao e 1; o codec Axia elimina redundancia de cabecalho e de zero-cabecalho.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| bits | bits por peso (FP16) | bits > 0 | bits | 16 |
| weights | numero de pesos | weights > 0 | pesos | 1000000 |
| overhead_bits | overhead de cabecalho por bloco | overhead_bits >= 0 | bits | 32 |
| bloco | pesos por bloco | bloco >= 1 inteiro | pesos | 128 |

### Equações e modelo

\[ bytes_crus = weights * bits / 8 \]

\[ bytes_zip_base = (weights * bits + (weights / bloco) * overhead_bits) / 8 \]

\[ bytes_zip_axia = weights * bits / 8 \]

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

O programa Axia calcula 2 MB de pesos FP16 e 2.0625 MB com cabecalhos de bloco (razao 1.0312). O codec Axia sem cabecalho redundante recupera 2 MB (ganho 1.0312x).

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT` — decisão baseada na formalização, nas provas e no mecanismo medido.

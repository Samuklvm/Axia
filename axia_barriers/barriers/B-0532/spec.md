# B-0532 — Desequilíbrio de Carga de Máscara Causal em Context Parallelism

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Desequilíbrio de Carga de Máscara Causal em Context Parallelism

### Natureza da afirmação

Com mascara causal particionada em P blocos, o ultimo bloco processa N chaves e o primeiro N/P: fator de desequilibrio 2P/(P+1); o escalonamento zigzag Axia iguala a carga.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| n | comprimento | n >= 1 inteiro | tokens | 4096 |
| procs | grau de context parallelism | procs >= 1 inteiro | blocos | 8 |

### Equações e modelo

\[ work_avg = n * n / (2 * procs) \]

\[ work_max = (n / procs) * n \]

\[ desbalanceamento = ((n / procs) * n) / (n * n / (2 * procs)) \]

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

O programa Axia calcula trabalho medio 1.048M e maximo 2.097M por bloco (desbalanceamento 2.0, ociosidade 50%). O mecanismo Axia pareia blocos leves e pesados (zigzag), igualando a carga (ganho 2x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

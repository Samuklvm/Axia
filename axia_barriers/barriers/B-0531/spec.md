# B-0531 — Razão Comunicação-Computação em Ring Attention

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Razão Comunicação-Computação em Ring Attention

### Natureza da afirmação

Em Ring Attention a razao comunicacao/computacao e (2*d*bytes*bw^-1)/(N*...)= 2*bytes*flops/(bw*N); overlap e chunking reduzem a exposicao.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| seq | comprimento total | seq >= 1 inteiro | tokens | 32768 |
| d | dimensao por cabeca | d >= 1 inteiro | dim | 64 |
| bytes | bytes por elemento | bytes > 0 | bytes | 2 |
| procs | tamanho do anel | procs >= 1 inteiro | dispositivos | 8 |
| bw_gbps | banda de rede | bw_gbps > 0 | GB/s | 25 |
| flops_tflops | computacao por GPU | flops_tflops > 0 | TFLOP/s | 100 |

### Equações e modelo

\[ comm_s = (seq * d * bytes) / (procs * bw_gbps * 1000000000) \]

\[ comp_s = (seq * seq * d) / (procs * flops_tflops * 1000000000000) \]

\[ razao = ((seq * d * bytes) / (procs * bw_gbps * 1000000000)) / ((seq * seq * d) / (procs * flops_tflops * 1000000000000)) \]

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

O programa Axia calcula comm de 21 us e computacao de 859 us por bloco (razao 0.0244). O mecanismo Axia usa all-gather coalescido e overlap, cortando a exposicao de comunicacao em 4x (razao 0.0061).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

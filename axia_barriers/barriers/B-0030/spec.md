# B-0030 — Penhasco de Latência de Swap em Disco (Major Page Fault Storm / Swap Thrashing)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Penhasco de Latência de Swap em Disco (Major Page Fault Storm / Swap Thrashing)

### Natureza da afirmação

Quando o working set W excede a RAM R, cada acesso fora da RAM gera major page fault e vai ao disco: faults=acessos*(1-R/W) e o fator de parada cresce com faults/IOPS_disco.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| work_gb | working set do modelo | work_gb > 0 | GB | 32 |
| ram_gb | RAM disponível | ram_gb > 0 | GB | 16 |
| access_ops | acessos/s pedidos | access_ops > 0 | ops/s | 100000 |
| disk_iops | capacidade de swap em disco | disk_iops > 0 | IOPS | 200 |
| ratio_axia | compressão zRAM do mecanismo Axia | ratio_axia >= 1 | — | 2 |

### Equações e modelo

\[ residente = min(1, ram_gb / work_gb) \]

\[ faults_s = access_ops * (1 - min(1, ram_gb / work_gb)) \]

\[ stall = 1 + access_ops * (1 - min(1, ram_gb / work_gb)) / disk_iops \]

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

O programa Axia calcula residente de 50%, 50000 faults/s contra 200 IOPS de disco: fator de parada 251 e vazão efetiva de apenas 398.4 ops/s. O mecanismo Axia comprime a RAM 2:1 via zRAM, cobrindo 100% do working set: 100000 ops/s (ganho 251x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

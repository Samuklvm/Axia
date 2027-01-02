# B-0025 — Thrashing de Tabela L2P em SSDs DRAM-Less sob Leitura Aleatória de Pesos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Thrashing de Tabela L2P em SSDs DRAM-Less sob Leitura Aleatória de Pesos

### Natureza da afirmação

SSDs sem DRAM mantêm a tabela de mapeamento lógico-físico (L2P) em SRAM pequena; leituras aleatórias de pesos causam misses na tabela, cada um custando latência extra e derrubando IOPS.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| cap_gb | capacidade do SSD | cap_gb > 0 | GB | 512 |
| sram_mb | SRAM disponível para L2P | sram_mb > 0 | MB | 64 |
| base_us | latência base de leitura NAND | base_us > 0 | µs | 100 |
| miss_us | penalidade por miss de L2P | miss_us > 0 | µs | 80 |
| hmb_mb | Host Memory Buffer usado pelo mecanismo Axia | hmb_mb > 0 | MB | 512 |

### Equações e modelo

\[ tabela_mb = cap_gb * 1 \]

\[ hit_rate = min(1, sram_mb / (cap_gb * 1)) \]

\[ miss_rate = 1 - min(1, sram_mb / (cap_gb * 1)) \]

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

O programa Axia calcula tabela L2P de 512 MB contra 64 MB de SRAM: hit rate de apenas 12.5%, latência efetiva de 170 µs e 5882 IOPS. O mecanismo Axia usa Host Memory Buffer de 512 MB, cobrindo 100% da tabela: latência de 100 µs e 10000 IOPS (ganho 1.7x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

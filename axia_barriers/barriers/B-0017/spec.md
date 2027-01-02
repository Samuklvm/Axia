# B-0017 — Teto de Largura de Banda Single-Channel vs Dual-Channel DRAM

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Teto de Largura de Banda Single-Channel vs Dual-Channel DRAM

### Natureza da afirmação

A largura de banda agregada de DRAM escala com o número de canais: BW = canais * largura_bytes * taxa_GT/s * eficiência. Um único canal de 64 bits impõe um teto que dois canais dobram.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| channels | canais de memória ativos | channels >= 1 inteiro | — | 1 |
| bus_bytes | largura do barramento por canal (64 bits) | bus_bytes > 0 | bytes | 8 |
| rate_gt | taxa de transferência por pino | rate_gt > 0 | GT/s | 4.8 |
| eff | eficiência do protocolo | 0 < eff <= 1 | — | 0.85 |

### Equações e modelo

\[ bw_single = channels * bus_bytes * rate_gt * eff \]

\[ bw_dual = channels * 2 * bus_bytes * rate_gt * eff \]

\[ teorico_single = channels * bus_bytes * rate_gt \]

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

O programa Axia calcula 32.64 GB/s em um canal 64-bit a 4.8 GT/s com 85% de eficiência e 65.28 GB/s em dois canais: ganho exato de 2x. O mecanismo Axia interleaça os dados em dual-channel, dobrando a banda efetiva entregue às cargas limitadas por memória.

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

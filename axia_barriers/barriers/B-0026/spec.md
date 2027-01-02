# B-0026 — Penhasco de Capacidade de Cache L3 Reduzido em APUs e CPUs de Entrada

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Penhasco de Capacidade de Cache L3 Reduzido em APUs e CPUs de Entrada

### Natureza da afirmação

A cache L3 reduzida de APUs eleva a taxa de misses para um working set fixo: hit=min(1,L3/W) e a latência média é hit*L3_lat + (1-hit)*RAM_lat, degradando o desempenho.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| work_gb | working set | work_gb > 0 | MB | 64 |
| l3_apu_gb | L3 da APU | l3_apu_gb > 0 | MB | 16 |
| l3_full_gb | L3 de CPU completa | l3_full_gb > 0 | MB | 32 |
| hit_ns | latência de acerto L3 | hit_ns > 0 | ns | 10 |
| miss_ns | latência de acesso à RAM | miss_ns > 0 | ns | 80 |
| work_axia | working set após tiling Axia | work_axia > 0 | MB | 16 |

### Equações e modelo

\[ hit_apu = min(1, l3_apu_gb / work_gb) \]

\[ lat_apu_ns = hit_ns * min(1, l3_apu_gb / work_gb) + miss_ns * (1 - min(1, l3_apu_gb / work_gb)) \]

\[ hit_full = min(1, l3_full_gb / work_gb) \]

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

O programa Axia calcula hit de 25% na APU (L3 16 MB, working set 64 MB) e latência média de 62.5 ns contra 45 ns na CPU com 32 MB: penalidade de 1.3889x. O mecanismo Axia aplica cache tiling reduzindo o working set a 16 MB, atingindo 100% de hit e 10 ns (ganho 6.25x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

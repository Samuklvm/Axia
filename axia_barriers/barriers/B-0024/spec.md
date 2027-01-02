# B-0024 — Penhasco de Desempenho Pós-Cache pSLC em SSDs TLC / QLC Econômicos

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`):**

> Penhasco de Desempenho Pós-Cache pSLC em SSDs TLC / QLC Econômicos

### Natureza da afirmação

SSDs TLC/QLC econômicos usam parte da NAND como cache pSLC rápido; após esgotar S, a escrita cai para a taxa TLC sustentada, derrubando a taxa média em arquivos grandes.

### Variáveis, domínios e unidades (SI)

| Símbolo | Significado | Domínio | Unidade | Cenário |
|---|---|---|---|---|
| file_gb | tamanho da gravação | file_gb > 0 | GB | 256 |
| slc_gb | tamanho do cache pSLC | slc_gb > 0 | GB | 64 |
| boost_mb | taxa em cache pSLC | boost_mb > 0 | MB/s | 1500 |
| tlc_mb | taxa TLC sustentada | tlc_mb > 0 | MB/s | 150 |
| slc_axia_gb | cache pSLC ampliado Axia | slc_axia_gb > 0 | GB | 128 |

### Equações e modelo

\[ tempo_boost_s = slc_gb * 1000 / boost_mb \]

\[ tempo_tlc_s = (file_gb - slc_gb) * 1000 / tlc_mb \]

\[ tempo_total_s = slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb \]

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

O programa Axia calcula 42.67 s de cache a 1500 MB/s e 1280 s em TLC a 150 MB/s: taxa média de 193.55 MB/s, apenas 12.9% do pico. O mecanismo Axia dobra o cache pSLC para 128 GB, reduzindo o tempo TLC e elevando a taxa média a 273.21 MB/s (ganho 1.4118x).

### Classificação honesta

`VERIFIED_BROKEN` — decisão baseada na formalização, nas provas e no mecanismo medido.

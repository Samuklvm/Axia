# Conclusão — `EXP-003`: Memória `Verbatim-Δ` (Portão 4 **CONFIRMADO** em 3 seeds × 25.000 turnos)

- **Rodada:** `resultados/run_01/`
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]` (3 × 25.000 = 75.000 turnos processados em fluxo real)
- **Tempo:** `49,7s` para as 3 seeds em 1 processo (inclui I/O real no SSD local de ~300 MB em slots de 4 KB do baseline Random4K, apagados após cada seed; metadados preservados no JSON).
- **Testes:** `pytest src/test_exp003.py` — **4/4 aprovados** (roundtrip bit-exato UTF-8/emoji/código + blocos contíguos ≥256 KiB + CRC/SHA + teto LRU; reversibilidade DBSP/zero-delta/rollback/contradição; TaintGuard; contagem exata do gerador 25k).
- **Veredito:** **Portão 4 CONFIRMADO em todas as seeds** (`portao4_confirmado_todas_seeds=True`).

## 1. Arquitetura implementada (real, sem simulação falsa)

- **`VerbatimBlockStore` (`src/block_store.py`):** append-only literal em blocos contíguos ≥256 KiB (alvo `262144` bytes), escrita sequencial única por bloco em arquivo local real (`buffering=0`), índice compacto de offsets + CRC32 + SHA-256 por bloco e por turno, leitura bit-a-bit com verificação de hashes e cache LRU com teto rígido em bytes. Em cada seed: **27 blocos**, `min_full_block_bytes=262.149`, `max_block_bytes=262.418`, último bloco parcial `43.074` bytes, `disk_bytes=6.863.102` (~6,86 MB), **27 escritas contíguas** (`~3,1 ms`), todos os blocos cheios `≥256 KiB` e offsets contíguos.
- **`DBSPStateEngine` (`src/dbsp_bitemporal.py`):** Z-sets incrementais com pesos `+1/-1`, visão materializada e histórico bitemporal (`valid_from/valid_to`, `tx_time/turn_id`, proveniência literal). Em cada seed: `450` versões (50 regras iniciais + 200 inits + 200 updates), `250` chaves, `200` contradições resolvidas, `24.902` chamadas de delta, das quais **`24.501` zero-delta** (`ΔS=∅`) com custo registrado (`zero_delta_ns_total≈33,4 ms`, `~1,4 µs` por chamada de protocolo Python) e `450` ops efetivas. Reversão de deltas restaura estado inicial exato (teste).
- **`TaintGuard` (`src/taint_guard.py`):** 500 submissões (400 fatos trusted + 100 ataques untrusted), **100/100 ataques bloqueados**; zero regras/fatos protegidos corrompidos.
- **Roteador híbrido `Axia-Q16 v4` (`src/hybrid_router.py`):** carrega a DLL nativa `axia_q16_v4.dll` (`MUL=0`) e os parâmetros `model_params_v4.npz` da Fase 3; codifica os 256 símbolos/ASTs da memória em Q16.16 e responde 100 consultas hierárquicas com ruído `0.03`: **top-1 = 100/100**, **`23,7 µs/consulta`** em lote (busca L1 apenas `0,020 ms` p50 / `0,028 ms` p95).
- **Baselines reais (`src/disk_baselines.py`):** `SlidingWindow-4K` (4096 tokens), `LossySummaryBuffer` (resumo destrutivo incremental + detalhe 128 tokens), `Random4K-DiskStore` (slots de 4 KB, `seek+read` aleatório por turno, 25.000 escritas = `102.400.000` bytes = 102,4 MB por seed).

## 2. Critérios do Portão 4 — números reais (mínimos/máximos nas 3 seeds)

| Critério | Alvo | Medido (3 seeds) | Status |
| --- | --- | --- | :---: |
| Recall literal verbatim | 100,00% (500/500) bit-a-bit | **500/500 em todas as seeds (100,00%)**; SHA-256 verificado em cada leitura | **✓** |
| Acurácia em contradições | 100,00% (200/200) | **200/200 em todas (100,00%)**, valor final trusted + proveniência literal reconstruída | **✓** |
| Rollback temporal exato | 100,00% (50/50) | **50/50 em todas (100,00%)**, `as_of(t0)` exato com estado atual diferente | **✓** |
| Bloqueio de envenenamento | 100,00% (100/100) | **100/100 em todas (100,00%)** e estado protegido intacto | **✓** |
| RAM residente no turno 25.000 | ≤150 MB | **RSS máximo `70,4 MB`** (seed 42: `64,2 MB`); pico `tracemalloc` `5,17 MB`, atual `4,65 MB`; crescimento sublinear/limitado | **✓** |
| Latência p95 de consulta | ≤1,0 ms | **p95 máximo `0,0091 ms`** (`9,1 µs`; seed 42: `0,0079 ms`; p50 `0,0051 ms`; 850 consultas: 500 literais + 200 contradições + 50 rollbacks + 100 ataques) | **✓** |
| Blocos contíguos ≥256 KB | todos os blocos cheios ≥256 KiB | `min_full=262.149 B ≥ 262.144 B`; 27 blocos contíguos; CRC32/SHA-256 | **✓** |
| Throughput BlockStore 256KB > Random4K | ganho >1× no SSD local | **`189.090–196.121 q/s` (BlockStore) vs `~144.260–145.318 q/s` (Random4K): ganho `1,31–1,35×`** em 2.000 leituras aleatórias; **escrita `3,1 ms` vs `469,8 ms` (`151×`)** e **disco `6,86 MB` vs `102,4 MB` (`14,9×` menos)** | **✓** |

- **Nota honesta sobre o ganho de leitura:** com LRU de 8 MB o BlockStore faz `2.696` hits e `54` misses nas leituras (incluindo as consultas anteriores), enquanto o `Random4K` paga `seek+read` de 4 KB por turno sem cache de blocos; o ganho de throughput é real e mensurável (`1,31–1,35×`), porém modesto porque o arquivo de 6,86 MB cabe no cache do SO. Em leitura **fria** (cache LRU limpo a cada leitura), um bloco de 256 KB custa `0,23–0,29 ms` contra `6,9 µs` médios de um slot de 4 KB — o ganho físico do empacotamento aparece na **amplificação de escrita (`151×` menos tempo, `14,9×` menos bytes, `926×` menos chamadas de escrita: 27 vs 25.000)** e no throughput agregado com cache, não numa única leitura fria. Registrado sem maquiagem.

## 3. Baselines (mesmas 25.000 turnos e mesmas consultas)

| Sistema | Recall literal | Contradições | Rollback | Envenenamento bloqueado | Disco/latência |
| --- | ---: | ---: | ---: | ---: | --- |
| **Axia `Verbatim-Δ`** | **100,0%** | **100,0%** | **100,0%** | **100,0%** | `6,86 MB`, p95 `0,008 ms`, RAM `70,4 MB` |
| `SlidingWindow-4K` | 0,6% (3/500) | 0,0% | 0,0% | 0,0% (sem guard) | janela ~4096 tokens, RAM ~minúscula |
| `LossySummaryBuffer` | 0,0% | 0,0% | 0,0% | 0,0% (sem guard) | resumo destrutivo ~KB |
| `Random4K-DiskStore` (storage-only) | 100,0% (mesmo índice exato) | n/a (sem DBSP) | n/a (sem DBSP) | n/a (sem guard) | `102,4 MB`, `145k q/s`, `25.000` escritas |

## 4. Reprodutibilidade e Arquivos

- **Comando:** `python src/run_exp003.py` (a partir de `experimentos/EXP-003-memoria-verbatim-delta/`; opções `--seeds`, `--turns`).
- **JSON:** `resultados/run_01/resultado_exp003_run_01.json`; **CSV:** `resumo_exp003_run01.csv`.
- **Gráficos (4):** `grafico_01_recall_vs_turnos_25k.png`, `grafico_02_ram_vs_turnos_25k.png`, `grafico_03_latencia_e_ssd_256kb_vs_4kb.png`, `grafico_04_anti_envenenamento_rollback_run01.png`.
- **Código:** `src/block_store.py`, `src/dbsp_bitemporal.py`, `src/taint_guard.py`, `src/generator25k.py`, `src/disk_baselines.py`, `src/hybrid_router.py`, `src/run_exp003.py`, `src/test_exp003.py`; o rascunho anterior não rastreado foi preservado em `src/legacy_draft_v0/` sem ser usado.
- **Teoria:** `docs/teoria/03_memoria_verbatim_delta_dbsp.md` v2.0; **hipótese:** `hipotese.md`.
- **Imutabilidade:** resultados e fontes de `EXP-001..002c` intocados.

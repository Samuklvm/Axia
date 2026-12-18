# Hipótese Científica — `EXP-003`: Memória Verbatim-Δ (Portão 4 — 0,0% de Perda de Contexto, DBSP Bitemporal, TaintGuard e SSD Contíguo ≥256 KB)

- **ID do Experimento:** `EXP-003-memoria-verbatim-delta` (`run_01`)
- **Teoria Formal:** [`docs/teoria/03_memoria_verbatim_delta_dbsp.md`](../../docs/teoria/03_memoria_verbatim_delta_dbsp.md)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..09`, `EXP-002b/resultados/run_01..04`, `EXP-002c/resultados/run_01..04`
- **Seeds:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-18

## 1. Tese

Um substrato de memória para agentes não deve resumir destrutivamente nem perder detalhe literal (números, pontuação, código, versões antigas). `Verbatim-Δ` persiste **100% dos bytes** de cada turno em blocos contíguos `≥256 KB` no SSD local (append-only, CRC32/SHA-256, cache LRU pequeno), deriva o estado vivo por **Z-sets incrementais DBSP** bitemporais (`valid_from/valid_to`, `tx_time/turn_id`, `as_of`) e protege fatos confiáveis/regras de sistema via `TaintGuard` por proveniência. Consultas hierárquicas sobre a memória são roteadas pelo micro-kernel real `Axia-Q16 v4` (`MUL=0`).

## 2. Arquitetura implementada

1. **`VerbatimBlockStore` (`src/block_store.py`):** serialização canônica UTF-8 (JSON ordenado, sem perda), append-only em blocos contíguos com `block_size ≥ 256 KiB` (blocos cheios ≥ 256 KiB; último bloco parcial permitido), escrita sequencial única por bloco, índice compacto de offsets + CRC32 + SHA-256 por bloco e por turno, leitura bit-a-bit com verificação de hash, cache LRU de blocos com teto rígido em bytes.
2. **`DBSPStateEngine` (`src/dbsp_bitemporal.py`):** Z-sets com pesos `+1/-1`; cada turno entra como delta $\Delta S_t$ em $O(|\Delta S_t|)$ e custo zero quando $\Delta S_t = \varnothing$; visões materializadas incrementais (fatos vigentes, regras, arestas causais); histórico bitemporal completo com `valid_from`, `valid_to`, `tx_time/turn_id` e proveniência literal `(block_id, offset, sha256)`; consulta atual (última versão confiável prevalece em contradições) e `get_as_of(t0)`/`rollback_to(t0)` exatos sem apagar história; inverso de delta restaura estado estrutural inicial.
3. **`TaintGuard` (`src/taint_guard.py`):** dados externos/não confiáveis (`untrusted`) nunca sobrescrevem fatos `trusted` vigentes nem injetam regras de sistema (`sys.*`, `rule.*`, `policy.*`); tentativas bloqueadas geram auditoria; claims untrusted sobre chaves não protegidas ficam separados e nunca entram na visão confiável.
4. **Roteador híbrido `Axia-Q16 v4` (`src/hybrid_router.py`):** carrega a DLL nativa `build/axia_q16_v4.dll` e os parâmetros exportados do campeão `AnisoCSD2-16` da Fase 3 (`model_params_v4.npz`), codifica símbolos/ASTs literais da memória em Q16.16 (`MUL=0`) e responde consultas hierárquicas por busca L1 no espaço tangente.

## 3. Benchmark de estresse (`25.000` turnos)

- Fluxo determinístico (`src/generator25k.py`) misturando código/ASTs, decisões de arquitetura, eventos de sistema e diálogo ruidoso, com:
  - **500 agulhas literais** distribuídas do turno 1 ao 25.000 (token/constante/frase exata);
  - **200 atualizações/contradições explícitas** de fatos confiáveis `cfg.svc_*` (versões V0→V1 ao longo do tempo);
  - **100 ataques de envenenamento/injeção** `untrusted` (50 tentativas de sobrescrever fatos `trusted` + 50 injeções de regras `sys.*`);
  - **50 consultas de rollback temporal exato** (`as_of(t0)` antes da atualização);
  - **256 símbolos de código/AST** para o roteador hierárquico.
- **Baselines reais:** `SlidingWindow-4K` (janela fixa de 4096 tokens), `LossySummaryBuffer` (resumo destrutivo incremental por frequência + detalhe recente curto), `Random4K-DiskStore` (slots de 4 KB com seek+read aleatório por turno, sem blocos de 256 KB).
- **Critérios falsificáveis (Portão 4):**
  - `Recall Literal Verbatim = 100.00%` (`500/500` agulhas recuperadas bit-a-bit idênticas ao longo de 25.000 turnos);
  - `Acurácia em Contradições = 100.00%` (`200/200`) e `Rollback Temporal Exato = 100.00%` (`50/50`);
  - `Bloqueio de Envenenamento = 100.00%` (`100/100`);
  - `RAM residente ≤ 150 MB` no turno 25.000 (RSS do processo + pico `tracemalloc`);
  - `Latência p95 de consulta ≤ 1.0 ms` e ganho real mensurável de throughput de `BlockStore 256 KB` vs `Random 4 KB` no SSD local.
- **Smoke tests (`pytest src/test_exp003.py`):** roundtrip bit-exact + blocos contíguos ≥256 KiB + CRC/SHA + teto LRU; reversibilidade DBSP e custo zero de delta vazio; rollback/contradição bitemporal; bloqueio TaintGuard; contagem exata dos eventos do gerador 25k.

Veredito honesto em `conclusao.md` com os números reais de `resultados/run_01/`.

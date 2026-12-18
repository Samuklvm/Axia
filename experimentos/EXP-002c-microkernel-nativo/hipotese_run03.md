# Hipótese — `EXP-002c run_03`: Micro-kernel v3 (`DualSparse` + `p_i` + `tau0=4.0` + AVX2 `batch=64`)

- **ID:** `EXP-002c-microkernel-nativo` (`run_03`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..08`, `EXP-002b/resultados/run_01..03`, `EXP-002c/resultados/run_01..02`
- **Data de Registro:** 2026-12-18

## 1. Motivação

A `run_02` compilou o kernel Q16.16 v7 com `ziglang cc` (`clang 22.1.8`, `-O3 -march=native -shared`), provou `0` multiplicações no fonte e no assembly e confirmou o **Portão 3** no metal: `Adapt+CF 0.7513 µs` (batch=1) e `0.3351 µs` (batch=64) contra `Euc C 2.43/2.06 µs` e `Euc PyTorch 22.8/0.57 µs`. A `run_03` atualiza o kernel para o modelo v8 (`DualSparse` + amortecimento `p_i∈{1,2}` + `tau0=4.0` + `IsoCSD-16` v8) e persegue dois alvos de metal: **`<0.60 µs/consulta` em batch=1** e **`<0.20 µs/consulta` em batch=64** no modo `Adapt+CF`.

## 2. Formulações

1. **Kernel v3 (`src/kernel_axia_q16.c`, DLL `build/axia_q16_v3.dll`):**
   - `W_in` Top-K_in e `W_core` Top-K_core armazenados como listas de índices ativos positivos/negativos (somente `K` somas/subtrações por linha; zero loop sobre zeros);
   - amortecimento diádico por coordenada `h_i + ((u_i - h_i) >> p_i)` com `p_i ∈ {1,2}` carregado por `axia_q16_load_params_v3`; `tau0 = 4.0` (`4<<16`) na parada adaptativa Δ L1;
   - `IsoCSD-16` v8 exato em CSD-2/3 (tabela de 16 escalas, 0 MUL);
   - `CoordFreeze` por coordenada (`|h_i - h_prev_i| < eta`) pula a linha/coordenada congelada; `Zero-Delta` por cache de bloco `memcmp` (até 64 consultas);
   - **Regime B (`batch=64`):** caminho AVX2 inteiro com `__m256i` (8 consultas em paralelo por registrador) usando apenas `add/sub/shift/min/max/blend` (`vpaddd`, `vpsubd`, `vpsravd`, `vpsllvd`, `vpminsd`, `vpmaxsd`, `vpblendvb`), **zero multiplicações vetoriais**; fallback escalar portátil para caudas `n % 8 != 0` e CPUs sem AVX2.
   - Compilação via `python -m ziglang cc -O3 -march=native -shared` (e `-S` para o assembly `build/kernel_axia_q16_v3.s`). O kernel v7 legado permanece em `src/kernel_axia_q16_v7_legacy.c` e continua gerando `build/axia_q16.dll`/`build/kernel_axia_q16.s` para reprodutibilidade da `run_02`.
2. **Referência exata:** `src/q16_ref_v8.py` emula bit-a-bit inteiros Q16.16 do kernel v3 (incluindo `p_i` e `tau0=4.0`).
3. **Auditoria dupla:** (i) fonte — região `BEGIN_NO_MUL_INFERENCE…END_NO_MUL_INFERENCE` com `0` caracteres `*` e `0` tokens `mul`; (ii) assembly `build/kernel_axia_q16_v3.s` — `0` instruções `mul/imul/pmul*/vpmul*`.
4. **Validação numérica (pytest):** DLL v3 vs PyTorch (hard `R=8`, incluindo `p_i=2` em todas as coordenadas) `<1e-3`; DLL v3 vs `q16_ref_v8` **bit-exata (`0.0`)** para estático, adaptativo + `CoordFreeze` e `Zero-Delta`, incluindo lote quebrado (`n=50`) para exercitar o fallback escalar.
5. **Benchmark (100.000 consultas, 1 thread, aquecimento prévio, `ctypes`):**
   - **Regime A (`batch=1`):** 100k chamadas unitárias;
   - **Regime B (`batch=64`):** blocos de 64 consultas reciclados até 100k;
   - Modos: `Euc-FP32 d=64 (C -O3)`, `Euc-FP32 d=64 (PyTorch 1T)`, `Axia-Q16 v3 (R=8)`, `Axia-Q16 v3 (Adapt+CF, ε=0.15, η=0.05)`, `Axia-Q16 v3 (Zero-Delta)`.

## 3. Critérios falsificáveis

- **Portão 3 (comparativo, mantido):** `Adapt+CF` e `Zero-Delta` batem `Euc-FP32 d=64` (C `-O3` e PyTorch 1T) em latência real (`µs/consulta`) nos dois regimes.
- **Alvos run_03 (absolutos):** `Adapt+CF < 0.60 µs/consulta` em `batch=1` **e** `< 0.20 µs/consulta` em `batch=64`.
- **Auditoria:** `0` multiplicações na fonte e no assembly; validação `<1e-3` vs PyTorch e exata vs `q16_ref_v8`; `zero_delta_hit_miss_ok`.

Veredito honesto em `conclusao_run03.md` com os números reais de `resultados/run_03/`.

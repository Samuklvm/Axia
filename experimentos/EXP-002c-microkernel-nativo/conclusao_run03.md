# Conclusão — `EXP-002c run_03`: Micro-kernel v3 (`DualSparse` + `p_i` + `tau0=4.0` + AVX2 `batch=64`) — Portão 3 **CONFIRMADO** e alvos de metal **ATINGIDOS**

- **Rodada:** `resultados/run_03/` (preserva `run_01/` e `run_02/`)
- **Data de Execução:** 2026-12-18
- **Tempo:** `25.3s`
- **Compilador:** `ziglang==0.17.1` / **clang 22.1.8**, flags `-O3 -march=native -shared`; assembly `-O3 -march=native -S`. O kernel v7 legado permanece em `src/kernel_axia_q16_v7_legacy.c` e continua gerando `build/axia_q16.dll`/`build/kernel_axia_q16.s`; o kernel v3 gera `build/axia_q16_v3.dll`/`build/kernel_axia_q16_v3.s`.
- **Testes:** `pytest src/test_exp002c.py src/test_exp002c_run02.py src/test_exp002c_run03.py` — **8/8 aprovados** (4 novos): fonte sem `*`/`mul` na região de inferência; assembly `kernel_axia_q16_v3.s` com `0` `imul/mul/pmul*/vpmul*`; DLL v3 vs PyTorch `<1e-3`; DLL vs `q16_ref_v8` **bit-exata (`0.0`)** para estático, adaptativo+`CoordFreeze`, lote quebrado (`n=50`, fallback escalar), `p_i=2` em todas as coordenadas e funções de consulta única (`static_r8_one`, `adaptive_cf_one`, `zero_delta_one`).
- **Modelo de referência:** campeão da `run_08` `Hyp-T3-SB5-Dual10-Iso16-R8` (seleção automática por maior mAP da `run_08`), treinado em `bal_b2_L8` (`seed=42`, `c=0.25`, `450` passos): `5728.16 bits = 0.6992 KB = 2.854%`, `MUL=0`, `adds_subs_R8=3552`, `fixed_adds=480`, `nnz_in=320`, `core_nnz=160`, `iso_idx=3` (`alpha=0.375`), `p_i=2` em `4/32` coordenadas (`p_damp` registrado no JSON).

## 1. O que foi feito

1. **Kernel v3 (`src/kernel_axia_q16.c`):**
   - `DualSparse`: listas de índices ativos positivos/negativos para `W_in` Top-$K_{\text{in}}$ e `W_core` Top-$K_{\text{core}}$ (apenas $K$ somas/subtrações por linha no caminho escalar);
   - amortecimento diádico por coordenada `h_i + ((u_i - h_i) >> p_i)` com `p_i ∈ {1,2}` carregado por `axia_q16_load_params_v3`; `tau0 = 4.0` (`4<<16`) na parada adaptativa $\Delta$ L1;
   - `IsoCSD-16` v8 (tabela de 16 escalas em `[0.25,1.5]`, CSD-2/3 exato, 0 MUL);
   - `CoordFreeze` por coordenada (`|h_i-h_prev,i| < eta_Q16`) e `Zero-Delta` por cache de bloco `memcmp` (até 64 consultas);
   - **consulta única (Regime A):** produto matriz-vetor ternário vetorizado em colunas com `vpsignd` (`_mm256_sign_epi32`) sobre 32 saídas em 4 registradores `__m256i` (projeção e núcleo), mais atualização vetorial de `Shift-Sat`, `clip4`, shift de amortecimento (`vpsravd`), máscaras de congelamento e parada $\Delta$;
   - **lote (`batch=64`, Regime B):** caminho AVX2 inteiro com 8 consultas em paralelo por `__m256i` (`vpaddd`, `vpsubd`, `vpabsd`, `vpsravd`, `vpsllvd`, `vpminsd`, `vpmaxsd`, `vpblendvb`), **zero multiplicações vetoriais**; fallback escalar portátil para caudas `n % 8 != 0` e CPUs sem AVX2.
2. **Referência exata:** `src/q16_ref_v8.py` emula bit-a-bit inteiros Q16.16 do kernel v3 (incluindo `p_i` e `tau0=4.0`).
3. **Auditoria dupla de `MUL=0`:**
   - **Fonte** (região `BEGIN_NO_MUL_INFERENCE…END_NO_MUL_INFERENCE`): `0` caracteres `*`, `0` tokens `mul`.
   - **Assembly (`build/kernel_axia_q16_v3.s`, 27.898 linhas):** **`0` instruções `imul/mul/pmul*/vpmul*`**; funções `axia_q16_load_params_v3`, `axia_q16_static_r8_batch`, `axia_q16_adaptive_batch`, `axia_q16_zero_delta_batch`, `axia_q16_*_one` presentes; instruções inteiras AVX2 presentes (`vpaddd=246`, `vpsubd=113`, `vpminsd=49`, `vpmaxsd=73`, `vpsravd=35`, `vpsllvd=33`, `vpblendvb=18`, `vblendvps=12`, `vpsignd=16`, `vpabsd=29`, `vpcmpgtd=26`).
4. **Validação numérica (256 consultas):**
   - DLL v3 estático R=8 vs PyTorch: erro máx. absoluto no `tangent` **`3.3438e-5 < 1e-3`** (`static_ok=True`); vs `q16_ref_v8` **`0.0` bit-exato** (`static_r8_dll_vs_q16ref_exact=True`).
   - Adaptativo + `CoordFreeze` ($\varepsilon=0.15$, $\eta=0.05$): DLL bit-a-bit igual à referência Q16 (`err=0.0`, `steps_sum=506` em ambos, `rows_full/eff` iguais, `adaptive_dll_vs_q16ref_exact=True`).
   - Zero-Delta hit/miss `1→0` com `y` idêntico (`zero_delta_hit_miss_ok=True`); Euc C vs PyTorch `1.49e-7`.
5. **Baseline justo:** `src/kernel_euc_fp32.c` (`32→64→64`, ReLU, FP32) com as mesmas flags + `Euc-FP32 d=64` PyTorch 1 thread.

## 2. Benchmark real no metal — 100.000 consultas, 1 thread, aquecimento prévio, via `ctypes`

### Regime A — Interativo (`batch = 1`, 100k chamadas unitárias)

| Modo | Média (µs/consulta) | p50 (µs) | p95 (µs) | Throughput (q/s) |
| --- | ---: | ---: | ---: | ---: |
| `Euc-FP32 d=64` (C `-O3`) | 2.4379 | 2.40 | 2.70 | 4.10×10⁵ |
| `Euc-FP32 d=64` (PyTorch 1T) | 22.0005 | 21.10 | 28.80 | 4.55×10⁴ |
| `Axia-Q16 v3` R=8 fixo | 0.5973 | 0.60 | 0.70 | 1.67×10⁶ |
| **`Axia-Q16 v3` Adaptativo + `CoordFreeze`** | **0.4460** | 0.40 | 0.50 | **2.24×10⁶** |
| **`Axia-Q16 v3` Zero-Delta** | **0.3433** | 0.30 | 0.40 | **2.91×10⁶** |

### Regime B — Lote (`batch = 64`, 100k consultas equivalentes)

| Modo | Média (µs/consulta) | p50 (µs) | p95 (µs) | Throughput (q/s) |
| --- | ---: | ---: | ---: | ---: |
| `Euc-FP32 d=64` (C `-O3`) | 2.0700 | 2.0391 | 2.2184 | 4.83×10⁵ |
| `Euc-FP32 d=64` (PyTorch 1T) | 0.5703 | 0.5469 | 0.7531 | 1.75×10⁶ |
| `Axia-Q16 v3` R=8 fixo | 0.1957 | 0.1938 | 0.1953 | 5.11×10⁶ |
| **`Axia-Q16 v3` Adaptativo + `CoordFreeze`** | **0.1110** | 0.1078 | 0.1109 | **9.01×10⁶** |
| **`Axia-Q16 v3` Zero-Delta** | **0.0446** | 0.0437 | 0.0453 | **2.24×10⁷** |

- **Adaptativo (2048 consultas via DLL):** `mean_steps=1.980`, `steps_sum=4055`, `convergência=1.0`, `rows_full=129760`, `rows_effective=103411` (`20.31%` de linhas poupadas pelo `CoordFreeze` em $\varepsilon=0.15,\eta=0.05$).
- **Zero-Delta:** `batch=1` `0` misses (`0.343 µs` hit puro); `batch=64` `1` miss no último chunk parcial (`32` consultas, pois 100000 não é múltiplo de 64) e todos os demais hits (`0.0446 µs/consulta`).
- **Ganhos vs `run_02`:** no Regime A o Adapt+CF caiu de `0.7513→0.4460 µs` (**1,68× mais rápido**, `−40,6%`), o R=8 fixo de `1.0769→0.5973` (`1,80×`) e o zero-delta de `0.3813→0.3433` (`1,11×`); no Regime B o Adapt+CF caiu de `0.3351→0.1110 µs` (**3,02× mais rápido**, `−66,9%`), o R=8 fixo de `0.7111→0.1957` (`3,63×`) e o zero-delta de `0.0724→0.0446` (`1,62×`). Os baselines Euc ficaram estáveis (`2.433→2.438`/`2.060→2.070 µs` C; `22.83→22.00`/`0.573→0.570 µs` PyTorch).
- **Ganhos vs Euc-FP32 d=64:** no Regime A o Adapt+CF é **5,47× mais rápido que Euc C** e **49,3× mais rápido que PyTorch 1T**; o zero-delta é **7,10× / 64,1×**. No Regime B o Adapt+CF é **18,6× mais rápido que Euc C** e **5,14× mais rápido que PyTorch 1T**; o zero-delta é **46,4× / 12,8×**.

## 3. Critérios falsificáveis — **Portão 3 confirmado** e alvos absolutos atingidos

| Condição | Regime A (batch=1) | Regime B (batch=64) |
| --- | :---: | :---: |
| `c_compilado == true` | ✓ (`clang 22.1.8` via `ziglang cc`) | ✓ |
| `0` multiplicações (fonte + assembly v3) | ✓ (`0`/`0`) | ✓ |
| Equivalência DLL vs PyTorch `<1e-3` | ✓ (`3.34e-5`) | ✓ |
| Equivalência DLL vs `q16_ref_v8` | ✓ (`0.0` bit-exato) | ✓ (`0.0` bit-exato) |
| Adapt+CF < `Euc-FP32` C `-O3` | ✓ (`0.446` vs `2.438 µs`) | ✓ (`0.111` vs `2.070 µs`) |
| Adapt+CF < `Euc-FP32` PyTorch 1T | ✓ (`0.446` vs `22.00 µs`) | ✓ (`0.111` vs `0.570 µs`) |
| Zero-Delta < `Euc-FP32` C / PyTorch | ✓ (`0.343` vs `2.438 / 22.00`) | ✓ (`0.0446` vs `2.070 / 0.570`) |
| **Alvo abs. Adapt+CF `<0.60 µs` (A) / `<0.20 µs` (B)** | **✓ `0.4460 µs`** | **✓ `0.1110 µs`** |
| **Portão 3 / `portao3_run03_confirmado`** | **CONFIRMADO** | **CONFIRMADO** |

**Veredito:** **Portão 3 100% VERDE e ambos os alvos de metal batidos com folga** — o micro-kernel v3 (`DualSparse` + `p_i` + `tau0=4.0` + `IsoCSD-16` v8 + `CoordFreeze` + Zero-Delta) é `0.446 µs/consulta` em batch=1 (alvo `<0.60`) e `0.111 µs/consulta` em batch=64 (alvo `<0.20`), vencendo `Euc-FP32 d=64` em ambos os regimes e implementações, com `MUL=0` comprovado no fonte e no assembly (`0` instruções `mul*`).

## 4. Reprodutibilidade e Arquivos

- **Comandos:** `python src/build_native.py` (ou `build.ps1`) e `python src/run_microkernel_run03.py` (a partir de `experimentos/EXP-002c-microkernel-nativo/`).
- **JSON:** `resultados/run_03/resultado_exp002c_run_03.json`; **CSV:** `latencia_microkernel_run03.csv`; **gráfico:** `grafico_01_latencia_metal_run03.png` (inclui comparação com `run_02`).
- **Código:** `src/kernel_axia_q16.c` (v3), `src/kernel_axia_q16_v7_legacy.c` (v7 preservado), `src/build_native.py`, `src/q16_ref_v8.py`, `src/run_microkernel_run03.py`, `src/test_exp002c_run03.py`, `build.ps1`, `Makefile`; `run_01/run_02` preservadas intactas.

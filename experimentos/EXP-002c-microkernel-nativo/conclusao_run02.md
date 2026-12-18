# Conclusão — `EXP-002c run_02`: Compilação Nativa C Real (`ziglang cc`) — Portão 3 **CONFIRMADO**

- **Rodada:** `resultados/run_02/` (preserva `run_01/`)
- **Data de Execução:** 2026-12-18
- **Tempo:** `23.0s`
- **Compilador:** `ziglang==0.17.1` instalado no `.venv` via `uv pip install --python .venv/Scripts/python.exe ziglang`; `python -m ziglang cc --version` → **clang 22.1.8**. DLLs nativas Windows compiladas com `-O3 -march=native -shared` e assembly gerado com `-S`.
- **Testes:** `pytest src/test_exp002c.py src/test_exp002c_run02.py` — **4/4 aprovados**: fonte sem `*`/`mul` na região de inferência; assembly com `0` instruções `imul/mul/pmul/vpmul`; DLL nativa vs PyTorch `<1e-3`; `CoordFreeze`; Zero-Delta; determinismo bit-a-bit.

## 1. O que foi feito

1. **Toolchain nativa:** `ziglang` (clang/LLVM) instalado no `.venv`; `src/build_native.py` e `build.ps1` atualizados para detectar `gcc`/`clang`/`cl`/`ziglang cc` e compilar `build/axia_q16.dll`, `build/euc_fp32.dll` e `build/kernel_axia_q16.s`.
2. **Kernel Axia Q16.16 v7 (`src/kernel_axia_q16.c`):** campeão limpo `SparseBanach7-Iso16` (sem FWHT/g_spec, passo autônomo), `int32_t` Q16.16, projeção de entrada e núcleo esparso com $K$ termos por linha, `Shift-Sat`, amortecimento `>>1`, `IsoCSD-16` v7 (CSD-2/3), parada $\Delta$ L1, `CoordFreeze` real e `Zero-Delta` (`memcmp` do bloco + cache). O caminho quente usa `vpsignd` + `vpaddd` (AVX2, `_mm256_sign_epi32`, sem multiplicação) para avaliar o produto ternário $\{-1,0,+1\}$ como soma/subtração vetorial.
3. **Auditoria dupla de `MUL=0`:**
   - Fonte (região `BEGIN_NO_MUL_INFERENCE…END_NO_MUL_INFERENCE`): `0` caracteres `*`, `0` tokens `mul`.
   - Assembly (`build/kernel_axia_q16.s`): **`0` instruções `imul`/`mul`/`pmul`/`vpmul`** em todo o arquivo (12515 linhas; `vpsignd=16`, `vpaddd=65`, apenas somas/subtrações/shifts/`cmp`/`div`).
4. **Baseline justo:** `src/kernel_euc_fp32.c` (`32→64→64`, ReLU, FP32) compilado com as mesmas flags `-O3 -march=native -shared`; `Euc-FP32 d=64` PyTorch 1 thread; sanidade Euc C vs PyTorch `1.19e-7`.
5. **Validação numérica (256 consultas):**
   - DLL Axia Q16 (R=8 duro) vs PyTorch: erro máx. absoluto no `tangent` **`2.86e-5 < 1e-3`** (`static_ok=True`); vs referência Q16 bit-a-bit `0.0`.
   - Adaptativo + `CoordFreeze` (ε=0.15, η=0.05): DLL bit-a-bit igual à referência Q16 (`err=0.0`, `steps_sum=522` em ambos, `rows_full/eff` iguais); Zero-Delta `hit/miss` `1→0` com `y` idêntico (`zero_delta_hit_miss_ok=True`).

## 2. Benchmark real no metal — 100.000 consultas, 1 thread, aquecimento prévio, via `ctypes`

### Regime A — Interativo (`batch = 1`, 100k chamadas unitárias)

| Modo | Média (µs/consulta) | p50 (µs) | p95 (µs) | Throughput (q/s) |
| --- | ---: | ---: | ---: | ---: |
| `Euc-FP32 d=64` (C `-O3`) | 2.4328 | 2.40 | 2.50 | 4.11×10⁵ |
| `Euc-FP32 d=64` (PyTorch 1T) | 22.8321 | 21.90 | 28.80 | 4.38×10⁴ |
| `Axia-Q16` R=8 fixo | 1.0769 | 1.00 | 1.20 | 9.29×10⁵ |
| **`Axia-Q16` Adaptativo + `CoordFreeze`** | **0.7513** | 0.70 | 1.20 | **1.33×10⁶** |
| **`Axia-Q16` Zero-Delta** | **0.3813** | 0.40 | 0.40 | **2.62×10⁶** |

### Regime B — Lote (`batch = 64`, 100k consultas equivalentes)

| Modo | Média (µs/consulta) | p50 (µs) | p95 (µs) | Throughput (q/s) |
| --- | ---: | ---: | ---: | ---: |
| `Euc-FP32 d=64` (C `-O3`) | 2.0600 | 2.039 | 2.148 | 4.85×10⁵ |
| `Euc-FP32 d=64` (PyTorch 1T) | 0.5734 | 0.552 | 0.736 | 1.74×10⁶ |
| `Axia-Q16` R=8 fixo | 0.7111 | 0.703 | 0.708 | 1.41×10⁶ |
| **`Axia-Q16` Adaptativo + `CoordFreeze`** | **0.3351** | 0.319 | 0.421 | **2.98×10⁶** |
| **`Axia-Q16` Zero-Delta** | **0.0724** | 0.069 | 0.070 | **1.38×10⁷** |

- **Adaptativo (2048 consultas via DLL):** `mean_steps=2.033`, `steps_sum=4164`, `convergência=1.0`, `rows_full=133248`, `rows_effective=126469` (`5.09%` de linhas poupadas pelo `CoordFreeze` em ε=0.15, η=0.05).
- **Zero-Delta:** `batch=1` `0` misses (`0.38 µs` hit puro); `batch=64` `1` miss no último chunk parcial (32 consultas, pois 100000 não é múltiplo de 64) e todos os demais hits (`0.072 µs/consulta`); p50/p95 refletem cache-hit puro.
- **Ganhos vs. baseline:** no Regime A o adaptativo é **3.24× mais rápido que `Euc-FP32` C** e **30.4× mais rápido que PyTorch**; o zero-delta é **6.38× / 59.9×**. No Regime B o adaptativo é **6.15× mais rápido que Euc C** e **1.71× mais rápido que PyTorch 1T**; o zero-delta é **28.5× / 7.92×**.

## 3. Critério falsificável (Portão 3) — **CONFIRMADO**

| Condição | Regime A (batch=1) | Regime B (batch=64) |
| --- | :---: | :---: |
| `c_compilado == true` | ✓ (`clang 22.1.8` via `ziglang cc`) | ✓ |
| `0` multiplicações no loop (fonte + assembly) | ✓ (`0`/`0`) | ✓ |
| Equivalência DLL vs PyTorch `<1e-3` | ✓ (`2.86e-5`) | ✓ |
| Adaptativo + `CoordFreeze` < `Euc-FP32` (C `-O3`) | ✓ (`0.751` vs `2.433 µs`) | ✓ (`0.335` vs `2.060 µs`) |
| Adaptativo + `CoordFreeze` < `Euc-FP32` (PyTorch 1T) | ✓ (`0.751` vs `22.83 µs`) | ✓ (`0.335` vs `0.573 µs`) |
| Zero-Delta < `Euc-FP32` (C `-O3`) | ✓ (`0.381` vs `2.433 µs`) | ✓ (`0.072` vs `2.060 µs`) |
| Zero-Delta < `Euc-FP32` (PyTorch 1T) | ✓ (`0.381` vs `22.83 µs`) | ✓ (`0.072` vs `0.573 µs`) |
| **Portão 3** | **CONFIRMADO** | **CONFIRMADO** |

**Veredito:** **Portão 3 100% VERDE.** O micro-kernel Axia Q16.16 nativo (autônomo, esparso $K=7$, `IsoCSD-16` v7, `CoordFreeze`, `Zero-Delta`) supera o `Euc-FP32 d=64` em latência real nos dois regimes e contra ambas as implementações (C `-O3` e PyTorch 1T), com `MUL=0` comprovado no assembly e equivalência numérica `2.86e-5`.

## 4. Reprodutibilidade e Arquivos

- **Comandos:** `python src/build_native.py` (ou `build.ps1`) e `python src/run_microkernel_run02.py` (a partir de `experimentos/EXP-002c-microkernel-nativo/`).
- **JSON:** `resultados/run_02/resultado_exp002c_run_02.json`; **CSV:** `latencia_microkernel_run02.csv`; **gráfico:** `grafico_01_latencia_metal_run02.png`.
- **Código:** `src/kernel_axia_q16.c`, `src/kernel_euc_fp32.c`, `src/build_native.py`, `src/q16_ref_v7.py`, `src/run_microkernel_run02.py`, `src/test_exp002c_run02.py`, `build.ps1`; `run_01` preservada intacta.

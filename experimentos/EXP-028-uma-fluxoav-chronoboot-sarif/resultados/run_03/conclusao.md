# EXP-028 run_03 — Vega 7 UMA real via wgpu/Vulkan + FluxoAV `.mp4` real

**Status:** confirmado localmente (`run_03`, Ryzen 5 5600GT + Radeon RX Vega 7 UMA, custo US$ 0,00; `run_01`/`run_02` preservados intactos).

## Telemetria real da GPU (`gpu_hardware_measured = True`)

- **Adaptador:** `AMD Radeon(TM) Graphics` · backend `Vulkan` · wgpu `0.33.0`
- **Driver:** `26.11.2 (AMD proprietary shader compiler)`
- **Shaders 0-MUL:** `uma_wavelut_main` e `mxfp4_wavelut_block32` compilados e despachados via wgpu/Naga; `zero_mul_wgsl = True`
- **Bit-exatidão:** `max_diff = 0` (GPU vs C/AVX2 0-MUL); MX4 GPU vs C `max_diff = 0` (`bit_exact=True`)

| Lote (n) | Vega 7 (latência / throughput) | AVX2 0-MUL (latência / throughput) | Speedup GPU/AVX2 | max_diff |
| ---: | ---: | ---: | ---: | ---: |
| `4096` | `195.6` µs / `20.94` Mops/s | `10.59` µs / `386.63` Mops/s | `0.054`× | `0` |
| `65536` | `196.4` µs / `333.69` Mops/s | `38.27` µs / `1712.46` Mops/s | `0.195`× | `0` |
| `262144` | `232.2` µs / `1128.96` Mops/s | `322.93` µs / `811.77` Mops/s | `1.391`× | `0` |

- Melhor throughput GPU: `1128.96` Mops/s; speedup máximo vs AVX2: `1.391`×.
- Em lotes pequenos (4K/64K) o custo de despacho/sincronização domina; em 256K a Vega 7 supera o AVX2 graças à LUT compartilhada em `lds_lut` (workgroup 256).

## FluxoAV `.mp4` real

- **Vídeo:** `.mp4` sintetizado com `imageio-ffmpeg` embutido (`imageio-ffmpeg`), 12 quadros a 4 fps + áudio C/G/Am 120 BPM.
- **Fovea-ΔFrame:** `cortes = [4, 8]`; keyframes `[{'indice': 0, 'timestamp': '00:00', 'delta': 0.0}, {'indice': 4, 'timestamp': '00:01', 'delta': 106.0}, {'indice': 8, 'timestamp': '00:02', 'delta': 111.0}]`; quadros extraídos `12`.
- **Áudio CIC-3 0-MUL:** BPM `120.27` (erro `0.27`), progressão `['C', 'G', 'Am']`, `mul_instructions_total = 0`.
- **Sincronizado:** `True`; proveniência `NaoConfiavel[FluxoAV]`.

**Portões:** `all_gates_ok = True`.

Artefatos: `resultado_exp028_run_03.json`, `resumo_exp028_run_02.csv` (histórico), `resumo_exp028_run_03.csv`, `exp028_vega7_real_vs_avx2.png`.

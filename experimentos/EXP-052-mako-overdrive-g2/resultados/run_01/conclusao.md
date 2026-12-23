# EXP-052 — Mako Overdrive G1/G2 (<= 1.536 MiB RSS)

- **Status:** APROVADO
- **PQ-LUT-16 Tiled (`M_TILE=64`) Vega 7:** `26.94 GFLOPs/s` (`0.02694 TOPS`), `max_diff = 0`, `0` MUL WGSL
- **PQ-LUT-16 AVX2 + Sheaf-H1 0-MUL:** `0` MUL assembly, `Sheaf-H1 = 0.014 us` (`< 1 us`)
- **KDA-DAG-WY:** `FP32 err = 7.45e-08` (`< 1e-6`), `FP64 err = 1.67e-16`, `tau_max = 4096`, swap `O(1)`
- **DCPV-3:** `0 / 100.000` falsos certificados (`cert = 88.91%`)
- **DICE + TEV-DAG:** `KL = 0.0` (`0.000`)
- **Orcamento RAM Mako:** `1502.16 MiB / 1536.0 MiB` (`<= 1,50 GiB`)

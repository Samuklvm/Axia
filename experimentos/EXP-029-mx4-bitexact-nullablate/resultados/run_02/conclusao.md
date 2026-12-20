# EXP-029 — Axia-Forge-K3.1: `MX4-BitExact-NullAblate` + `ShardStream-ExactForge`

**Status:** confirmado localmente (`run_02`, Ryzen 5 5600GT / AVX2, custo US$ 0,00; `run_01` preservado intacto via SHA-256).

## G1 — MX4 bit-exato 0-MUL

| Métrica | Valor |
| --- | ---: |
| Pares E2M1 × E4M3 (16 × 254) — erros inteiro / FP64 | `4064` / `0` / `0` |
| Pares BF16 Nibble-LUT — erros | `65.536` / `0` |
| Produtos escalares `1.000 × K=3.584` (112 blocos) — divergências | `0` |
| Blocos verificados no Super-Acumulador de Kulisch i128 (E_max − 92) | `22400` |
| `max |S_b|` / folga int32 | `88,080,384` / `24.38×` |
| Sentinela E8M0 `0xFF → QNaN` capturada | `True` |
| Instruções MUL no assembly AVX2 / WGSL | `0` / `0` |

## G2/G3/G4 — NullSpace-MoE-Abliteration bilateral (8:1)

| Método | Recusa restante | Router flip | `||W_gate ΔW||_F` | Cosseno epistêmico | Norma máx. |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Bilateral** | `0.0000%` | `0.00%` | `1.34e-15` | `1.000000` | `0.0748` |
| Naive rank-1 | `93.74%` | `0.00%` | `0.00e+00` | `0.9983` | `0.0343` |
| Naive multi-dir | `175.26%` | `9.38%` | `5.29e-15` | `0.9374` | `0.1716` |

Especialistas MXFP4 intactos: `True`; trava de norma `<= 0,15`: `True`.

## G5 — ShardStream-ExactForge

| Métrica | Valor |
| --- | ---: |
| rANS bit-exato adaptativo (modo / razão) | `order0` / `0.9947` |
| Canonicalização `-0.0 → +0.0` + roundtrip exato | `True` / `True` |
| Páginas 256 KiB alinhadas / selos BLAKE3 / tamper detectado | `True` / `True` / `True` |
| Planejador Kimi-K3.1 (93 camadas, 96 shards, 1,561 TB) — pico / teto | `45.431 GiB` / `<= 80.0 GiB` |
| Planejador — camadas / shards / total lógico / marcadores | `93` / `96` / `1.561` TB / `93` |
| Resume atômico após interrupção simulada (resumed/forged) | `2` / `1` |
| Subprocesso isolado por camada | `True` |

## Portões

`all_gates_ok = True`.

Artefatos: `resultado_exp029_run_02.json`, `resumo_exp029_run_02.csv`, `exp029_mx4_nullablate_shardstream_run_02.png`.

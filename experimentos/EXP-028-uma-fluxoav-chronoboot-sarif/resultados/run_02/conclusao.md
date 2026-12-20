# EXP-028 — `UMA-WaveLUT`, FluxoAV real, GitHub+`OraculoSARIF`, ChronoBoot e `@excelencia`

**Status:** confirmado localmente (`run_02`, Ryzen 5 5600GT, custo US$ 0,00; `run_01` preservado intacto via SHA-256).

## Resultados medidos

| Métrica | Valor |
| --- | ---: |
| UMA-WaveLUT WGSL — operadores MUL / `subgroupShuffle` / `lds_lut` | `0` / `True` / `True` |
| SPIR-V — magic `0x07230203` / header válido | `True` / `True` |
| Fallback C/AVX2 — MUL no assembly / exato / latência / throughput | `0` / `True` / `10.75 µs` / `381.2 Mops/s` |
| Telemetria GPU — medida em hardware? | `False` (honesto: sem runtime Vulkan; fallback AVX2 medido) |
| FluxoAV — BPM real / erro vs 120 BPM | `120.27` / `0.27 BPM` (<= 2,0) |
| FluxoAV — acordes / progressão | `['C', 'C', 'G', 'G', 'Am', 'Am']` / `['C', 'G', 'Am']` |
| FluxoAV DSP — MUL no assembly | `0` |
| Fovea-ΔFrame — cortes de cena detectados | `[2]` |
| ChronoBoot — cadeia / rewind / bit-exato / anel | `True` / `True` / `True` / `True` |
| ChronoBoot — latência de seek | `133.2 µs` |
| OraculoSARIF 2.1.0 — achados brutos/únicos/dedup | `6` / `5` / `1` |
| OraculoSARIF — âncoras em arquivo / `abt_blake3` (módulo `.ax` real) | `5` / `1` |
| OraculoSARIF — 5 ferramentas (SonarCloud, CodeQL, Semgrep, Bandit, Trivy) | `True` |
| `@excelencia` — 100.000 pares sRGB: FP / FN / acurácia | `0` / `0` / `100.0%` |
| `@excelencia` — LUT sRGB / MUL / DIV | `512 B` / `0` / `0` |
| Portões totais | `OK` |

## Leitura

- O shader WGSL `uma_wavelut.wgsl` não possui multiplicação, usa `subgroupShuffle` (Wave64/`ds_bpermute_b32`)
  com fallback `lds_lut`; o SPIR-V mínimo é emitido e validado; como o host não possui runtime Vulkan, o
  benchmark real é do fallback C/AVX2 0-MUL e a telemetria reporta `gpu_hardware_measured = false`.
- O FluxoAV sintetizou C maior → G maior → A menor com clicks a 120 BPM; o DSP MUL=0 detectou
  `120.27` BPM (erro `0.27`), croma de 12 notas, progressão `['C', 'G', 'Am']`
  e cortes de cena `Fovea-ΔFrame`. Dependências ausentes (`yt-dlp`/`ffmpeg`) retornam diagnóstico honesto.
- `voltar_tempo` encadeia eventos em BLAKE3 com snapshots CoW em anel, rewind bit-exato e sem ptrace.
- `OraculoSARIF` valida OASIS SARIF 2.1.0, deduplica por `primaryLocationLineHash`, ancora em BLAKE3 e gera
  obrigações LTX-Hoare; `@excelencia` atinge 0 FP e 0 FN em 100.000 pares sRGB com LUT de 512 B e 0 MUL/DIV.

Artefatos: `resultado_exp028_run_02.json`, `resumo_exp028_run_02.csv`, `exp028_uma_fluxoav_chrono_sarif_run_02.png`.

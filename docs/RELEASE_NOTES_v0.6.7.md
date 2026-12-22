# Axia / Aria Studio `v0.6.7` — Forja Anti-Crash + Ponte Híbrida `Kimi-K3.1-Pro` (`EXP-037`)

<!-- lang:pt -->
## Português (`v0.6.7`)
**Base:** `v0.6.5` (LocalForge / `EXP-035`) + `v0.6.6` (`EXP-036`) · **Experimento:** `EXP-037`

- **Forja LocalForge Anti-Crash (`13,89 GiB` UMA):** `StreamingSafetensorsReader` com `seek()` + `readinto()` em buffer fixo reutilizável (zero `mmap` de shard de 16,99 GB), decodificação 1-por-1 em `FP16` (`bases_f16`), **Watchdog de RAM total do Windows (`<= 75%`)** com `gc.collect()` + pausa cooperativa limpa e compressão limitada a `<= 4` threads (`OMP/OPENBLAS/MKL_NUM_THREADS`).
- **3-Tier `SC-SLBF-Delta` & Tier-0 Protegido (`OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED`, `--ablate off`):** Tier-0 individualizado (`cos >= 0,990`), todos os `896` especialistas `U8` MXFP4 no `SC-SLBF-Delta` (`H=8`, `K=14`, `M=578` T-CSD `r=64`, `296` cauda), trava dura `72gib` (`hot<=0,95 GiB`, `cold<=0,30 GiB`, `total<=1,20 GiB`) e tabela de reconstrução `axia-recon-v1`.
- **Motor Híbrido `Kimi-K3.1-Pro` (`axia_engine/kimi_v65_engine.py`, `kimi_k31_axpkg65`):** loop completo `69 KDA` (`KDAPagedState` double-buffer `<= 6 MiB`) + `24 Gated DSA` (`0-MUL/0-DIV`) + `Block AttnRes` + `MoE Top-K` sob demanda em `.hot`+`.cold` (pool 2 threads, BLAKE3, `RSS <= 200 MiB`), integrado à Aria Studio e validado em `EXP-037` (`3/3` gates).
<!-- /lang:pt -->

<!-- lang:en -->
## English (`v0.6.7`)
**Base:** `v0.6.5` (LocalForge / `EXP-035`) + `v0.6.6` (`EXP-036`) · **Experiment:** `EXP-037`

- **Anti-Crash LocalForge (`13.89 GiB` UMA):** `StreamingSafetensorsReader` using `seek()` + `readinto()` with reusable buffer (zero full-shard `mmap`), 1-by-1 `FP16` decoding (`bases_f16`), global Windows RAM watchdog (`<= 75%`) with `gc.collect()` + cooperative pause, and `<= 4` compression threads.
- **3-Tier `SC-SLBF-Delta` & Protected Tier-0 (`OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED`, `--ablate off`):** individual Tier-0 (`cos >= 0.990`), all `896` `U8` MXFP4 experts routed through `SC-SLBF-Delta`, hard `72gib` per-layer budget, and full `axia-recon-v1` reconstruction table.
- **Hybrid `Kimi-K3.1-Pro` Engine (`axia_engine/kimi_v65_engine.py`, `kimi_k31_axpkg65`):** `69 KDA` (`<= 6 MiB` paged double-buffer) + `24 Gated DSA` (`0-MUL/0-DIV`) + `Block AttnRes` + on-demand `MoE Top-K` over `.hot`+`.cold` (`<= 200 MiB` RSS), wired into Aria Studio and validated by `EXP-037` (`3/3` gates).
<!-- /lang:en -->

<!-- lang:zh-CN -->
## 简体中文 (`v0.6.7`)
**基础:** `v0.6.5` (LocalForge / `EXP-035`) + `v0.6.6` (`EXP-036`) · **实验:** `EXP-037`

- **防崩溃 LocalForge（`13.89 GiB` UMA）：** `StreamingSafetensorsReader` 采用 `seek()` + `readinto()` 可复用缓冲区（零大文件 `mmap`）、逐专家 `FP16` 解码、Windows 全局内存看门狗（`<= 75%`）与 `<= 4` 压缩线程限制。
- **3-Tier `SC-SLBF-Delta` 与 Tier-0 保护（`OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED`，`--ablate off`）：** Tier-0 独立压缩（`cos >= 0.990`），896 个 U8 MXFP4 专家全部进入 `SC-SLBF-Delta`，执行 `72gib` 硬预算并生成 `axia-recon-v1` 重建索引。
- **混合 `Kimi-K3.1-Pro` 引擎（`kimi_k31_axpkg65`）：** 69 层 `KDA`（`<= 6 MiB` 双缓冲）+ 24 层 `Gated DSA`（`0-MUL/0-DIV`）+ `Block AttnRes` + 按需 `MoE Top-K`（`.hot`+`.cold`，`RSS <= 200 MiB`），已接入 Aria Studio 并通过 `EXP-037`（3/3）。
<!-- /lang:zh-CN -->

<!-- lang:ja -->
## 日本語 (`v0.6.7`)
**基盤:** `v0.6.5` (LocalForge / `EXP-035`) + `v0.6.6` (`EXP-036`) · **実験:** `EXP-037`

- **クラッシュ防止 LocalForge（`13.89 GiB` UMA）：** 再利用バッファ付き `seek()` + `readinto()`（大規模 `mmap` 禁止）、1件ずつ `FP16` デコード、Windows 全体 RAM ウォッチドッグ（`<= 75%`）、圧縮スレッド上限 `<= 4`。
- **3-Tier `SC-SLBF-Delta` と Tier-0 保護（`OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED`、`--ablate off`）：** Tier-0 個別圧縮（`cos >= 0.990`）、896 個の U8 MXFP4 エキスパートを `SC-SLBF-Delta` で圧縮、`72gib` 予算上限と `axia-recon-v1` 再構築テーブルを実装。
- **ハイブリッド `Kimi-K3.1-Pro` エンジン（`kimi_k31_axpkg65`）：** 69層 `KDA`（`<= 6 MiB` ダブルバッファ）+ 24層 `Gated DSA`（`0-MUL/0-DIV`）+ `Block AttnRes` + オンデマンド `MoE Top-K`（`RSS <= 200 MiB`）を Aria Studio に統合し `EXP-037`（3/3）で検証。
<!-- /lang:ja -->

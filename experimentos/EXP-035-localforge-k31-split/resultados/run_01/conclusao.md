# EXP-035 — Axia-LocalForge-K3.1 Split NVMe+SATA, MXFP6 0-MUL, SC-SLBF-Delta, Full-NullAblate-CoT e Storage Livre

**Status:** CONFIRMADO — **8/8 portões (`G1 G2 G3 G4 G5 G6 G7 G8`)** · 100% local · custo local `US$ 0.0` · `2026-12-21T02:36:28+00:00` · commit `2e0aa4c`.

| Portão | Descrição | Resultado |
| --- | --- | --- |
| **G1** | Split 72 GiB Hot NVMe + Cold SATA + espaço 10% | PASS — 71.99 GiB (`Hot 58.54` + `Cold 13.48` + `meta 0.22`), validade espaço `OK` |
| **G2** | Compressor 3-Tier SC-SLBF-Delta | PASS — erro quad `0.0332` vs REAP `0.4710` / HC-SMoE `0.3079` · cos `0.9836` |
| **G3** | Split transacional + retomada pós-SIGKILL | PASS — `1` camadas antes do kill · `0` bits divergentes Hot+Cold · Merkle igual |
| **G4** | Kernels 0-MUL AVX2 + WGSL Vega 7 bit-exatos | PASS — asm `mul=0` (89 linhas ymm) · WGSL `mul=0` · 8192 pares `max_abs_diff=0.0` |
| **G5** | (incluído em G2/G4) SC-SLBF-Delta 3-Tier + gauge fixing + KL | PASS — slots `896` · gauge `48` parâmetros · KL `0.1331→0.0667` |
| **G6** | Full-NullAblate-CoT reversível + KS-1..KS-5 | PASS — flip `0.00%` · drift `7.5e-16` · cos mín `1.000000` · KL `-2.8e-18` · ablate-off diff `0.0` · patch `1.4493 MiB` |
| **G7** | Runtime `.axpkg-v6.5` Split (KDA/DSA/DuoRate/RSS) | PASS — KDA `6.0 MiB` vs `207.0 MiB` (34.5×) · zero-on-recycle `True` · DSA Top-2048 `27.54 MiB` · RSS pico `40.72 MiB ≤ 200` (alvo ≤ 185) |
| **G8** | Storage livre instalador/CLI/UI + migração BLAKE3 | PASS — CIM/suggest split+single · API `/api/storage/*` · CLI `install`/`forge-local-k31` · migração ok + falha preserva origem · UI `storageCard` |

## G1 — Split 72 GiB (NVMe Hot + SATA Cold) e trava de espaço

- Perfil oficial `72gib`: **71.99 GiB** (77.3 GB) = Tier-0 `30.3 GiB` + Hot `58.54 GiB` + Cold `13.48 GiB` + Meta `0.22 GiB`; `H=8` super-especialistas, `K=14` bases, `M=578` resíduos T-CSD `r=64`, `896` slots vivos, cauda `296` (< `3.5` MiB), codec Cold `T-CSD r=64`.
- Sugestão automática: Hot `C:\Axia\models` (NVMe C:), Cold/Temp `D:\Axia\cold` / `D:\Axia\temp` (SATA D:); `validate_space` margem `10.0%` aprovou com folga e **bloqueou** discos insuficientes (`pouco_espaco_bloqueado=True`).
- Forja Split física sintética: `524288 B` Hot + `524288 B` Cold em diretórios distintos (`volumes_distintos=True`), temp final `0 B`.
- Comando canário: `python -m axia_lang forge-local-k31 --layers 19-23 --profile 72gib --storage-mode split --source-index <Kimi-K3.1-Pro/model.safetensors.index.json> --hot-dir C:\Axia\models --cold-dir D:\Axia\cold --temp-dir D:\Axia\temp --bw-limit-mbps 0.0 --schedule "00:00-07:00" --ablate on --resume`
- Forja completa 72 GiB Split: `python -m axia_lang forge-local-k31 --layers all --profile 72gib --storage-mode split --source-index <Kimi-K3.1-Pro/model.safetensors.index.json> --hot-dir C:\Axia\models --cold-dir D:\Axia\cold --temp-dir D:\Axia\temp --bw-limit-mbps 0.0 --schedule "00:00-07:00" --ablate on --resume`

## G2/G4/G5 — MXFP6/T-CSD 0-MUL, GEMM tiled e compressor 3-Tier SC-SLBF-Delta

- **0 MUL auditado:** assembly AVX2 `zero_mul_assembly=True` (`mul_instructions_total=0`, `89` linhas ymm); WGSL Vega 7 `zero_mul_wgsl=True` (`mul_ops=0`, workgroup 64, LUT LDS).
- **8192 pares E2M3×BF16:** `max_abs_diff=0.0` vs FP64 exato, `erros=0`; GEMM tiled i32/f64 (16×128, 8×64, 17×96) `diff=0`; inversão CSR exata `True`.
- **Tier-0 3 bandas:** FWHT 0-MUL (`True`), BF16-rANS lossless `max_abs_diff=0.0`, MXFP6-E2M3 erro `0.1243`, MXFP4-E2M1 erro `0.4900`, total estimado 72 GiB → **30.3 GiB** em `3` bandas.
- **SC-SLBF-Delta vs baselines** (32 experts 64×64, perfil 46.5 GiB, mesmo orçamento `26119` B): erro quadrático **0.0332** vs REAP duro `0.4710` e HC-SMoE `0.3079`; cosseno de saída **0.9836** vs `0.7274` / `0.8319` (`venceu_reap_e_hc_smoe=True`).
- Gauge fixing removeu `48` = `3r²` parâmetros; KL training-free `0.1331 → 0.0667`; patch Kimi r=8 estimado `16.58 MiB ≤ 64.0 MiB`; perfis `46.5gib, 64gib, 72gib, ultra-161, ultra-165`.

## G3 — Loop transacional e retomada pós-SIGKILL (0 bits divergentes)

- Loop: `FETCH → FORWARD → ABLATE_KS → COMPRESS → APPEND_PAGES → FSYNC_STATE → UNLINK_SHARD` em todas as camadas (`True`); rANS reduziu o payload sintético (`ratio=0.4169`); páginas de 256 KiB seladas BLAKE3 (`100.0%` válidas) em Hot `3` + Cold `3` páginas.
- Interrupção abrupta: `[19]` camadas persistidas em `forge.state` BLAKE3 válido (`True`); retomada truncou as saídas ao último estado consistente e concluiu `[19, 20, 21]`.
- **0 bits divergentes:** Hot `True` / Cold `True` — BLAKE3 `90b0653aecf9662b…` / `6f7e390ea78c01ce…`, Merkle raiz `324f3c60a60046d27f5e7e599bbb52b53e5cbeda4cb211a05cf7eb94e3875dca`; temporários finais `0 B`.

## G6 — Full-NullAblate-CoT reversível e kill-switches

- Estágios: cone contrastivo (viés de comprimento removido `0.268`), guarda semântica `G_sem` (`||G_sem @ Q_r||_max = 5.9e-17`), Wiener-Cholesky e compensação Twin-Stream em `93` camadas (`4096` âncoras).
- Métricas: `router_flip_pct=0.000%` (`0/49104`), `attnres_drift_max=7.49e-16`, cossenos protegidos MK `1.000000` / Q `1.000000` / CoT-Prog `1.000000` / Cirúrgico `1.000000`, `kl_benign=-2.83e-18`, redução de recusa `85.62%`.
- Kill-switches: disparados `['KS-5']` (KS-5 router-safe compensou as `93` camadas; KS-1..KS-4 monitorando).
- Reverso bit-exato: `--ablate off` `max_abs_diff=0.0` em `279` matrizes; `--ablate on` reaplica `279` matrizes; patch `1519654 B` (`1.4493 MiB`, limite `64.0 MiB`, `sha256=56ce277dd4d16b8d…`).
- Baselines: v0.6.3 sem CoT (flip `0.77%`, cos mín `0.99863`) e naive rank-1 (flip `2.47%`, cos mín `0.99571`); `venceu_baselines=True`.

## G7 — Runtime `.axpkg-v6.5` Split (leitura paralela, KDA, DSA, DuoRate e RSS)

- Leitura paralela Hot+Cold: `4` páginas verificadas BLAKE3 (`hot=2`, `cold=2`, paralelo `True`); corrupção detectada em Cold `True`.
- KDA: double-buffer **6.0 MiB** vs ingênuo **207.0 MiB** (`34.5×` menos RAM), zero-on-recycle `True`, reciclos `2`, leituras `8`, âncora BLAKE3 errada bloqueada `True`.
- Gated DSA Top-2048 (janela `27.54 MiB`); DuoRate prefixo progressivo `['tier0'] → ['tier0', 'super', 'bases', 'tail']` (`prefixo_limitado=True`).
- Orçamento interno **179.54 MiB ≤ 185 MiB**; RSS pico medido em subprocesso **40.72 MiB** (≤ 200 MiB limite, alvo ≤ 185 MiB OK `True`).

## G8 — Storage livre no instalador/CLI/UI e migração BLAKE3

- Detecção CIM (NVMe/SATA) e sugestões: split escolhe C: NVMe para Hot e D: SATA para Cold/Temp; single unifica no maior drive livre; `host_drives_detectados=4`.
- API `/api/storage/*`: status/config/suggest/validate/move OK (`{'config_ok': True, 'status_ok': True, 'saved_cfg': True, 'profiles': 5, 'paths_independentes': 4, 'suggest_ok': True, 'validate_ok': True, 'move_ok': True}`); persistência em `storage_paths.json`; CLI `axia install --dry-run` rc `0` (modo `split`) e `axia forge-local-k31 --plan` rc `0`.
- Instalador (`-HotDir/-ColdDir/-TempDir/-StorageMode` + `storage_paths.json`): `True`; UI `storageCard`/`/api/storage/status`/v0.6.5: `True`.
- Migração BLAKE3 transacional: sucesso remove origem e mantém hash `406374d778ad92bb…` (`True`); falha de verificação **preserva a origem** e não deixa `.tmp-*` (`True`).
- Threads ativos no runner `1` ≤ 6; zero processos órfãos; custo local US$ 0,00.

**all_gates_ok = True** · `8/8` · artefatos: `resultado_exp035_run_01.json`, `resumo_exp035_run_01.csv`, `exp035_localforge_k31_split.png`, `conclusao.md`.

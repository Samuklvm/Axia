<!-- lang:pt -->
# Axia / Mako Studio `v0.6.6` — Operação Endurecimento Total

**Data:** 2026-12-21 · **Base:** `v0.6.5` (`d9553f0`, LocalForge / EXP-035 preservados) · **Experimento:** `EXP-036`

A `v0.6.6` executa o plano forense de `docs/radiografia_auditoria_v065.md`: endurece a forja
real streaming, integra o motor `0`-MUL ao chat, elimina stubs/fallbacks silenciosos e
prepara a forja local do `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` em Split `72 GiB`.

## Destaques
- **Forja real streaming `Safetensors → 3-Tier SC-SLBF-Delta → .axpkg-v6.5 Split`:** parser
  oficial `model.safetensors.index.json` (`weight_map`), `StreamingSafetensorsReader` via
  mmap/seek, `SCSLBFDelta.comprimir_streaming` em 2 passagens (sem `np.stack` de experts),
  `SurgicalTier0` vetorizado (FWHT 0-MUL/0-DIV auditado por AST), `--ablate off`
  (`off_pretrained_checkpoint`), sem fallback sintético silencioso.
- **`AsyncShardFetcher` blindado:** `with requests.get`, HTTP 206 + `Content-Range`,
  reinício do byte 0 quando o servidor ignora Range (200), HEAD obrigatório para tamanho
  ausente, retry exponencial, token `HF_TOKEN` opcional via DPAPI/ambiente (nunca logado).
- **Páginas 256 KiB com cabeçalho `<II>`:** qualquer resto fecha alinhado; `--resume`
  recalcula BLAKE3 de todas as páginas registradas, detecta corrupção e refaz; manifesto
  relocável atualizado por `move_cartridge_verified()` (com restauração de backup).
- **`MX4Engine` integrado ao chat:** `LLMBridgeRuntime` alterna entre `llama_gguf`
  (Dolphin 1.5B, rotulado ~1,2 GB) e `axia_mx4_0mul` (cartucho AXK3, kernel 0-MUL,
  RSS ≤ 200 MiB), com `ThreadPoolExecutor(max_workers=2)` fixo, file handle persistente,
  KV `float16` (opção memmap em disco), `GatedDSATop2048` 0-MUL por shift-add exato,
  `KDA` com comprimento explícito (preserva `0x00` finais), `DuoRate` absoluto e medição
  real sequencial vs. paralela.
- **Concorrência/streaming/estado:** lock do Portal liberado durante inferência
  (`portal_io_window`), servidor limitado a 16 workers, SSE token-a-token real com
  cancelamento, DBSP persistente em `.mako/desktop/dbsp_ops.jsonl` (reidratado no boot),
  anexos incorporados/persistidos, ChronoBoot valida `snapshot_digest` e restaura DBSP.
- **Fim dos stubs:** `/api/forge/trigger` inicia job real assíncrono (`/api/forge/job`),
  Sub-Makos executam verificador real, Duet tick/rotinas executam ações locais, Detecção
  CIM NVMe/SATA corrigida (`Get-Partition -DiskNumber`), `Axia-Mesh` com rate-limit/lockout
  e identidade X25519 persistida no DPAPI, GitHub Device Flow sem placeholder, HF token no
  cofre, RepoEngineer com geração de plano/patch via LLM local (opt-in), `axia ui` aponta
  para o Portal real, busca/paleta corrigida e fachadas Google/Mimi/Sandbox removidas.

## Provas (`EXP-036`)
- **G1:** forja real do `model.safetensors` local do Qwen2.5-0.5B via pipeline streaming,
  roundtrip BLAKE3, detecção de corrupção no `--resume`, RAM controlada e schema inválido
  rejeitado sem fallback sintético.
- **G2:** chat real via backend da Mako com motor `axia_mx4_0mul` em subprocesso limpo,
  RSS ≤ 200 MiB, pool fixo ≤ 2 threads, `GatedDSA` 0-MUL, `KDA` binário.
- **G3:** `/api/status` responsivo durante inferência, DBSP sobrevive a restart, Mesh
  bloqueia força bruta após 5 tentativas com fingerprint persistente e CIM real detecta
  `C:` NVMe + `D:/E:/F:` SATA sem fallback.
- **Suíte completa:** `scripts/run_all_tests.py` 100% verde com contagem de warnings.

## Escopo `0`-MUL (honesto)
- `0` MUL / `0` DIV nos kernels atuais (MX4, MX6/T-CSD, Gen-6, FluxoAV, QTPDA, UMA, PolyΔ)
  e WGSL; kernels legados Q16 v6 (`EXP-002c`) e Engine AVX2 (`EXP-016`) têm DIV reais
  reportados separadamente.
- O chat `llama_gguf` **não é** 0-MUL (llama.cpp padrão); o motor `axia_mx4_0mul` é 0-MUL
  nos kernels MX4Native, com atenção/RMSNorm/RoPE/amostragem em NumPy host.
- `EXP-035` permanece histórico e intacto; `EXP-036` documenta as novas provas.

Compatibilidade preservada: `forge-local-k31`, kernels `MXFP6/T-CSD`, token `Hugging Face` no cofre DPAPI.

**SHA-256 agregado histórico (`EXP-001..031`, run_01+run_02):** inalterado
`7db231a6df57d1fef7028317966fc6152330eb3bcc5dd84881145aed037703a6`.
<!-- /lang:pt -->

<!-- lang:en -->
# Axia / Mako Studio `v0.6.6` — Total Hardening Operation

**Date:** 2026-12-21 · **Base:** `v0.6.5` (`d9553f0`, LocalForge / EXP-035 preserved) · **Experiment:** `EXP-036`

`v0.6.6` executes the forensic plan from `docs/radiografia_auditoria_v065.md`: hardens the
real streaming forge, integrates the 0-MUL engine into chat, removes stubs and silent
fallbacks, and prepares the local `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` 72 GiB Split forge.

## Highlights
- **Real streaming forge `Safetensors → 3-Tier SC-SLBF-Delta → .axpkg-v6.5 Split`:** official
  `model.safetensors.index.json` parser (`weight_map`), mmap/seek `StreamingSafetensorsReader`,
  2-pass `SCSLBFDelta.comprimir_streaming` (no expert `np.stack`), vectorized `SurgicalTier0`
  with AST-audited 0-MUL/0-DIV FWHT, `--ablate off` (`off_pretrained_checkpoint`), and no
  silent synthetic fallback.
- **Hardened `AsyncShardFetcher`:** `with requests.get`, HTTP 206 + `Content-Range`, byte-0
  restart when the server ignores Range (200), mandatory HEAD size when missing, exponential
  retry, optional `HF_TOKEN` via DPAPI/environment (never logged).
- **256 KiB `<II>` pages:** every remainder aligns; `--resume` recomputes BLAKE3 for every
  recorded page, detects corruption and re-forges; relocatable manifest updated by
  `move_cartridge_verified()` with backup restoration.
- **`MX4Engine` integrated into chat:** `LLMBridgeRuntime` switches between `llama_gguf`
  (Dolphin 1.5B, honestly labelled ~1.2 GB) and `axia_mx4_0mul` (AXK3 cartridge, 0-MUL
  kernel, RSS ≤ 200 MiB), fixed `ThreadPoolExecutor(max_workers=2)`, persistent file handle,
  `float16` KV (optional disk memmap), exact shift-add 0-MUL `GatedDSATop2048`, explicit
  length `KDA` (preserves trailing `0x00`), absolute `DuoRate`, real sequential vs parallel
  measurement.
- **Concurrency/streaming/state:** Portal lock released during inference (`portal_io_window`),
  16-worker server cap, real token-by-token SSE with cancellation, persistent DBSP in
  `.mako/desktop/dbsp_ops.jsonl` (rehydrated on boot), attachments incorporated/persisted,
  ChronoBoot validates `snapshot_digest` and restores DBSP.
- **No more stubs:** `/api/forge/trigger` starts a real async job (`/api/forge/job`), Sub-Makos
  run a real verifier, Duet tick/routines execute local actions, CIM NVMe/SATA detection fixed
  (`Get-Partition -DiskNumber`), `Axia-Mesh` rate-limit/lockout and X25519 identity persisted
  in DPAPI, GitHub Device Flow without placeholder, HF token in vault, RepoEngineer local-LLM
  plan/patch generation (opt-in), `axia ui` points to the real Portal, search/palette contract
  fixed, Google/Mimi/Sandbox façades removed.

## Evidence (`EXP-036`)
- **G1:** real local Qwen2.5-0.5B `.safetensors` forge through the streaming pipeline, BLAKE3
  roundtrip, injected-corruption detection on `--resume`, bounded RAM, invalid schema rejected.
- **G2:** real Mako backend chat with `axia_mx4_0mul` in a clean subprocess, RSS ≤ 200 MiB,
  fixed pool ≤ 2 threads, 0-MUL `GatedDSA`, binary `KDA`.
- **G3:** `/api/status` responsive during inference, DBSP survives restart, Mesh locks out
  brute force after 5 attempts with persistent fingerprint, real CIM detects `C:` NVMe +
  `D:/E:/F:` SATA without fallback.
- **Full suite:** `scripts/run_all_tests.py` 100% green with warning count.

## Honest 0-MUL scope
- 0 MUL / 0 DIV in current kernels (MX4, MX6/T-CSD, Gen-6, FluxoAV, QTPDA, UMA, PolyΔ) and
  WGSL; legacy Q16 v6 (`EXP-002c`) and Engine AVX2 (`EXP-016`) DIV counts are reported
  separately.
- `llama_gguf` chat is **not** 0-MUL; `axia_mx4_0mul` is 0-MUL in MX4Native kernels, with
  attention/RMSNorm/RoPE/sampling in host NumPy.

**Historical aggregate SHA-256 (`EXP-001..031`, run_01+run_02):** unchanged
`7db231a6df57d1fef7028317966fc6152330eb3bcc5dd84881145aed037703a6`.
<!-- /lang:en -->

<!-- lang:zh-CN -->
# Axia / Mako Studio `v0.6.6` — 全面加固行动

**日期：** 2026-12-21 · **基线：** `v0.6.5` (`d9553f0`，LocalForge / EXP-035 保留) · **实验：** `EXP-036`

`v0.6.6` 执行 `docs/radiografia_auditoria_v065.md` 的取证计划：加固真实流式锻造、将
0-MUL 引擎集成到聊天、消除桩与静默回退，并为本地 72 GiB Split 锻造
`OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` 做准备。

## 要点
- **真实流式 `Safetensors → 3-Tier SC-SLBF-Delta → .axpkg-v6.5 Split`：** 官方
  `model.safetensors.index.json`（`weight_map`）、mmap/seek `StreamingSafetensorsReader`、
  两遍 `SCSLBFDelta.comprimir_streaming`（不 `np.stack` 专家）、向量化 `SurgicalTier0`
  （AST 审计 FWHT 0-MUL/0-DIV）、`--ablate off`、无静默合成回退。
- **加固的 `AsyncShardFetcher`：** `with requests.get`、HTTP 206 + `Content-Range`、
  服务器忽略 Range 时从 0 重下、缺失大小必须 HEAD、指数重试、可选 DPAPI/环境 `HF_TOKEN`。
- **256 KiB `<II>` 页：** 任意余数均对齐；`--resume` 重算所有已记录页 BLAKE3，检测损坏并重做；
  可迁移清单由 `move_cartridge_verified()` 自动更新并恢复备份。
- **`MX4Engine` 集成聊天：** `LLMBridgeRuntime` 在 `llama_gguf`（Dolphin 1.5B，约 1.2 GB）
  与 `axia_mx4_0mul`（AXK3 卡带、0-MUL 内核、RSS ≤ 200 MiB）间切换；固定 2 线程池、持久文件句柄、
  `float16` KV（可磁盘 memmap）、精确 shift-add 0-MUL `GatedDSATop2048`、显式长度 `KDA`、
  绝对 `DuoRate`、真实串行/并行测量。
- **并发/流式/状态：** 推理期间释放 Portal 锁、16 worker 上限、真实逐 token SSE 与取消、
  DBSP 持久化（启动重放）、附件纳入/持久化、ChronoBoot 校验 `snapshot_digest` 并恢复 DBSP。
- **消除桩：** `/api/forge/trigger` 启动真实异步任务（`/api/forge/job`）、子 Mako 运行真实校验、
  Duet 定时/例程执行本地动作、CIM NVMe/SATA 检测修复、`Axia-Mesh` 限速/锁定与 DPAPI 持久身份、
  GitHub Device Flow 去除占位符、HF token 入保险库、RepoEngineer 本地 LLM 计划/补丁（可选）、
  `axia ui` 指向真实 Portal、搜索/面板契约修复、移除 Google/Mimi/Sandbox 门面。

## 证据（`EXP-036`）
- **G1：** 本地 Qwen2.5-0.5B 真实 `.safetensors` 流式锻造、BLAKE3 往返、`--resume` 注入损坏检测、
  RAM 有界、无效 schema 被拒绝。
- **G2：** 干净子进程通过 Mako 后端使用 `axia_mx4_0mul` 聊天，RSS ≤ 200 MiB、固定池 ≤ 2 线程、
  0-MUL `GatedDSA`、二进制 `KDA`。
- **G3：** 推理期间 `/api/status` 快速响应、DBSP 重启存活、Mesh 5 次失败后锁定且指纹持久、
  真实 CIM 检测 `C:` NVMe + `D:/E:/F:` SATA。
- **完整测试：** `scripts/run_all_tests.py` 100% 通过并统计 warnings。

## 诚实的 0-MUL 范围
- 当前内核（MX4、MX6/T-CSD、Gen-6、FluxoAV、QTPDA、UMA、PolyΔ）与 WGSL 为 0 MUL / 0 DIV；
  旧版 Q16 v6（`EXP-002c`）与 Engine AVX2（`EXP-016`）的 DIV 单独如实报告。
- `llama_gguf` 聊天**不是** 0-MUL；`axia_mx4_0mul` 在 MX4Native 内核上为 0-MUL，注意力/RMSNorm/RoPE/采样在主机 NumPy 中。

**历史聚合 SHA-256（`EXP-001..031`）：** 未变
`7db231a6df57d1fef7028317966fc6152330eb3bcc5dd84881145aed037703a6`。
<!-- /lang:zh-CN -->

<!-- lang:ja -->
# Axia / Mako Studio `v0.6.6` — 全面硬化作戦

**日付：** 2026-12-21 · **ベース：** `v0.6.5` (`d9553f0`、LocalForge / EXP-035 継承) · **実験：** `EXP-036`

`v0.6.6` は `docs/radiografia_auditoria_v065.md` のフォレンジック計画を実行し、実ストリーミング
フォージを強化、0-MUL エンジンをチャットへ統合、スタブと暗黙フォールバックを排除し、
`OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` の 72 GiB Split ローカルフォージを準備します。

## ハイライト
- **実ストリーミング `Safetensors → 3-Tier SC-SLBF-Delta → .axpkg-v6.5 Split`：** 公式
  `model.safetensors.index.json`（`weight_map`）、mmap/seek `StreamingSafetensorsReader`、
  2 パス `SCSLBFDelta.comprimir_streaming`（エキスパートの `np.stack` なし）、ベクトル化
  `SurgicalTier0`（AST 監査 0-MUL/0-DIV FWHT）、`--ablate off`、暗黙の合成フォールバックなし。
- **強化 `AsyncShardFetcher`：** `with requests.get`、HTTP 206 + `Content-Range`、Range 無視時は
  0 から再取得、サイズ不明時は HEAD 必須、指数バックオフ再試行、DPAPI/環境の任意 `HF_TOKEN`。
- **256 KiB `<II>` ページ：** 任意の端数を整列。`--resume` は記録済み全ページの BLAKE3 を再計算し、
  破損を検出して再フォージ。`move_cartridge_verified()` がマニフェストを更新しバックアップを復元。
- **`MX4Engine` のチャット統合：** `LLMBridgeRuntime` が `llama_gguf`（Dolphin 1.5B、約 1.2 GB）と
  `axia_mx4_0mul`（AXK3、0-MUL カーネル、RSS ≤ 200 MiB）を切替。固定 2 スレッドプール、永続ファイル
  ハンドル、`float16` KV（ディスク memmap 可）、厳密 shift-add 0-MUL `GatedDSATop2048`、長さ明示
  `KDA`、絶対 `DuoRate`、実測シーケンシャル/パラレル比較。
- **並行性/ストリーミング/状態：** 推論中の Portal ロック解放、16 worker 上限、実トークン SSE と
  キャンセル、DBSP 永続化と起動時再適用、添付の取り込み/保存、ChronoBoot の `snapshot_digest` 検証と
  DBSP 復元。
- **スタブ排除：** `/api/forge/trigger` は実非同期ジョブ起動（`/api/forge/job`）、Sub-Mako は実検証、
  Duet はローカル実行、CIM NVMe/SATA 検出修正、`Axia-Mesh` レート制限/ロックアウトと DPAPI 永続
  アイデンティティ、GitHub Device Flow プレースホルダ除去、HF トークンを保管庫へ、RepoEngineer の
  ローカル LLM 計画/パッチ生成（任意）、`axia ui` は実 Portal へ、検索/パレット契約修正、
  Google/Mimi/Sandbox の見せかけを削除。

## 証拠（`EXP-036`）
- **G1：** ローカル Qwen2.5-0.5B 実 `.safetensors` のストリーミングフォージ、BLAKE3 往復、
  `--resume` での注入破損検出、RAM 有界、無効スキーマ拒否。
- **G2：** クリーンなサブプロセスで Mako バックエンド経由 `axia_mx4_0mul` チャット、RSS ≤ 200 MiB、
  固定プール ≤ 2 スレッド、0-MUL `GatedDSA`、バイナリ `KDA`。
- **G3：** 推論中も `/api/status` 応答、DBSP が再起動後も存続、Mesh は 5 回失敗でロックアウトし
  フィンガープリント永続、CIM が `C:` NVMe + `D:/E:/F:` SATA を実検出。
- **全テスト：** `scripts/run_all_tests.py` 100% グリーン + warnings 集計。

## 正直な 0-MUL 範囲
- 現行カーネル（MX4、MX6/T-CSD、Gen-6、FluxoAV、QTPDA、UMA、PolyΔ）と WGSL は 0 MUL / 0 DIV。
  レガシー Q16 v6（`EXP-002c`）と Engine AVX2（`EXP-016`）の DIV は別途報告。
- `llama_gguf` チャットは 0-MUL **ではない**。`axia_mx4_0mul` は MX4Native カーネルで 0-MUL、
  注意/RMSNorm/RoPE/サンプリングはホスト NumPy。

**履歴集約 SHA-256（`EXP-001..031`）：** 不変
`7db231a6df57d1fef7028317966fc6152330eb3bcc5dd84881145aed037703a6`。
<!-- /lang:ja -->

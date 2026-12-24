# Axia & Mako Studio — Release Notes `v0.7.5`

> **Idiomas / Languages / 语言 / 言語:** [Português (BR)](#-português-br) · [English](#-english) · [中文 (简体)](#-中文-简体) · [日本語](#-日本語)

---

<!-- lang:pt -->
## 🇧🇷 Português (BR)

### ✨ Mako Studio `v0.7.5` — Auditoria 29/29 Zerada, Axia `v0.8–v0.9.5` IR SSA, `Axia-ZL0` Zero-Descarte e `Mako Omni-Evolution G3.5`
- **29/29 achados da Auditoria UI/Backend corrigidos e auditados via CDP headless (`0` `pageerror`, `0` HTTP 500):**
  - Empacotamento Zero-Zig: todas as 14 DLLs nativas (`axia_hyper_forge.dll`, `axia_zl0_codec.dll`, `axia_cic3_dsp_avx2.dll`, `mx4_bitexact`, etc.) pré-compiladas com manifesto `.sha256` (`axia_native/native_dll_manifest.json`) e carregamento direto sem exigir `ziglang` no app instalado.
  - Segurança & robustez: bloqueio de shell injection em fallback (`A01`), Modo Anônimo real com `0` gravações em disco (`C04`), seed automático de `proj_axia` + Orchestrator multi-projeto (`C02`), slider RAM UMA calibrado até `1536 MiB` (`A03`), feedback 👍, modais de confirmação, mover para projeto e responsividade real em `390×844` e `768×1024` (`A08`).
- **Linguagem Axia `v0.8 → v0.9.5`:** bilinguismo 1-para-1 PT-BR ↔ EN, `enum`/`match` exaustivo, tipos refinados, `?`, `@SoA` 64 B, `Axia-IR` SSA com verificação formal `@no_mul` pré-C99, Arenas `O(1)`, `axia build --release` com estampa `.sha256` e lowering `PolyΔ Q24.8` + auditor `@excelencia`.
- **Codec Zero-Descarte `Axia-ZL0` & `Mako Omni-Evolution G3.5` (`EXP-074..081` + base `EXP-035`–`EXP-065` e LocalForge):**
  - Bijeção estrita `0`-MUL (`SHA-256` idêntico, fix `split1 >= 1` no coder 16-bit), orçamento `1.511 MiB` com 69 camadas `KDA` (`207 MiB`) 100% em RAM, shader `Shannonic tANS + [RWH]_4` na Vega 7, formato elástico `.axed75` e 10 domínios cognitivos com meta-roteador Top-4 `0`-MUL e portão `EEVEE` conectado à aba Ciência (`/api/lab/omni`).
<!-- /lang:pt -->

---

<!-- lang:en -->
## 🇺🇸 English

- **29/29 Studio UI & Backend Audit Findings Resolved (Verified via Headless Chromium CDP: `0` `pageerror`, `0` HTTP 500):**
  - Zero-Zig packaged runtime with all 14 precompiled native DLLs stamped in `axia_native/native_dll_manifest.json`; fallback shell-injection blocked (`A01`); true zero-persistence Incognito (`C04`); `proj_axia` auto-seed + multi-project Orchestrator (`C02`); UMA RAM cap up to `1536 MiB` (`A03`); and full mobile/tablet responsiveness (`390×844`, `768×1024`).
- **Axia Language `v0.8 → v0.9.5`:** 1-to-1 PT-BR ↔ EN syntax, exhaustive `enum`/`match`, refined range types, `?`, `@SoA` 64 B, typed `Axia-IR` SSA with formal `@no_mul` check before C99 emission, `O(1)` Arenas, stamped `axia build --release`, and `PolyΔ Q24.8` + `@excelencia`.
- **Zero-Discard Codec `Axia-ZL0` & `Mako Omni-Evolution G3.5` (`EXP-074..081`, continuing `EXP-035`–`EXP-065` & LocalForge):** exact `0`-MUL bijective codec (`SHA-256` identical, 16-bit `split1 >= 1` fix), `1,511 MiB` RAM budget with 69 resident `KDA` layers (`207 MiB`), Vega 7 `Shannonic tANS` shader, `.axed75` cartridges, and 10 cognitive domains with Top-4 `0`-MUL router and `EEVEE` gate (`/api/lab/omni`).
<!-- /lang:en -->

---

<!-- lang:zh-CN -->
## 🇨🇳 中文 (简体)

- **全面修复 29/29 项 Mako Studio 界面与后端审计问题（无头 Chromium CDP 验证 `0` 报错、`0` HTTP 500）：**
  - 零 Zig 打包运行时，预编译全部 14 个原生 DLL 并写入 `native_dll_manifest.json` 校验清单；阻断回退 Shell 注入（`A01`）、真无痕零落盘（`C04`）、`proj_axia` 自动初始化与多项目编排（`C02`）、UMA 内存上限扩展至 `1536 MiB`（`A03`）及 `390×844`/`768×1024` 响应式布局。
- **Axia 语言 `v0.8 → v0.9.5`：** `enum`/`match` 完备性检查、精化区间类型、`?`、`@SoA` 64 B、`Axia-IR` SSA 与 `@no_mul` 形式化校验、`O(1)` Arena、`axia build --release` 签名构建及 `PolyΔ Q24.8`。
- **零丢弃编解码器 `Axia-ZL0` 与 `Mako Omni-Evolution G3.5`（`EXP-074..081`，延续 `EXP-035`–`EXP-065` 与 LocalForge）：** 严格 `0`-MUL 双射无损重建、`1511 MiB` 内存预算（69 层 `KDA` 常驻内存）、Vega 7 `Shannonic tANS` 着色器、`.axed75` 弹性知识盒与 10 领域 `EEVEE` 门控。
<!-- /lang:zh-CN -->

---

<!-- lang:ja -->
## 🇯🇵 日本語

- **Mako Studio UI・バックエンド監査の 29/29 件を完全修正（ヘッドレス Chromium CDP 検証 `0` エラー、`0` HTTP 500）：**
  - Zig 不要のパッケージ実行環境（14 本のネイティブ DLL を事前ビルドし `native_dll_manifest.json` に SHA-256 刻印）、シェルインジェクション遮断（`A01`）、完全非永続シークレットモード（`C04`）、`proj_axia` 自動シード＋マルチプロジェクト対応（`C02`）、UMA RAM 上限 `1536 MiB` 化（`A03`）、レスポンシブ UI（`390×844` / `768×1024`）を実装。
- **Axia 言語 `v0.8 → v0.9.5`：** `enum`/`match` 網羅性検査、精密区間型、`?`、`@SoA` 64 B、`Axia-IR` SSA と `@no_mul` 事前検証、`O(1)` アリーナ、`axia build --release`、`PolyΔ Q24.8` を統合。
- **ゼロ破棄コーデック `Axia-ZL0` & `Mako Omni-Evolution G3.5`（`EXP-074..081`、`EXP-035`–`EXP-065` & LocalForge 基盤を継承）：** `0`-MUL 厳密全単射、`1,511 MiB` 推論予算（69 層 `KDA` 全常駐）、Vega 7 `Shannonic tANS` シェーダ、`.axed75` と 10 領域 `EEVEE` ゲートを実装。
<!-- /lang:ja -->

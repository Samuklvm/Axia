<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E8%A1%A8%E7%A4%BA%E4%B8%AD-D97757?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Aria Studio

**0-MUL 演算・形式的プロベナンス・宣言的 UI を備えた認知プログラミング言語と、100% Axia で構築されたローカルファースト・デスクトップエコシステム。**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.6.7.md"><img src="https://img.shields.io/badge/Release-v0.6.7-D97757?style=flat-square&labelColor=141413" alt="Release v0.6.7"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
  <img src="https://img.shields.io/badge/Engine%20RSS-%E2%89%A4%20200%20MiB-6CB8C6?style=flat-square&labelColor=141413" alt="RSS <= 200 MiB">
  <img src="https://img.shields.io/badge/Hardware-13.89%20GiB%20UMA%20Ready-8b5cf6?style=flat-square&labelColor=141413" alt="UMA Ready">
</p>

</div>

---

## 🚀 v0.6.7 ハイライト — 耐クラッシュ鍛造 + Kimi ハイブリッド推論ブリッジ (`EXP-037`)

> **4言語リリースノート:** [`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md) · **科学監査レポート:** [`EXP-037 run_01`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md)

**v0.6.7** は `13.89 GiB` 統合メモリ（UMA）の Windows 11 環境において、**Kimi-K3.1-Pro-OBLITERATED**（`.axpkg-v6.5` `72 GiB` NVMe+SATA Split）のストリーミング鍛造とローカル推論をクラッシュゼロで実行し、Aria Studio に直接統合します。

| 柱 | v0.6.7 実装 | `EXP-037` 実測結果 |
| :--- | :--- | :--- |
| **ゼロ mmap 読込** | [`StreamingSafetensorsReader`](axia_forge/hf_stream.py) を `seek()` + `readinto()` 固定 `32 MiB` バッファへ刷新 | `mmap_used = False` · Working Set 膨張ゼロ |
| **全体 RAM ウォッチドッグ** | [`SystemRAMWatchdog`](axia_forge/ram_watchdog.py) が物理 RAM 全体(`psutil`)を監視し `> 75%` で一時停止、`<= 68%` で再開 | チェックポイント完全保持・協調再開を検証 |
| **FP16 MoE &amp; ≤ 4T 上限** | [`sc_slbf_delta.py`](axia_forge/sc_slbf_delta.py) + [`local_forge_k31.py`](axia_forge/local_forge_k31.py): `float16` 基底、1体ずつデコード | Tier-0 `cos ≥ 0.9931` · `896/896` U8 MXFP4 エキスパート処理 |
| **Kimi ハイブリッドエンジン** | [`KimiV65HybridEngine`](axia_engine/kimi_v65_engine.py) (`kimi_k31_axpkg65`): 256 KiB ページング、`6 MiB` KDA、0-MUL `GatedDSATop2048` | 独立プロセス **`50.86 MiB`** RSS (`≤ 200 MiB`) · `0` NaN/Inf |

---

## 🧭 アーキテクチャ

```mermaid
flowchart LR
    subgraph STUDIO["Aria Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · SSE"]
        CORE["agente_aria.ax + registro.ax<br/>Threads · Duet · Mesh · Connectors"]
        UI <--> CORE
    end

    subgraph FORGE["耐クラッシュ LocalForge (v0.6.7)"]
        STREAM["seek() + readinto()<br/>0 mmap · ≤ 4 Threads"]
        WD["RAMWatchdog ≤ 75%<br/>SC-SLBF-Delta FP16"]
        SPLIT[".axpkg-v6.5 Split<br/>Hot NVMe + Cold SATA"]
        STREAM --> WD --> SPLIT
    end

    subgraph ENGINE["ハイブリッドエンジン (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65<br/>KDA 6 MiB · GatedDSA 0-MUL"]
        MX4["axia_mx4_0mul<br/>AVX2 + Vega 7 WGSL"]
        GGUF["llama_gguf<br/>Lazy System 2"]
    end

    SPLIT --> KIMI
    CORE <--> KIMI
    CORE <--> MX4
    CORE <--> GGUF
```

---

## ⚡ クイックスタート

```powershell
pip install -e ".[desktop]"
aria app

# 72 GiB Split 耐クラッシュ鍛造の計画または実行（既定 --ablate off）
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>

# 静的検証と隔離テストスイート
axia check aria/app/aria_desktop.ax
python scripts/run_all_tests.py
```

---

## 📊 監査済み実験 &amp; リリースアーカイブ

| 実験 | バージョン | 検証済み結果 | レポート |
| :--- | :---: | :--- | :--- |
| **`EXP-037`** | `v0.6.7` | **3/3 PASS** · ゼロ mmap · 75% RAM 監視 · RSS **`50.86 MiB`** | [`conclusao.md`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md) |
| **`EXP-036`** | `v0.6.6` | **3/3 PASS** · 実ストリーミング Safetensors · `MX4Engine ≤ 200 MiB` · `/api/status < 50 ms` | [`conclusao.md`](experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md) |
| **`EXP-035`** | `v0.6.5` | **8/8 PASS** · Split 72 GiB · MXFP6/T-CSD 0-MUL · フリーマルチ SSD ストレージ | [`conclusao.md`](experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) |
| **`EXP-034`** | `v0.6.4` | DPAPI 保管庫 · `12/12` 攻撃防御 · `0/10` 漏洩 | [`conclusao.md`](experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md) |

<details>
<summary><b>過去リリースノート（v0.6.6 → v0.4.0-alpha）</b></summary>

- **`v0.6.6`** ([`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md)): 全面硬化（`EXP-036`）、`forge-local-k31` は `--layers 19-23` と `--storage-mode split` を継続サポート。
- **`v0.6.5`** ([`docs/RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md)): Axia-LocalForge-K3.1 Split 72 GiB とフリーストレージ（`EXP-035`）。
- **`v0.6.4`** ([`docs/RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md)) · **`v0.6.3`** ([`docs/RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md)) · **`v0.6.2`** ([`docs/RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md)) · **`v0.6.1`** ([`docs/RELEASE_NOTES_v0.6.1.md`](docs/RELEASE_NOTES_v0.6.1.md)) · [`docs/manifesto.md`](docs/manifesto.md) · [`experimentos/README.md`](experimentos/README.md).

</details>

<p align="center">
  <sub>Axia · Aria Studio · ΔΦ 計算 — 0-MUL、形式的プロベナンス、ローカルファースト工学、再現可能な科学。</sub>
</p>

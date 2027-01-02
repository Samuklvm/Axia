<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-switch-262624?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E8%A1%A8%E7%A4%BA%E4%B8%AD-D97757?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**`0-MUL` 演算・SSA 中間表現・形式的プロベナンス・宣言的 UI を備えた認知プログラミング言語と、100% Axia で構築された自律型ローカルファースト環境 Mako Studio（ゼロ破棄コーデック `Axia-ZL0` & `Mako Omni-Evolution G3.5` 搭載）。**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.5.md"><img src="https://img.shields.io/badge/Release-v0.7.5-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.5"></a>
  <a href="experimentos/EXP-074-axia-zl0-wreath-lifting/resultados/run_01/resultado_exp074_run_01.json"><img src="https://img.shields.io/badge/EXP--074..081-8%2F8%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-074..081 8/8 PASS"></a>
  <a href="experimentos/EXP-061-hyperforge-zerodequant-60x/resultados/run_01/resultado_exp061_run_01.json"><img src="https://img.shields.io/badge/Hyper--Forge-EXP--061..065-22c55e?style=flat-square&labelColor=141413" alt="Hyper-Forge EXP-061..065"></a>
  <img src="https://img.shields.io/badge/Tests-446%20Passed%20%C2%B7%20111%20Files-22c55e?style=flat-square&labelColor=141413" alt="446 Passed">
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Axia%20%E6%9C%80%E6%96%B0%E6%83%85%E5%A0%B1-%E8%A8%80%E8%AA%9E%20%26%20%E3%82%A8%E3%83%B3%E3%82%B8%E3%83%B3%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Axia Updates"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Mako%20%E6%9C%80%E6%96%B0%E6%83%85%E5%A0%B1-Mako%20Studio%20%26%20G3.5%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Mako Updates"></a>
</p>

</div>

## Axia Core · Linux / Windows の x64・ARM64 向け独立コンパイラ

<div align="center">

**Axia Core 0.26.0-dev · リスト、確率とコンパイラのメモリ**

[EXP-113](experimentos/EXP-113-listas/README.md#axia-ja) · [EXP-114](experimentos/EXP-114-softmax/README.md#axia-ja) · [EXP-115](experimentos/EXP-115-origem/README.md#axia-ja) · [API](axia/matematica/README.md#axia-ja) · [結果](experimentos/EXP-113-listas/conclusao.md) · [Windows x64](axia/bin/windows-x64/axia.exe)

</div>

整数 4,092 個のリストを単独で拡張した試験では、要素をコピーせずに済み、アリーナの確保量が 49.74% 減りました。二つのリストを交互に拡張した場合は変わりませんでした。softmax と指数和の対数を計算する関数が加わり、ソースのパスは読み込みごとに一度だけ記録されます。

**Axia Core 0.25.0-dev · f64 の正確な総和と直接末尾再帰** · [EXP-109](experimentos/EXP-109-soma/README.md#axia-ja) · [EXP-110](experimentos/EXP-110-literais/README.md#axia-ja) · [EXP-111](experimentos/EXP-111-utf16/README.md#axia-ja) · [EXP-112](experimentos/EXP-112-cauda/README.md#axia-ja)

`2^53, 1, 1, −2^53` の合計は、途中の丸めで二つの 1 が消える場合でも新しい関数では 2 になります。有理数を使った 5,155 件の照合に合格しました。直接末尾再帰ではスタックフレームを再利用し、文字列の断片は最後にまとめてコピーします。Windows では UTF-16 パスの必要な容量を計算します。

**Axia Core 0.24.0-dev · 全件の順位付けと L1 フィルターの準備** · [EXP-107](experimentos/EXP-107-ordem/README.md#axia-ja) · [EXP-108](experimentos/EXP-108-filtro/README.md#axia-ja)

順序を入れ替えた 4,096 行で全 ID を返す時間が、4 環境で 0.23 版より 83.65%～94.69% 短縮されました。効果は入力順に依存します。短い列やほぼ整列済みの列で遅くなった結果も 3 回の記録に含めています。

**Axia Core 0.23.0-dev · 最初のバッチから検索結果を再利用** · [EXP-105](experimentos/EXP-105-arranque/README.md#axia-ja) · [EXP-106](experimentos/EXP-106-lotes/README.md#axia-ja)

4 種類のシグネチャが繰り返される 1,024 件の異なるクエリを 64 件ずつ処理すると、検索回数は 68 回から 4 回に減りました。衝突が起きる 61 ケースでは、作業領域を増やさずに予備表でバッチあたりの検索を 55 回から 17 回に減らしました。効果はデータに依存します。

**Axia Core 0.22.0-dev · 反復が L1 選択器を誤らせるとき** · [EXP-104](experimentos/EXP-104-sonda/README.md#axia-ja)

1,024 件の衝突テストで、ヒットが一度もない写像の構築を回避しました。4 種のシグネチャが繰り返される場合、探索は 64 件ずつで 68 回、個別呼び出しで 19 回を維持しました。検査領域は従来どおり 64 バイトです。別の分布では高コストの判断が残ります。

**Axia Core 0.21.0-dev · L1 シグネチャを使う条件** · [EXP-103](experimentos/EXP-103-selecao/README.md#axia-ja)

各 1,024 件の二つの列で先頭 64 件は同じです。再利用が続く場合、Axia の選択器は 68 回の完全探索を行います。再利用が止まる場合は固定方式を保ち、写像を作りません。この機能は任意です。予測の誤りは時間を増やし得ますが、ID を返す前にキャッシュで完全なキーを照合します。

**Axia Core 0.20.0-dev · L1 検索の厳密なシグネチャ** · [EXP-102](experimentos/EXP-102-assinaturas/README.md#axia-ja)

構造を持つ 1,024 ベクトルの索引で、Axia は 32 次元を 16 次元に縮約しました。内部の異なる 1,024 件のクエリを 4 回の探索で処理し、1 件ずつ呼んでも上位 10 件の順序が一致しました。効果は列の構造とシグネチャの再利用率に依存します。 この方式は任意で選べます。新しいシグネチャごとに探索が必要です。準備時に異なるベクトルを走査するため、節約時間を上回る場合があります。

**コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。 [PT ↔ EN](experimentos/EXP-102-assinaturas/conclusao.md#axia-ja)

**Core 0.19.0-dev** は、L1 検索でキャッシュを使うかをバッチごとに判断できます。任意の `CacheL1` はバッチの先頭と末尾を調べ、大きな索引では射影の重複を検出してから全体の境界を計算します。ヒットが少ないときは最大 3 バッチまでキャッシュを休止します。 [Axia の例](axia/matematica/README.md#seleção-automática-do-cache-l1) · [EXP-101](experimentos/EXP-101-cache/conclusao.md#axia-ja)

**Core 0.18.0-dev** は、異なるクエリでも L1 距離の順位が同じなら、結果を再利用できます。任意のキャッシュはバッチをまたいで 4 件の結果を保持します。5 領域を巡回するテストでは、置換方式の変更で検索回数が 1,536 回から 388 回に減りました。 Windows と Linux の x64 環境では、元の分布に戻るテストで保護付きキャッシュを使うと、固定プランに比べて所要時間が 59.85～63.18% 短縮しました。ヒットがない場合は 25.99～28.06% 増加しました。 各環境での 8 回分のレポートは CI の成果物から取得できます。 [Axia の例](axia/matematica/README.md#busca-l1-por-regiões) · [EXP-100](experimentos/EXP-100-regioes/conclusao.md)

**Core 0.17.0-dev** は、近傍の順位を計算する前に L1 ブロックで除外できる行数を求めます。以前の方式が再び有効になったときは、16 回の試行で復帰を確認できます。判定が曖昧なら通常の比較を行います。ベンチマークは 224 バッチで各方式の 143,360 件の ID を検証します。[Axia の例](axia/matematica/README.md#retomada-da-busca-por-blocos) · [EXP-099](experimentos/EXP-099-retomada/conclusao.md)

**Core 0.16.0-dev** の `FluxoL1` は、処理済みのクエリから検索方法を見直します。分布が変わると、現在の方式を一時停止し、別の方式を計測したり、以前の方式に戻したりできます。元のプランはそのまま使えます。固定プランの方が速い場合も含め、7 つの条件で比較しました。[Axia の例](axia/matematica/README.md#fluxo-de-busca-l1) · [EXP-098](experimentos/EXP-098-fluxo/conclusao.md)

**Core 0.15.0-dev** は、過去のクエリ、実測時間、予定バッチ数から、ブロック検索、バイトフィルター、標準検索を選択します。ローカルの Linux x64 では、Q16 の 32 バッチの実測時間の中央値が、追加の準備を含めて 4,508.5 µs から 2,290 µs に短縮されました。クエリの分布が変わると遅くなる場合もあります。[Axia の例](axia/matematica/README.md#plano-de-busca-l1) · [EXP-097](experimentos/EXP-097-plano/conclusao.md)

**Core 0.14.0-dev** では、分散したベクトルの厳密な L1 検索にバイトフィルターを選択できます。ブロック方式では候補を除外できなかった Q16 のテストで、32,768 件中 28,578 件（87.21%）の距離の完全な計算を省きました。ID と同距離の順位はすべて一致しました。追加メモリは 16,448 バイトで、準備時間は別に測定します。[Axia の例](axia/matematica/README.md#filtro-de-bytes) · [EXP-096](experimentos/EXP-096-filtro/conclusao.md)

**Core 0.13.0-dev** は、近傍を順位付けする前に 32 ベクトル単位で候補を除外できます。同距離の場合は元の ID 順を保ちます。2,048 行の合成データでは、連続配置と交互配置のどちらでも 98.44% の行を順位付けから除外しました。Q16 の対照実験では従来の探索を使用しました。準備後の探索は、CI で連続配置の場合に 3.86～8.73 倍、交互配置の場合に 2.62～5.66 倍高速になりました。 [Axia の例](axia/matematica/README.md#busca-por-blocos) · [EXP-095](experimentos/EXP-095-blocos/conclusao.md)

**Core 0.12.0-dev** は、クエリがすべて異なる場合でも、32 座標のうち 16 座標を調べた時点で L1 距離の計算を打ち切れるようになりました。ベンチマークは省略した座標数を記録し、各 ID を検証します。4 つの CI 環境で、重複のない 64 件のバッチ処理時間は 0.11 に比べて 54.34～70.44% 短縮されました。x64 ではグリッドの累積和を 1 回の反復で 4 要素ずつ計算します。 [EXP-094](experimentos/EXP-094-poda/conclusao.md)

**Core 0.11.0-dev** は L1 検索でクエリを一度だけ圧縮し、バッチ処理で作業領域を再利用します。ベンチマークでは重複の有無を変えて計測し、各 ID を逐次検索の結果と照合します。4 つの CI 環境で、インデックスの構築時間は 0.10 より 50.70～69.92% 短縮されました。64 件のうち異なるクエリが 8 件の場合、0.11 の個別検索に比べてバッチ処理は 84.93～86.10% 短時間で完了しました。重複がない場合の差は 1% 未満です。 [EXP-093](experimentos/EXP-093-lotes/conclusao.md)

**Core 0.10.0-dev** では横方向の帯に対する処理方式の選択が高速になりました。ベンチマークは 69 系列の測定値を確認し、ばらつきが大きいグループを一度だけ再測定します。すべての測定値を保存します。`--confirmar` で全 20 グループを再測定できます。4 つのネイティブ CI 環境では、0.9 と比べて 64 × 1 の帯の自動処理時間の中央値が 37.10～42.55%、索引作成後の L1 検索時間の中央値が 14.73～24.31% 短縮されました。 [測定方法と結果](experimentos/EXP-092-medicoes/conclusao.md)

**Core 0.9.0-dev** は L1 検索の方式を選択し、必要に応じて実機で調整できます。Windows と Linux の x64 版と ARM64 版で 2 種類のデータを使って測定したところ、索引作成後の 64 回の検索にかかる時間の中央値は、0.8.1 と比べて 78.16～87.67% 短縮されました。可逆な整数変換と外部の積算エネルギー計の読み取りにも対応しました。[測定結果と適用範囲](experimentos/EXP-091-adaptativo/conclusao.md) · [Windows x64 ベンチマーク](axia/bin/windows-x64/bancada.exe)

**Core 0.8.1-dev** では、X 方向の差分を選んだ場合に長方形の境界をまとめて処理します。Linux x64 で 64 × 1 の領域を 4 バッチ更新したとき、手法の選択と復元を含む時間の中央値が 73 µs から 47 µs に短縮されました。直接加算は 79 µs でした。CI の Windows x64 では自動選択の中央値が 114 µs から 66 µs に短縮され、新バージョンでは 40 回すべてで直接加算を上回りました。[測定結果と比較条件](experimentos/EXP-090-faixas/conclusao.md) · [Windows x64 ベンチマーク](axia/bin/windows-x64/bancada.exe)

**Core 0.8.0-dev** は[従来の L1 検索サンプル](axia_lang/examples/cortex_indice_l1.ax)を変更せずに実行できます。符号化した行は元の順序で復元できます。512 行のうち異なるベクトルが 384 個のとき、索引は 57,368 バイトでした。重複のない場合は連続した i32 行列よりも大きくなります。[測定と適用範囲](experimentos/EXP-089-cortex/conclusao.md) · [Q16 ガイド](axia/matematica/README.md#córtex-q16-e-busca-l1)

**Core 0.7.0-dev** では、長方形の領域を更新するたびに重み付き和を求め、最後のグリッドも同時に取得できます。Linux x64 で 1,025 回分の値を求めたときの所要時間の中央値は、新しい関数で 70.5 µs、同じ式を手書きした場合は 107 µs でした。最初と最後の 2 回だけなら、グリッドを読み直す方法とほぼ同じ速さでした。[サンプル](axia/matematica/projecoes.ax) · [実験結果と適用範囲](experimentos/EXP-088-projecoes/conclusao.md) · [4 環境での実測値](experimentos/EXP-088-projecoes/conclusao.md#medições-nativas-no-github)

**Core 0.6.0-dev** ではゼータ変換とメビウス反転を同じ配列上で実行できます。複数の長方形に値を加算するときは、復元を含む書き込み回数を比較し、4 通りの方法から選びます。[4 環境での計測結果](experimentos/EXP-087-incidencia/conclusao.md) · [サンプル](axia/matematica/incidencia.ax)

[Core の使い方](axia/README.md)では、Axia と OS だけでコンソールプログラムとコンパイラ自身をビルドできます。プレビューには起動用バイナリ、`.ax` ソース、[計測結果](axia/MEDIDAS.md)が含まれます。Mako Studio、UI、学習、センサーは引き続き従来のツールチェーンを使用します。

---

## 🚀 v0.7.5 ハイライト — UI 監査 29/29 完治・Axia `v0.8–v0.9.5`・`Axia-ZL0` & `Mako Omni-Evolution G3.5`

> **4言語リリースノート:** [`docs/RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md) · **統合検証ランナー:** [`scripts/run_exp074_081.py`](scripts/run_exp074_081.py)

| トラック | `v0.7.5` 主な成果 | 実測監査データ |
| :--- | :--- | :--- |
| **Mako Studio 29/29 & ゼロ Zig** | 事前ビルド済み 14 本のネイティブ DLL + [`.sha256` マニフェスト](axia_native/native_dll_manifest.json)（[`dll_loader.py`](axia_native/dll_loader.py)）、フォールバック Shell 注入遮断（`A01`）、完全非永続シークレットモード（`C04`）、`proj_axia` 自動シード＋マルチプロジェクト対応（`C02`）、UMA RAM 上限 `1536 MiB`（`A03`）、レスポンシブ UI（`A08`）。 | 組み込み Python + ヘッドレス Chromium CDP（`has_ziglang=false`）：**`0` `pageerror`**、**`0` HTTP 500**、設定 13/13 セクション正常、`390×844`（`94%`）/ `768×1024`（`86%`） |
| **Axia 言語 `v0.8–v0.9.5`** | PT-BR/EN バイリンガル構文、網羅的 `enum`/`match`、精密区間型、`?`、`@SoA` 64 B、[`Axia-IR` SSA](axia_lang/ir_ssa.py) と C99 生成前 `@no_mul` 形式検証、`O(1)` アリーナ、`f32`/`f64`、[`std.win32`](axia_native/stdlib/win32_sys.c)、署名付き `axia build --release`、[`PolyΔ Q24.8`](axia_lang/polydelta_layout.py)。 | [`test_axia_evolution_v08_v095.py`](axia_lang/tests/test_axia_evolution_v08_v095.py) + [`test_axia_native_nexo_and_g2_fix.py`](mako/tests/test_axia_native_nexo_and_g2_fix.py) **100% 合格** · 100 万回反復ゼロリーク |
| **ゼロ破棄 `Axia-ZL0` (`EXP-074..077`)** | C99/AVX2 [`axia_zl0_codec.c`](axia_forge/csrc/axia_zl0_codec.c)（`phi4` 16/16、`ulpack_phi16` 65,536/65,536、`[RWH]_4`、`givens_lift_fwd/inv`、`wavelet53`、`split1 >= 1` 修正）、[`g35_memory_budget.py`](axia_engine/g35_memory_budget.py)、Vega 7 [`shannonic_tans_rwh4_vega7.wgsl`](axia_engine/shaders/shannonic_tans_rwh4_vega7.wgsl)、`.axed75`。 | `.s` 中 **`0` MUL/DIV** · **重み破棄 `0`（`SHA-256` 完全一致）** · `1,511 MiB` 予算（`207 MiB` KDA 全常駐、`0 B` スワップ）· `.axed75` 平均 **`47.64 KiB`**（`MDM-OC diff = 0`） |
| **`Mako Omni-Evolution G3.5` (`EXP-078..081`)** | [`omni_orchestrator_g35.py`](mako_lab/omni_orchestrator_g35.py) による **全 10 認知領域** 検証、`RLCR Brier+Log`、防御型 `CyberGym-E2E`、`ProRubric+ArenaRL`、Top-4 `0-MUL` ルータ、`Share` 蒸留、`EEVEE` ゲート（`/api/lab/omni` 接続）。 | **4/4 PASS (`EXP-078..081`)** · `10/10` 領域昇格 · アトミックロールバック検証済 · ピーク **`112.7 MiB`** |

---

## 🧭 アーキテクチャ

```mermaid
flowchart LR
    subgraph LANG["Axia 言語 (.ax · v0.8–v0.9.5)"]
        FE["PT/EN パーサ · 2パス型検査<br/>enum/match · プロベナンス · @no_mul"]
        IR["Axia-IR SSA · 定数畳み込み · DCE<br/>O(1) アリーナ · @SoA 64B · PolyDelta"]
        NAT["C99/AVX2 生成 · std.win32<br/>署名済み 14 DLL (.sha256)"]
        FE --> IR --> NAT
    end

    subgraph STUDIO["Mako Studio v0.7.5 · 100% Axia (.ax)"]
        UI["mako_studio.ax · Portal DBSP<br/>ゼロ Zig · レスポンシブ · 1クリック更新"]
        CORE["agente_mako.ax · Threads · Duet<br/>Browser HUD · GameSense · Mesh"]
        LAB["Mako Lab G3.5<br/>10 .axed75 · Top-4 · EEVEE"]
        UI <--> CORE
        CORE <--> LAB
    end

    subgraph FORGE["Hyper-Forge & Axia-ZL0 (ゼロ破棄)"]
        HF["Zero-Dequant AVX2 + Vega 7<br/>Zero-Temp IORING · BitNest"]
        ZL0["Axia-ZL0 0-MUL (SHA-256 一致)<br/>Wreath MDL · [RWH]4 · tANS"]
        HF --> ZL0
    end

    subgraph ENGINE["Mako Overdrive G2 / G3.5 (1,511 MiB)"]
        KDA["69層 KDA メモリ全常駐 (207 MiB)<br/>0 B Swap · Gate-Clamping"]
        VEGA["Vega 7 WGSL 0-MUL<br/>PQ-LUT-16 タイル + Shannonic tANS"]
        IO["4-SSD ストライピング (4.47 GiB/s)<br/>Kimi-K3.1 · MX4 · GGUF"]
        IO --> VEGA --> KDA
    end

    NAT --> STUDIO
    ZL0 --> IO
    CORE <--> KDA
```

---

## ⚡ クイックスタート

```powershell
pip install -e ".[desktop]"
mako app
axia build examples/nexo_sensor_daemon.ax --release
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>
python scripts/run_exp074_081.py
python scripts/run_all_tests.py
```

---

## 📊 科学監査 & リリース履歴

- **`v0.7.5`**（[`RELEASE_NOTES_v0.7.5.md`](docs/RELEASE_NOTES_v0.7.5.md)）：UI 監査 29/29 件修正（ゼロ Zig 14 DLL、CDP 0 エラー）、Axia `v0.8–v0.9.5`、`Axia-ZL0`（`EXP-074..077`：生データ実測 `4.2981 bpw` / 整列 `R5` `0.3469 bpw`、`1,511 MiB`）および `Mako Omni-Evolution G3.5`（`EXP-078..081`）。全テスト：**111 ファイル・446 合格・0 失敗**。
- **`v0.7.4`**（[`RELEASE_NOTES_v0.7.4.md`](docs/RELEASE_NOTES_v0.7.4.md)）：アプリ内ワンクリック自動更新、100% `mako/` 統一、`Hyper-Forge`（`EXP-061..065`）& `Overdrive G2`（`EXP-052`）。
- **`v0.7.3`**（[`RELEASE_NOTES_v0.7.3.md`](docs/RELEASE_NOTES_v0.7.3.md)）、**`v0.7.2`**（[`RELEASE_NOTES_v0.7.2.md`](docs/RELEASE_NOTES_v0.7.2.md)）、**`v0.7.1`**（[`RELEASE_NOTES_v0.7.1.md`](docs/RELEASE_NOTES_v0.7.1.md)、`EXP-039` 3/3）、**`v0.7.0`**（[`RELEASE_NOTES_v0.7.0.md`](docs/RELEASE_NOTES_v0.7.0.md)、`EXP-038` 3/3）。
- **`v0.6.7`**（[`RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md)、`EXP-037` 3/3）、**`v0.6.6`**（[`RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md)、`EXP-036` 3/3）、**`v0.6.5`**（[`RELEASE_NOTES_v0.6.5.md`](docs/RELEASE_NOTES_v0.6.5.md)、`EXP-035` 8/8）、**`v0.6.4`**（[`RELEASE_NOTES_v0.6.4.md`](docs/RELEASE_NOTES_v0.6.4.md)）、**`v0.6.3`**（[`RELEASE_NOTES_v0.6.3.md`](docs/RELEASE_NOTES_v0.6.3.md)）、**`v0.6.2`**（[`RELEASE_NOTES_v0.6.2.md`](docs/RELEASE_NOTES_v0.6.2.md)）。

> 全実験ログと履歴 `EXP-001..065/resultados/`（`SHA-256` 検証済）は [`experimentos/`](experimentos/README.md) に保存されています。

---

## 🧱 障壁 —— 管理と検証

[`axia_barriers/`](axia_barriers/README.md#axia-ja) は `Barreiras pra quebrar.txt` の全 **5,663** 項目（`B-0001`…`B-5663`）を追跡します。`audit_barrier.py` が **7 層**すべてを実行・承認し、生の証拠をディスクに保存した場合にのみ `VERIFIED` になります（L1 仕様、L2 記号 SymPy/Z3、L3 100 桁 mpmath + 区間、L4 敵対的 ≥1000 固定シード、L5 実 Axia 実装、L6 ベンチマーク、L7 全体回帰）。

| 障壁 | 状態 | 証明 |
| :--- | :--- | :--- |
| `B-0001` — ランダウアーの原理 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0001/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0001/REPORT.md#axia-ja) |
| `B-0002` — 熱力学第二法則（物理エントロピー） | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0002/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0002/REPORT.md#axia-ja) |
| `B-0003` — クーミー限界（エネルギー効率 × ランダウアー） | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0003/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0003/REPORT.md#axia-ja) |
| `B-0004` — 熱障壁（ダークシリコン） | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0004/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0004/REPORT.md#axia-ja) |
| `B-0005` — シャノンエントロピー | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0005/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0005/REPORT.md#axia-ja) |
| `B-0006` — シャノン–ハートレー定理 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0006/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0006/REPORT.md#axia-ja) |
| `B-0007` — フォン・ノイマンエントロピー | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0007/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0007/REPORT.md#axia-ja) |
| `B-0008` — Holevo 限界 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0008/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0008/REPORT.md#axia-ja) |
| `B-0009` — ブレーマーマン限界 | **VERIFIED (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0009/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0009/REPORT.md#axia-ja) |
| その他 | `PENDING`（5,654） | — |

- **進捗：** `9 / 5,663`（0.1589%）。旧カタログの過去の証拠（`modelo`/`parcial`/`piloto`）は `VERIFIED` に数えません。
- **Axia 機構（B-0001）：** `@reversivel(4)` は可逆消去 `(x,m) → (m, x⊕m)` が全単射であることをコンパイル時に証明します。記憶域を残さない消去は衝突として拒否されます。[`axia/testes/landauer.ax`](axia/testes/landauer.ax) は Core テストスイートに登録済みです。
- **B 種ベンチマーク**（実時間・ハードウェア依存）は PC 使用中には [`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) に保留されます。A 種（厳密カウンタ）は常に実行されます。

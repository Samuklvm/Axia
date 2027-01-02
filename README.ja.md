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

[`axia_barriers/`](axia_barriers/README.md#axia-ja) は `Barreiras_Axia_Filtradas.txt` の全 **811** 項目（`B-0001`…`B-0811`）を 8 セクション・7 優先度で追跡します（P1 第 1–2 節 → P2 第 5 節 → P3 第 6 節 → P4 第 3 節 → P5 第 4 節 → P6 第 8 節 → P7 第 7 節）。`audit_barrier.py` が **7 層**すべてを実行・承認し、生の証拠をディスクに保存した場合にのみ `VERIFIED_BROKEN`、`VERIFIED_PARADIGM_SHIFT`、`VERIFIED_FRONTIER_LIMIT` になります（L1 仕様、L2 記号 SymPy/Z3、L3 100 桁 mpmath + 区間 + 二経路、L4 敵対的 ≥1,000 固定シード、L5 実 Axia コア実装、L6 A/B 種ベンチマーク、L7 全体回帰）。公式ルールは [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md) と [`AGENTS.md`](AGENTS.md) を参照。

| 障壁 | 状態 | 証明 |
| :--- | :--- | :--- |
| `B-0001` — Limite de Koomey | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0001/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0001/REPORT.md#axia-ja) |
| `B-0002` — Barreira Térmica (Dark Silicon) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0002/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0002/REPORT.md#axia-ja) |
| `B-0003` — Limite de Bremermann (enunciado clássico vs Margolus-Levitin) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0003/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0003/REPORT.md#axia-ja) |
| `B-0004` — Gargalo de Von Neumann (Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0004/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0004/REPORT.md#axia-ja) |
| `B-0005` — Lei de Amdahl | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0005/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0005/REPORT.md#axia-ja) |
| `B-0006` — Lei de Gustafson | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0006/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0006/REPORT.md#axia-ja) |
| `B-0007` — Lei de Amdahl Estendida para Sistemas Assimétricos / Heterogêneos (Hill-Marty) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0007/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0007/REPORT.md#axia-ja) |
| `B-0008` — Lei de Amdahl Térmica (Esmaeilzadeh et al.) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0008/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0008/REPORT.md#axia-ja) |
| `B-0009` — Fim da Escala de Dennard | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0009/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0009/REPORT.md#axia-ja) |
| `B-0010` — Aritmética de Ponto Flutuante (Padrão IEEE 754) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0010/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0010/REPORT.md#axia-ja) |
| `B-0011` — Teoria do Caos e Sensibilidade às Condições Iniciais (amplificação por erro de ponto flutuante) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0011/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0011/REPORT.md#axia-ja) |
| `B-0012` — Fadiga de Escrita (Write Endurance) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0012/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0012/REPORT.md#axia-ja) |
| `B-0013` — Rowhammer (Interferência Eletromagnética em DRAM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0013/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0013/REPORT.md#axia-ja) |
| `B-0014` — Escassez de Dados Humanos de Alta Qualidade (Data Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0014/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0014/REPORT.md#axia-ja) |
| `B-0015` — Limite de Potência e Rede Elétrica (Power Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0015/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0015/REPORT.md#axia-ja) |
| `B-0016` — Barreira de Intensidade Aritmética em Batch-Size 1 (Inferência Local Limitada por Banda) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0016/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0016/REPORT.md#axia-ja) |
| `B-0017` — Teto de Largura de Banda Single-Channel vs Dual-Channel DRAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0017/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0017/REPORT.md#axia-ja) |
| `B-0018` — Contenção do Controlador de Memória Integrado em APUs (IMC Arbitration Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0018/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0018/REPORT.md#axia-ja) |
| `B-0019` — Sobrecarga de Alocação e Paginação GTT / Carve-Out em Memória Compartilhada CPU-iGPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0019/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0019/REPORT.md#axia-ja) |
| `B-0020` — Orçamento Térmico e de Potência Compartilhado CPU-iGPU no Mesmo Die (Shared Package Power Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0020/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0020/REPORT.md#axia-ja) |
| `B-0021` — Gargalo de Barramento Chipset-CPU (DMI / FCH Link Saturation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0021/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0021/REPORT.md#axia-ja) |
| `B-0022` — Estrangulamento por Largura de Faixas PCIe x4 / x8 em Placas de Entrada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0022/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0022/REPORT.md#axia-ja) |
| `B-0023` — Parede de Velocidade e Fila Única de SSDs SATA III (Limite AHCI ~550 MB/s / QD32) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0023/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0023/REPORT.md#axia-ja) |
| `B-0024` — Penhasco de Desempenho Pós-Cache pSLC em SSDs TLC / QLC Econômicos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0024/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0024/REPORT.md#axia-ja) |
| `B-0025` — Thrashing de Tabela L2P em SSDs DRAM-Less sob Leitura Aleatória de Pesos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0025/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0025/REPORT.md#axia-ja) |
| `B-0026` — Penhasco de Capacidade de Cache L3 Reduzido em APUs e CPUs de Entrada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0026/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0026/REPORT.md#axia-ja) |
| `B-0027` — Imposto de Emulação em Software de AVX-512 / AMX / VNNI / BF16 / FP8 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0027/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0027/REPORT.md#axia-ja) |
| `B-0028` — Teto FMA Escalar/Vetorial na Ausência de Tensor / Matrix Cores Dedicados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0028/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0028/REPORT.md#axia-ja) |
| `B-0029` — Gargalo de Largura de Barramento de Memória Estreito (64-bit / 128-bit Bus Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0029/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0029/REPORT.md#axia-ja) |
| `B-0030` — Penhasco de Latência de Swap em Disco (Major Page Fault Storm / Swap Thrashing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0030/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0030/REPORT.md#axia-ja) |
| `B-0031` — Desgaste Prematuro de TBW em SSDs sob Offloading e Swapping Contínuo de IA | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0031/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0031/REPORT.md#axia-ja) |
| `B-0032` — Starvation de CPU por Compressão de Memória em Hardware Fraco (zRAM CPU Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0032/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0032/REPORT.md#axia-ja) |
| `B-0033` — Expulsão de Page Cache do SO por Streaming de Arquivos Maiores que a RAM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0033/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0033/REPORT.md#axia-ja) |
| `B-0034` — Amplificação de Leitura de Setor 4 KiB em Acessos Esparsos a Pesos Out-of-Core | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0034/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0034/REPORT.md#axia-ja) |
| `B-0035` — Penhasco de Troca de Especialistas em MoE Out-of-Core (Expert Thrashing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0035/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0035/REPORT.md#axia-ja) |
| `B-0036` — Lei de Zipf no Carregamento de Especialistas MoE (Long-Tail Disk I/O Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0036/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0036/REPORT.md#axia-ja) |
| `B-0037` — Latência de Carregamento a Frio de Modelos Multi-Gigabyte do Disco (Cold Load Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0037/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0037/REPORT.md#axia-ja) |
| `B-0038` — Overhead de Duplo Buffering na RAM em Prefetch Assíncrono de Camadas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0038/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0038/REPORT.md#axia-ja) |
| `B-0039` — Saturação de CPU de Baixo IPC na Descompressão em Tempo Real (Zstd / LZ4 / Oodle Decode Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0039/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0039/REPORT.md#axia-ja) |
| `B-0040` — Dependência Serial de Fluxo de Bits em Decodificação Huffman / ANS sob SIMD | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0040/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0040/REPORT.md#axia-ja) |
| `B-0041` — Gargalo de Instruções Gather em Lookup Tables para Aritmética 0-MUL / Quantização Vetorial | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0041/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0041/REPORT.md#axia-ja) |
| `B-0042` — Thrashing de Cache L1D por Tabelas de Busca (LUT Footprint Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0042/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0042/REPORT.md#axia-ja) |
| `B-0043` — Imposto de Desempacotamento de Bits Sub-Byte (Sub-Byte Bit-Unpacking Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0043/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0043/REPORT.md#axia-ja) |
| `B-0044` — Sobrecarga de Desquantização Dinâmica em Tempo de Execução (Dequantization Compute Tax) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0044/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0044/REPORT.md#axia-ja) |
| `B-0045` — Tradeoff Tamanho de Grupo vs Overhead de Metadados de Escala em Quantização Sub-4-Bit | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0045/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0045/REPORT.md#axia-ja) |
| `B-0046` — Parede de Precisão do Acumulador em GEMV/GEMM de Baixíssima Precisão (INT2 / INT4) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0046/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0046/REPORT.md#axia-ja) |
| `B-0047` — Degradação de Emulação de Ray Tracing em Software Sem RT Cores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0047/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0047/REPORT.md#axia-ja) |
| `B-0048` — Imposto de Tradução de APIs Gráficas (DXVK / VKD3D / MoltenVK / ANGLE Overhead) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0048/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0048/REPORT.md#axia-ja) |
| `B-0049` — Overhead de Tradução Binária de ISA (x86-para-ARM / Rosetta / Box64 / QEMU Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0049/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0049/REPORT.md#axia-ja) |
| `B-0050` — Overhead de Virtualização e Tradução OpenGL-Vulkan em Emuladores Android no Desktop | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0050/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0050/REPORT.md#axia-ja) |
| `B-0051` — Bloat Multi-Processo de Aplicativos Electron / Chromium / WebView | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0051/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0051/REPORT.md#axia-ja) |
| `B-0052` — Serialização na Thread Principal de UI e Motores de Jogos (Main-Thread Bottleneck) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0052/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0052/REPORT.md#axia-ja) |
| `B-0053` — Penalidade de Memória de Segurança Baseada em Virtualização (VBS / HVCI Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0053/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0053/REPORT.md#axia-ja) |
| `B-0054` — Latência DPC / ISR e Conflito de Interrupções em Drivers de Áudio e Vídeo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0054/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0054/REPORT.md#axia-ja) |
| `B-0055` — Imposto de I/O de Drivers de Minifiltro e Antivírus em Tempo Real | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0055/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0055/REPORT.md#axia-ja) |
| `B-0056` — Sobrecarga de Cópia de Buffer em Compositores de Janelas (DWM / Wayland) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0056/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0056/REPORT.md#axia-ja) |
| `B-0057` — Latência de Despertar de Estados de Economia de Barramento (ASPM / L1 Substates) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0057/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0057/REPORT.md#axia-ja) |
| `B-0058` — Estouro de Buffer de Tiles On-Chip em GPUs Tile-Based (TBDR Spill to DRAM) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0058/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0058/REPORT.md#axia-ja) |
| `B-0059` — Penhasco de Overdraw de Transparências em iGPUs e GPUs Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0059/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0059/REPORT.md#axia-ja) |
| `B-0060` — Pop-In e Fallback de Mipmaps sob Pouca VRAM (VRAM Eviction Thrashing) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0060/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0060/REPORT.md#axia-ja) |
| `B-0061` — Penalidade de Transferência de Texturas via Memória Compartilhada Sem Resizable BAR | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0061/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0061/REPORT.md#axia-ja) |
| `B-0062` — Explosão de Memória de Cache de Shaders Descomprimidos em RAM e Disco | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0062/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0062/REPORT.md#axia-ja) |
| `B-0063` — Travamentos por Coleta de Lixo em Motores Gerenciados (Micro-Stutter de GC em C#/Script) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0063/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0063/REPORT.md#axia-ja) |
| `B-0064` — Parede de Memória de Entidades em Mundos Abertos Densos (Entity Memory Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0064/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0064/REPORT.md#axia-ja) |
| `B-0065` — Degradação de Estabilidade Física sob Baixa Taxa de Sub-Steps em CPUs Lentas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0065/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0065/REPORT.md#axia-ja) |
| `B-0066` — Limite de Heap de 4 GB em WASM32 e Runtimes de Navegador | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0066/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0066/REPORT.md#axia-ja) |
| `B-0067` — Overhead de Validação de Shaders e Cópias de Buffer em WebGPU / WebGL | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0067/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0067/REPORT.md#axia-ja) |
| `B-0068` — Encerramento por Falta de Memória em Sistemas Móveis (LMK / Jetsam Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0068/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0068/REPORT.md#axia-ja) |
| `B-0069` — Fallback de Operadores Não-Suportados de NPUs de Borda para CPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0069/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0069/REPORT.md#axia-ja) |
| `B-0070` — Imposto de Transposição de Layout de Tensores (NCHW vs NHWC / Blocked Layout) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0070/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0070/REPORT.md#axia-ja) |
| `B-0071` — Fragmentação de Buffers de Ativação sob Comprimentos Dinâmicos | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0071/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0071/REPORT.md#axia-ja) |
| `B-0072` — Falhas de Guarda e Recompilação de Grafos Dinâmicos (torch.compile Guard Misses) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0072/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0072/REPORT.md#axia-ja) |
| `B-0073` — Drenagem Exponencial de Bateria e Thermal Soak em Inferência Móvel Contínua | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0073/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0073/REPORT.md#axia-ja) |
| `B-0074` — Saturação de Malha Interconnect de SoC (AXI / ACE / CHI Fabric Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0074/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0074/REPORT.md#axia-ja) |
| `B-0075` — Penalidade de Coerência em Software Sem Snooping de Hardware em DMA | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0075/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0075/REPORT.md#axia-ja) |
| `B-0076` — Limite de Janela em Núcleos In-Order (Cortex-A5x / Atom Stall Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0076/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0076/REPORT.md#axia-ja) |
| `B-0077` — Imposto de Emulação Soft-Float e Divisão Sem Unidade Dedicada | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0077/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0077/REPORT.md#axia-ja) |
| `B-0078` — Teto de Capacidade de SRAM Scratchpad / TCM em NPUs e DSPs | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0078/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0078/REPORT.md#axia-ja) |
| `B-0079` — Latência de Despacho e Troca de Contexto em Aceleradores Locais (NPU/DSP Dispatch Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0079/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0079/REPORT.md#axia-ja) |
| `B-0080` — Sobrecarga de Descritores em Scatter-Gather DMA Não-Contíguo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0080/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0080/REPORT.md#axia-ja) |
| `B-0081` — Desperdício de Alinhamento de Página de 4 KiB em mmap de Arquivos Fracionados | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0081/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0081/REPORT.md#axia-ja) |
| `B-0082` — Imposto de Cópia Dupla em I/O Buffered vs O_DIRECT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0082/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0082/REPORT.md#axia-ja) |
| `B-0083` — Latência de Saída de Estados APST em SSDs NVMe | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0083/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0083/REPORT.md#axia-ja) |
| `B-0084` — Overhead de Encapsulamento de Protocolo USB (BOT / UASP Bandwidth Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0084/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0084/REPORT.md#axia-ja) |
| `B-0085` — Parede de Decodificação de Vídeo em Software (AV1 / VVC Sem Decodificador Dedicado) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0085/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0085/REPORT.md#axia-ja) |
| `B-0086` — Custo de Conversão de Espaço de Cor YUV-para-RGB em CPU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0086/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0086/REPORT.md#axia-ja) |
| `B-0087` — Gargalo de Escalonamento HiDPI e Blitting 4K em iGPUs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0087/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0087/REPORT.md#axia-ja) |
| `B-0088` — Imposto de Fill-Rate em Desfoque e Transparência de Janelas (Backdrop Filter Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0088/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0088/REPORT.md#axia-ja) |
| `B-0089` — Layout Thrashing por Reflow e Repaint Síncrono em Árvores DOM | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0089/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0089/REPORT.md#axia-ja) |
| `B-0090` — Parede de Parsing e Hidratação de Bundles JavaScript na Thread Principal | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0090/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0090/REPORT.md#axia-ja) |
| `B-0091` — Overhead de IPC e Serialização entre Processos em Motores Web (Mojo / Chromium) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0091/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0091/REPORT.md#axia-ja) |
| `B-0092` — Desperdício de Memória UTF-16 vs UTF-8 em Runtimes Gerenciados | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0092/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0092/REPORT.md#axia-ja) |
| `B-0093` — Barreira de Busca em Arquivos Sólidos Comprimidos (Solid Archive Seek Wall — 7z/tar.xz) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0093/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0093/REPORT.md#axia-ja) |
| `B-0094` — Amplificação de Descompressão em Blocos Grandes sob Leituras Pontuais | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0094/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0094/REPORT.md#axia-ja) |
| `B-0095` — Falha de Cache de Dicionários de Compressão Compartilhados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0095/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0095/REPORT.md#axia-ja) |
| `B-0096` — Imposto de Verificação Criptográfica e Assinatura na Carga de Binários | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0096/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0096/REPORT.md#axia-ja) |
| `B-0097` — Sobrecarga de Troca de Contexto em Sistemas de Arquivos FUSE e OverlayFS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0097/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0097/REPORT.md#axia-ja) |
| `B-0098` — Contenção de Lock Global de Heap em Threads de Streaming de Ativos | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0098/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0098/REPORT.md#axia-ja) |
| `B-0099` — Expansão para RGBA8 na Ausência de Suporte de Hardware a ASTC/ETC2/BCn | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0099/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0099/REPORT.md#axia-ja) |
| `B-0100` — Parede de Atlas de Glifos e Fontes CJK (MSDF / SDF Texture Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0100/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0100/REPORT.md#axia-ja) |
| `B-0101` — Gargalo de Tesselação Vetorial de UI 2D em CPU | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0101/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0101/REPORT.md#axia-ja) |
| `B-0102` — Penhasco de Precisão em Z-Buffer de 16 Bits em Dispositivos Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0102/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0102/REPORT.md#axia-ja) |
| `B-0103` — Parede de Banda no Resolve de MSAA Fora de Memória On-Tile | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0103/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0103/REPORT.md#axia-ja) |
| `B-0104` — Sangramento de Bordas em Filtragem Bilinear de Texture Atlases (Texture Bleeding) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0104/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0104/REPORT.md#axia-ja) |
| `B-0105` — Colapso de Fill-Rate por Overdraw de Partículas Volumétricas em Câmera Próxima | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0105/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0105/REPORT.md#axia-ja) |
| `B-0106` — Custo de Skinning Acima de 4 Ossos por Vértice | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0106/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0106/REPORT.md#axia-ja) |
| `B-0107` — Quebra de Instancing por Divergência de Materiais e Estados de Pipeline | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0107/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0107/REPORT.md#axia-ja) |
| `B-0108` — Stall de Sincronização GPU-para-CPU em Queries de Oclusão Dinâmica | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0108/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0108/REPORT.md#axia-ja) |
| `B-0109` — Latência de Fila de Quadros Pré-Renderizados em Drivers Gráficos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0109/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0109/REPORT.md#axia-ja) |
| `B-0110` — Instabilidade de Precisão mediump (FP16) em Shaders Móveis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0110/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0110/REPORT.md#axia-ja) |
| `B-0111` — Emulação Custosa de Geometry/Tessellation Shaders em Arquiteturas Sem Hardware Dedicado | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0111/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0111/REPORT.md#axia-ja) |
| `B-0112` — Falha de Adormecimento de Ilhas Físicas em Colisões Contínuas (Physics Island Wall) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0112/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0112/REPORT.md#axia-ja) |
| `B-0113` — Imposto de Reamostragem em Misturadores de Áudio em Software (WASAPI / PipeWire) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0113/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0113/REPORT.md#axia-ja) |
| `B-0114` — Degradação de Desempenho em RAM Assimétrica (Modo Flex Dual/Single-Channel) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0114/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0114/REPORT.md#axia-ja) |
| `B-0115` — Contenção de Interrupções MSI-X em CPUs com Poucos Núcleos Físicos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0115/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0115/REPORT.md#axia-ja) |
| `B-0116` — Limite de Profundidade de Pilha de Chamadas em Shaders de Compute Móveis | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0116/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0116/REPORT.md#axia-ja) |
| `B-0117` — Bloat de Memória de Bibliotecas Dinâmicas Não-Paginadas e Relocações PIC/PLT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0117/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0117/REPORT.md#axia-ja) |
| `B-0118` — Overhead de Emulação de Camadas de Compatibilidade (Wine / Proton / WSL2 Memory Tax) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0118/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0118/REPORT.md#axia-ja) |
| `B-0505` — Maldição da Dimensionalidade (em dados reais com variedade intrínseca de baixa dimensão) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0505/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0505/REPORT.md#axia-ja) |
| `B-0506` — Dilema Viés-Variância (Bias-Variance Tradeoff) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0506/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0506/REPORT.md#axia-ja) |
| `B-0507` — Descida Dupla (Double Descent) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0507/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0507/REPORT.md#axia-ja) |
| `B-0508` — Fenômeno de Grokking | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0508/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0508/REPORT.md#axia-ja) |
| `B-0509` — Colapso Neural (Neural Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0509/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0509/REPORT.md#axia-ja) |
| `B-0510` — Gargalo de Informação (Information Bottleneck) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0510/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0510/REPORT.md#axia-ja) |
| `B-0511` — Colapso de Modelo (Model Collapse) / Maldição da Recursão / Habsburg AI | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0511/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0511/REPORT.md#axia-ja) |
| `B-0512` — Colapso de Generalização sob Contaminação de Dados Sintéticos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0512/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0512/REPORT.md#axia-ja) |
| `B-0513` — Leis de Escala Empíricas (Chinchilla / Kaplan / Hestness / Henighan / Bahri / Sharma-Kaplan / Maloney / Bordelon / Kumar / Dettmers-Zettlemoyer / Snell / Clark-Ludziejewski MoE / Sardana-Frankle / Dohmatob / Broken Neural Scaling Laws / Epoch Degradation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0513/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0513/REPORT.md#axia-ja) |
| `B-0514` — Catastrophic Forgetting (Esquecimento Catastrófico) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0514/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0514/REPORT.md#axia-ja) |
| `B-0515` — Dilema Estabilidade-Plasticidade e Interferência Retroativa/Proativa | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0515/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0515/REPORT.md#axia-ja) |
| `B-0516` — Perda de Plasticidade Contínua (Primacy Bias / Dormant Neurons / Shrink-and-Perturb) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0516/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0516/REPORT.md#axia-ja) |
| `B-0517` — Dilema Transferência Para Frente vs Transferência Reversa | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0517/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0517/REPORT.md#axia-ja) |
| `B-0518` — Deriva de Representação em Replay de Memória Finita | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0518/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0518/REPORT.md#axia-ja) |
| `B-0519` — Quebra de Aproximação da Matriz de Fisher em EWC / SI | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0519/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0519/REPORT.md#axia-ja) |
| `B-0520` — Parede de Crescimento de Parâmetros em Redes Dinâmicas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0520/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0520/REPORT.md#axia-ja) |
| `B-0521` — Complexidade Quadrática da Autoatenção (O(N^2)) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0521/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0521/REPORT.md#axia-ja) |
| `B-0522` — Gargalo de KV Cache (KV Cache Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0522/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0522/REPORT.md#axia-ja) |
| `B-0523` — Penhasco de Evicção em Compressão de KV Cache (H2O / Scissorhands) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0523/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0523/REPORT.md#axia-ja) |
| `B-0524` — Fragmentação de Blocos em PagedAttention | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0524/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0524/REPORT.md#axia-ja) |
| `B-0525` — Parede Prefill vs Decode em KV Cache Offloading | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0525/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0525/REPORT.md#axia-ja) |
| `B-0526` — Barreira de Recomputação de Prefill em Contexto Infinito Sem Cache Persistente | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0526/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0526/REPORT.md#axia-ja) |
| `B-0527` — Colisão de Chaves na Quantização de KV Cache e Distorção de Outliers INT2/INT4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0527/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0527/REPORT.md#axia-ja) |
| `B-0528` — Incompatibilidade de FlashAttention com Esparsidade Dinâmica Arbitrária | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0528/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0528/REPORT.md#axia-ja) |
| `B-0529` — Acúmulo de Erro Numérico em FlashAttention FP8 / INT8 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0529/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0529/REPORT.md#axia-ja) |
| `B-0530` — Limite Inferior de Atenção Esparsa em Acesso Aleatório | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0530/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0530/REPORT.md#axia-ja) |
| `B-0531` — Razão Comunicação-Computação em Ring Attention | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0531/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0531/REPORT.md#axia-ja) |
| `B-0532` — Desequilíbrio de Carga de Máscara Causal em Context Parallelism | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0532/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0532/REPORT.md#axia-ja) |
| `B-0533` — Lost in the Middle (Perda no Meio do Contexto) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0533/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0533/REPORT.md#axia-ja) |
| `B-0534` — Dispersão / Colapso de Entropia de Atenção (Attention Entropy Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0534/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0534/REPORT.md#axia-ja) |
| `B-0535` — Sumidouros de Atenção (Attention Sinks) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0535/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0535/REPORT.md#axia-ja) |
| `B-0536` — Problema do Polítopo de Atenção e Diluição 1/N em Softmax | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0536/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0536/REPORT.md#axia-ja) |
| `B-0537` — Congelamento de Entropia de Atenção por Escala de Temperatura | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0537/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0537/REPORT.md#axia-ja) |
| `B-0538` — Explosão de Logits QK e Underflow de Softmax em Contexto Extremo | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0538/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0538/REPORT.md#axia-ja) |
| `B-0539` — Redundância de Cabeças de Atenção (Head Collapse) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0539/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0539/REPORT.md#axia-ja) |
| `B-0540` — Degeneração de Atenção por Saturação de Norma de Chaves e Consultas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0540/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0540/REPORT.md#axia-ja) |
| `B-0541` — Erro de Arredondamento em Atenção com Mantissa Inferior a log N Bits | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0541/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0541/REPORT.md#axia-ja) |
| `B-0542` — Gargalo de Softmax (Softmax Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0542/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0542/REPORT.md#axia-ja) |
| `B-0543` — Falha de Generalização de Comprimento (Length Extrapolation Failure) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0543/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0543/REPORT.md#axia-ja) |
| `B-0544` — Extrapolação de Frequência em RoPE (NTK / YaRN / theta-Ceiling / Interpolação Linear / Oscilações) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0544/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0544/REPORT.md#axia-ja) |
| `B-0545` — Saturação de Extrapolação de Viés Posicional (ALiBi / T5 Bias) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0545/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0545/REPORT.md#axia-ja) |
| `B-0546` — Perda de Sensibilidade Posicional Absoluta em NoPE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0546/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0546/REPORT.md#axia-ja) |
| `B-0547` — Dependência Estrutural de Tokens Delimitadores e BOS | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0547/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0547/REPORT.md#axia-ja) |
| `B-0548` — Colapso de Variância em MQA / GQA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0548/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0548/REPORT.md#axia-ja) |
| `B-0549` — Gargalo de Compressão Latente em MLA (Multi-Head Latent Attention Rank Limit) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0549/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0549/REPORT.md#axia-ja) |
| `B-0550` — Piso de Aproximação em Atenção de Baixo Posto (Linformer / Performer Floor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0550/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0550/REPORT.md#axia-ja) |
| `B-0551` — Cegueira de Horizonte em Atenção de Janela Deslizante | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0551/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0551/REPORT.md#axia-ja) |
| `B-0552` — Perda de Granularidade Fina em Pooling Hierárquico de Tokens | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0552/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0552/REPORT.md#axia-ja) |
| `B-0553` — Limite de Memória de Estado Fixo (Recurrent / SSM State Bottleneck) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0553/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0553/REPORT.md#axia-ja) |
| `B-0554` — Colisão de Capacidade de Estado em SSMs (Mamba / RWKV / RetNet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0554/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0554/REPORT.md#axia-ja) |
| `B-0555` — Barreira de Recuperação Associativa Multi-Consulta (MQAR) em SSMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0555/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0555/REPORT.md#axia-ja) |
| `B-0556` — Limite de Retenção de Estado em HiPPO / S4 / S5 | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0556/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0556/REPORT.md#axia-ja) |
| `B-0557` — Limite de Memória Associativa em Atenção Linear (DeltaNet / Fast Weight Programmers) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0557/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0557/REPORT.md#axia-ja) |
| `B-0558` — Teto de Capacidade de Estado Recorrente Matricial (O(d^2) State Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0558/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0558/REPORT.md#axia-ja) |
| `B-0559` — Limite de Horizonte Efetivo em Modelos Híbridos Atenção-SSM | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0559/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0559/REPORT.md#axia-ja) |
| `B-0560` — Barreira de Paralelismo Temporal em RNNs Não-Lineares (O(T)) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0560/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0560/REPORT.md#axia-ja) |
| `B-0561` — Saturação de Slots em Neural Turing Machines / DNC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0561/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0561/REPORT.md#axia-ja) |
| `B-0562` — Interferência de Endereçamento por Conteúdo em Memórias Diferenciáveis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0562/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0562/REPORT.md#axia-ja) |
| `B-0563` — Capacidade de Memória Associativa de Hopfield (0,138N) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0563/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0563/REPORT.md#axia-ja) |
| `B-0564` — Teto de Recall Exact-Match em Memória Vetorial (RAG Recall Ceiling) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0564/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0564/REPORT.md#axia-ja) |
| `B-0565` — Limite de Posto de Produto Interno em Recuperação Densa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0565/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0565/REPORT.md#axia-ja) |
| `B-0566` — Maldição de Hubness em Alta Dimensão e Efeito de Comprimento em Cosseno | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0566/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0566/REPORT.md#axia-ja) |
| `B-0567` — Degradação de Precisão em Chunking de Documentos (Boundary Context Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0567/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0567/REPORT.md#axia-ja) |
| `B-0568` — Desalinhamento Lexical vs Dense em Recuperação Híbrida | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0568/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0568/REPORT.md#axia-ja) |
| `B-0569` — Barreira de Raciocínio Multi-Documento (Lost Across Documents) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0569/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0569/REPORT.md#axia-ja) |
| `B-0570` — Deriva de Espaço Latente e Stale Key Drift em Memórias Vetoriais Externas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0570/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0570/REPORT.md#axia-ja) |
| `B-0571` — Barreira de Atualização Atômica em Índices HNSW / IVF-PQ | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0571/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0571/REPORT.md#axia-ja) |
| `B-0572` — Erro de Quantização por Produto (PQ / OPQ Recall Ceiling) e Fronteira Recall-Latência ANN | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0572/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0572/REPORT.md#axia-ja) |
| `B-0573` — Perda em Cascata por Sumarização Recursiva de Histórico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0573/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0573/REPORT.md#axia-ja) |
| `B-0574` — Limite de Fidelidade de Compressão de Contexto (ICAE / AutoCompressor / Soft Prompts / Gist Tokens) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0574/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0574/REPORT.md#axia-ja) |
| `B-0575` — Penhasco Sintático em Compressão de Prompts por Perplexidade (LLMLingua Cliff) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0575/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0575/REPORT.md#axia-ja) |
| `B-0576` — Desvanecimento de Sinais em Cross-Attention de Memória Externa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0576/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0576/REPORT.md#axia-ja) |
| `B-0577` — Degradação Multi-Agulha em Contexto Longo (RULER / NoLiMa) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0577/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0577/REPORT.md#axia-ja) |
| `B-0578` — Sensibilidade a Distratores Contextuais (GSM-IC) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0578/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0578/REPORT.md#axia-ja) |
| `B-0579` — Conflito entre Conhecimento Paramétrico e Contextual | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0579/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0579/REPORT.md#axia-ja) |
| `B-0580` — Apodrecimento de Contexto Multi-Turno (Context Rot) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0580/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0580/REPORT.md#axia-ja) |
| `B-0581` — Decaimento de Rastreamento de Entidades em Narrativas Extensas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0581/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0581/REPORT.md#axia-ja) |
| `B-0582` — Decaimento de Instruções de Sistema em Diálogos Multi-Turno (System Prompt Drift) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0582/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0582/REPORT.md#axia-ja) |
| `B-0583` — Cascata de Autocondicionamento por Erros Próprios no Histórico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0583/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0583/REPORT.md#axia-ja) |
| `B-0584` — Barreira de Resolução de Referência Anafórica em Documentos de Milhões de Tokens | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0584/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0584/REPORT.md#axia-ja) |
| `B-0585` — Diluição de Gradiente em Contexto Longo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0585/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0585/REPORT.md#axia-ja) |
| `B-0586` — Limite de Expressividade TC^0 / FO(M) em Transformers de Profundidade Fixa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0586/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0586/REPORT.md#axia-ja) |
| `B-0587` — Barreira de Profundidade Fixa sem Chain-of-Thought | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0587/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0587/REPORT.md#axia-ja) |
| `B-0588` — Barreira de Composição Multi-Salto (k-Hop) em Transformers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0588/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0588/REPORT.md#axia-ja) |
| `B-0589` — Barreira de Contagem Modular, Paridade, Dyck-k e Grupos Não-Solúveis (A5) em Transformers | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0589/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0589/REPORT.md#axia-ja) |
| `B-0590` — Barreira de Linguagens Regulares Não-Aperiódicas, Sensíveis ao Contexto e Alcance em Grafos sem CoT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0590/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0590/REPORT.md#axia-ja) |
| `B-0591` — Outliers de Ativação e Fenômeno de Ativações Massivas em LLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0591/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0591/REPORT.md#axia-ja) |
| `B-0592` — Super-Weights em LLMs (Fragilidade de Pesos Únicos) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0592/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0592/REPORT.md#axia-ja) |
| `B-0593` — Degradação de Cauda e Quantization Reasoning Cliff | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0593/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0593/REPORT.md#axia-ja) |
| `B-0594` — Degradação Pós-Quantização por Overtraining | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0594/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0594/REPORT.md#axia-ja) |
| `B-0595` — Teto de Sensibilidade da Hessiana em Quantização (OBQ / GPTQ / AWQ) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0595/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0595/REPORT.md#axia-ja) |
| `B-0596` — Barreira de Capacidade de 1 Bit (BitNet), 1,58 Bit (Ternária), 2 Bits e 3,6 Bits por Parâmetro | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0596/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0596/REPORT.md#axia-ja) |
| `B-0597` — Erro de Clamping de Cauda em Quantização Simétrica Uniforme | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0597/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0597/REPORT.md#axia-ja) |
| `B-0598` — Viés de Calibração de Dados em Quantização Pós-Treino (PTQ Overfitting) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0598/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0598/REPORT.md#axia-ja) |
| `B-0599` — Divergência de Treino em QAT Sub-4-Bit (Gradient Oscillation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0599/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0599/REPORT.md#axia-ja) |
| `B-0600` — Sombreamento de Outliers em Microscaling (MXFP4 / MXFP6 Block Shadowing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0600/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0600/REPORT.md#axia-ja) |
| `B-0601` — Barreira de Escala de Codebook em Quantização Vetorial Sub-1-Bit | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0601/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0601/REPORT.md#axia-ja) |
| `B-0602` — Teto de Quantização de Reticulados (E8 / Leech — QuIP# / QTIP Floor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0602/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0602/REPORT.md#axia-ja) |
| `B-0603` — Fragilidade de Embeddings e LM-Head sob Quantização Extrema | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0603/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0603/REPORT.md#axia-ja) |
| `B-0604` — Piso de Aproximação em Redes Sem Multiplicação (AdderNet / ShiftAddNet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0604/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0604/REPORT.md#axia-ja) |
| `B-0605` — Perda de Precisão em Pesos Comprimidos por Matrizes Estruturadas (Monarch / Butterfly / Kronecker) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0605/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0605/REPORT.md#axia-ja) |
| `B-0606` — Perda de Cauda Espectral em Fatoração SVD / Nyström e Espectro de Posto Cheio em MLPs | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0606/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0606/REPORT.md#axia-ja) |
| `B-0607` — Incompressibilidade de Mantissas de Pesos Treinados (Piso Entrópico de Zip de Pesos) | **VERIFIED_PARADIGM_SHIFT (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0607/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0607/REPORT.md#axia-ja) |
| `B-0608` — Teto de Capacidade em Compartilhamento de Pesos (Weight Tying) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0608/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0608/REPORT.md#axia-ja) |
| `B-0609` — Limite de Esparsidade de Poda (Lottery Ticket / Layer Collapse / Depth e Width Pruning / Recuperação Pós-Poda) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0609/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0609/REPORT.md#axia-ja) |
| `B-0610` — Sobrecarga de Índices CSR/CSC em Esparsidade Não-Estruturada e Restrição 2:4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0610/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0610/REPORT.md#axia-ja) |
| `B-0611` — Gargalo de Posto em LoRA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0611/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0611/REPORT.md#axia-ja) |
| `B-0612` — Colapso de Roteamento e Load Imbalance em Mixture-of-Experts (MoE) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0612/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0612/REPORT.md#axia-ja) |
| `B-0613` — Instabilidade de Router Flip em MoE Quantizado | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0613/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0613/REPORT.md#axia-ja) |
| `B-0614` — Custo de Comunicação All-to-All em MoE Esparso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0614/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0614/REPORT.md#axia-ja) |
| `B-0615` — Descarte de Tokens em MoE (Token Dropping / Capacity Factor) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0615/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0615/REPORT.md#axia-ja) |
| `B-0616` — Arrependimento de Roteamento Top-1 / Top-2 em MoE Esparso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0616/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0616/REPORT.md#axia-ja) |
| `B-0617` — Parede de Memória de Parâmetros Totais vs Ativos em MoE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0617/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0617/REPORT.md#axia-ja) |
| `B-0618` — Interferência Pós-Fusão em Especialistas MoE e Falha OOD em Roteadores | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0618/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0618/REPORT.md#axia-ja) |
| `B-0619` — Desvanecimento e Explosão de Gradiente e Platôs Estéreis | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0619/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0619/REPORT.md#axia-ja) |
| `B-0620` — Colapso de Posto (Rank Collapse) e Colapso de Representação (Dimensional Collapse) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0620/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0620/REPORT.md#axia-ja) |
| `B-0621` — Degeneração de Representação (Anisotropia / Cone Effect em Embeddings) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0621/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0621/REPORT.md#axia-ja) |
| `B-0622` — Quebra de Isometria Dinâmica em Redes Profundas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0622/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0622/REPORT.md#axia-ja) |
| `B-0623` — Deriva de Estatísticas de Batch Normalization e Saturação de LayerNorm | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0623/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0623/REPORT.md#axia-ja) |
| `B-0624` — Crescimento de Variância Pre-LN e Instabilidade de Gradiente Post-LN | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0624/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0624/REPORT.md#axia-ja) |
| `B-0625` — Viés Espectral (Frequency Principle) e Regime Lazy / Barreira NTK | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0625/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0625/REPORT.md#axia-ja) |
| `B-0626` — Colapso de Propagação de Sinal na Inicialização | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0626/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0626/REPORT.md#axia-ja) |
| `B-0627` — Fenômeno Slingshot e Mecanismo de Catapulta | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0627/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0627/REPORT.md#axia-ja) |
| `B-0628` — Viés de Simplicidade Extrema e Fenômeno de Dying ReLU | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0628/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0628/REPORT.md#axia-ja) |
| `B-0629` — Fome de Gradiente (Gradient Starvation), Co-Adaptação e Shattered Gradients | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0629/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0629/REPORT.md#axia-ja) |
| `B-0630` — Instabilidade de Treinamento em Escala (Loss Spikes / Z-Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0630/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0630/REPORT.md#axia-ja) |
| `B-0631` — Limite de Estabilidade de Taxa de Aprendizado (Edge of Stability) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0631/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0631/REPORT.md#axia-ja) |
| `B-0632` — Estagnação de Gradiente em BFloat16 e Erro de Arredondamento FP4/FP8/INT4 | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0632/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0632/REPORT.md#axia-ja) |
| `B-0633` — Overflow/Underflow de LogSumExp em Softmax Finito | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0633/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0633/REPORT.md#axia-ja) |
| `B-0634` — Paisagem Não-Convexa, Mínimos Locais, Pontos de Sela e Mal-Condicionamento da Hessiana | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0634/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0634/REPORT.md#axia-ja) |
| `B-0635` — Parede O(P^2)/O(P^3) de Otimização de Segunda Ordem e Instabilidade K-FAC / Shampoo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0635/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0635/REPORT.md#axia-ja) |
| `B-0636` — Escalamento Dimensional O(d) em Otimização Zeroth-Order | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0636/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0636/REPORT.md#axia-ja) |
| `B-0637` — Explosão Combinatória de Busca de Hiperparâmetros | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0637/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0637/REPORT.md#axia-ja) |
| `B-0638` — Lacuna de Otimização SGD vs Adam sob Ruído de Cauda Pesada | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0638/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0638/REPORT.md#axia-ja) |
| `B-0639` — Limite de Paralelização de Batch Grande (Critical Batch Size) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0639/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0639/REPORT.md#axia-ja) |
| `B-0640` — Stale Gradients em Treino Distribuído Assíncrono | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0640/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0640/REPORT.md#axia-ja) |
| `B-0641` — Barreira de Sincronização de Pipeline Parallelism (Pipeline Bubble) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0641/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0641/REPORT.md#axia-ja) |
| `B-0642` — Activation Checkpointing Compute-Memory Tradeoff | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0642/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0642/REPORT.md#axia-ja) |
| `B-0643` — Gargalo de Comunicação em ZeRO / FSDP e All-Reduce em Tensor Parallelism | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0643/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0643/REPORT.md#axia-ja) |
| `B-0644` — Bolha de Memória de Estados do Otimizador (AdamW 12–16 B/Parâmetro) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0644/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0644/REPORT.md#axia-ja) |
| `B-0645` — Piso de Ruído em Otimizadores de Baixo Posto (GaLore / Adafactor) e Variância QSGD | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0645/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0645/REPORT.md#axia-ja) |
| `B-0646` — Client Drift em Aprendizado Federado Heterogêneo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0646/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0646/REPORT.md#axia-ja) |
| `B-0647` — Barreira de Decodificação Autoregressiva (Memory-Bandwidth Bound Generation) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0647/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0647/REPORT.md#axia-ja) |
| `B-0648` — Limite de Aceitação em Decodificação Especulativa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0648/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0648/REPORT.md#axia-ja) |
| `B-0649` — Viés de Exposição e Autoregressive Drift | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0649/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0649/REPORT.md#axia-ja) |
| `B-0650` — Viés de Degeneração em Amostragem (Top-p Repetition vs Incoherence) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0650/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0650/REPORT.md#axia-ja) |
| `B-0651` — Problema da Inversão de Probabilidade em LLMs (Likelihood Trap) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0651/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0651/REPORT.md#axia-ja) |
| `B-0652` — Overconfidence / Miscalibration em Redes Profundas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0652/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0652/REPORT.md#axia-ja) |
| `B-0653` — Problema da Multimodalidade em Geração Paralela Não-Autoregressiva | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0653/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0653/REPORT.md#axia-ja) |
| `B-0654` — Barreira de Coerência em Modelos de Linguagem por Difusão Discreta | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0654/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0654/REPORT.md#axia-ja) |
| `B-0655` — Saturação de Destilação de Conhecimento (Capacity Gap / Perda de Emergência / Estilo vs Raciocínio) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0655/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0655/REPORT.md#axia-ja) |
| `B-0656` — Assimetria Forward KL vs Reverse KL em Destilação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0656/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0656/REPORT.md#axia-ja) |
| `B-0657` — Glitches de Tokenização BPE e Imposto de Tokenização em Idiomas de Baixo Recurso | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0657/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0657/REPORT.md#axia-ja) |
| `B-0658` — Maldição da Reversão (Reversal Curse) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0658/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0658/REPORT.md#axia-ja) |
| `B-0659` — Aprendizado de Atalhos (Shortcut Learning / Efeito Clever Hans) e Subespecificação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0659/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0659/REPORT.md#axia-ja) |
| `B-0660` — Desvio de Distribuição / Covariável / Conceitual | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0660/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0660/REPORT.md#axia-ja) |
| `B-0661` — Limite de Generalização Composicional (SCAN) e Sistemática (CFQ) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0661/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0661/REPORT.md#axia-ja) |
| `B-0662` — Lacuna de Generalização Fluida e Abstração (ARC-AGI) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0662/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0662/REPORT.md#axia-ja) |
| `B-0663` — Fragilidade Simbólica sob Perturbações Irrelevantes (GSM-Symbolic) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0663/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0663/REPORT.md#axia-ja) |
| `B-0664` — Falha de Extrapolação em Aritmética de N Dígitos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0664/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0664/REPORT.md#axia-ja) |
| `B-0665` — Barreira de Planejamento Clássico em LLMs (PlanBench) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0665/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0665/REPORT.md#axia-ja) |
| `B-0666` — Falha de Invariância Lógica e Belief Bias em LLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0666/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0666/REPORT.md#axia-ja) |
| `B-0667` — Lacuna de Autoformalização (Informal vs Provadores Formais) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0667/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0667/REPORT.md#axia-ja) |
| `B-0668` — Lacuna Gerador-Verificador e Limite de Autocorreção Intrínseca | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0668/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0668/REPORT.md#axia-ja) |
| `B-0669` — Chain-of-Thought Infiel e Overthinking em Modelos de Raciocínio | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0669/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0669/REPORT.md#axia-ja) |
| `B-0670` — Quebra de Coerência em Cadeias Longas de Planejamento (Error Snowballing) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0670/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0670/REPORT.md#axia-ja) |
| `B-0671` — Ciclos de Auto-Depuração Agêntica (Doom Loops) e Fixation | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0671/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0671/REPORT.md#axia-ja) |
| `B-0672` — Falha de Gerenciamento de Estado em Long-Horizon Tool Use | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0672/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0672/REPORT.md#axia-ja) |
| `B-0673` — Alucinação de Esquemas em Tool Use e Slopsquatting | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0673/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0673/REPORT.md#axia-ja) |
| `B-0674` — Distração em Seleção de Ferramentas com Grandes Catálogos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0674/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0674/REPORT.md#axia-ja) |
| `B-0675` — Decaimento por Densidade de Instruções Simultâneas | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0675/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0675/REPORT.md#axia-ja) |
| `B-0676` — Amplificação Composta de Erros em Sistemas Multiagente (p^n) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0676/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0676/REPORT.md#axia-ja) |
| `B-0677` — Deriva de Grounding em Interfaces Gráficas (GUI Grounding Drift) e Latência Computer-Use | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0677/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0677/REPORT.md#axia-ja) |
| `B-0678` — Injeção Direta e Indireta de Prompt e Conflito System vs User | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0678/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0678/REPORT.md#axia-ja) |
| `B-0679` — Sufixos Adversariais Universais e Transferência de Jailbreak | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0679/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0679/REPORT.md#axia-ja) |
| `B-0680` — Exemplos Esponja (Sponge Examples) e Envenenamento de Dados / LoRA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0680/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0680/REPORT.md#axia-ja) |
| `B-0681` — Bajulação por RLHF (Sycophancy) e Lei de Goodhart (Reward Hacking) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0681/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0681/REPORT.md#axia-ja) |
| `B-0682` — Viés de Verbosidade em Modelos de Recompensa | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0682/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0682/REPORT.md#axia-ja) |
| `B-0683` — Colapso de Diversidade Mode-Seeking em DPO/RLHF e Mode Narrowing | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0683/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0683/REPORT.md#axia-ja) |
| `B-0684` — Colapso de Entropia de Política em GRPO / PPO | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0684/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0684/REPORT.md#axia-ja) |
| `B-0685` — Esquecimento de Alinhamento (Alignment Tax) e Alinhamento Superficial | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0685/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0685/REPORT.md#axia-ja) |
| `B-0686` — Lacuna de Generalização Fraco-para-Forte (Weak-to-Strong Gap) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0686/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0686/REPORT.md#axia-ja) |
| `B-0687` — Efeito Cascata e Colapso em Edição de Conhecimento (ROME / MEMIT) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0687/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0687/REPORT.md#axia-ja) |
| `B-0688` — Interferência de Subespaços em Abliteration Multi-Direção (Capability Bleed) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0688/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0688/REPORT.md#axia-ja) |
| `B-0689` — Contaminação e Saturação de Benchmarks | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0689/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0689/REPORT.md#axia-ja) |
| `B-0690` — Viés Posicional e de Ordem em ICL e LLM-as-a-Judge | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0690/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0690/REPORT.md#axia-ja) |
| `B-0691` — Ilusão de Aprendizado de Rótulos em ICL | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0691/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0691/REPORT.md#axia-ja) |
| `B-0692` — Sensibilidade Caótica à Formatação de Prompts | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0692/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0692/REPORT.md#axia-ja) |
| `B-0693` — Vulnerabilidade a Exemplos Adversariais e Overfitting Robusto | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0693/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0693/REPORT.md#axia-ja) |
| `B-0694` — Memorização Verbatim Não-Intencional e Extração de Dados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0694/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0694/REPORT.md#axia-ja) |
| `B-0695` — Dilema Precisão-Interpretabilidade, Superposição e Polissemânticidade | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0695/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0695/REPORT.md#axia-ja) |
| `B-0696` — Matéria Escura, Divisão e Absorção de Características em SAEs e Efeito Hidra | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0696/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0696/REPORT.md#axia-ja) |
| `B-0697` — Super-suavização, Super-compressão, Heterofilia, Contagem de Ciclos, 1-WL, Subgrafos, Curvatura de Ricci e Rewiring em GNNs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0697/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0697/REPORT.md#axia-ja) |
| `B-0698` — Gargalo Latente em DeepSets | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0698/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0698/REPORT.md#axia-ja) |
| `B-0699` — Modality Gap, Modality Laziness e Interferência de Gradientes Multimodal | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0699/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0699/REPORT.md#axia-ja) |
| `B-0700` — Explosão de Normas em Atenção Cruzada Multimodal | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0700/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0700/REPORT.md#axia-ja) |
| `B-0701` — Alucinação por Prior Linguístico em VLMs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0701/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0701/REPORT.md#axia-ja) |
| `B-0702` — Teto de Resolução por Patchificação e Register Tokens em ViTs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0702/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0702/REPORT.md#axia-ja) |
| `B-0703` — Degradação de Leitura de Texto Denso em VLMs (OCR Resolution Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0703/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0703/REPORT.md#axia-ja) |
| `B-0704` — Falha de Raciocínio Espacial 3D (BlindTest) e Barreira de Contagem Visual (Subitizing Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0704/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0704/REPORT.md#axia-ja) |
| `B-0705` — Viés de Textura sobre Forma em CNNs e Quebra de Invariância à Translação | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0705/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0705/REPORT.md#axia-ja) |
| `B-0706` — Inconsistência Trans-Modal em Modelos Unificados | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0706/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0706/REPORT.md#axia-ja) |
| `B-0707` — Alucinação Física, Deriva Temporal e Quebra de Permanência de Objetos em Vídeo Longo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0707/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0707/REPORT.md#axia-ja) |
| `B-0708` — Problema de Janus em Geração 3D Multi-Vista | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0708/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0708/REPORT.md#axia-ja) |
| `B-0709` — Aliasing e Parede de Memória em NeRF e 3D Gaussian Splatting | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0709/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0709/REPORT.md#axia-ja) |
| `B-0710` — Tradeoff Bitrate-Fidelidade em Tokenizadores RVQ de Áudio e Vídeo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0710/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0710/REPORT.md#axia-ja) |
| `B-0711` — Parede de Taxa de Quadros em Tokenizadores Neurais de Áudio e Perda de Prosódia | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0711/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0711/REPORT.md#axia-ja) |
| `B-0712` — Deriva de Timbre em Síntese de Voz Longa e Loops em Silêncio em ASR | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0712/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0712/REPORT.md#axia-ja) |
| `B-0713` — Colapso Posterior em VAEs e Colapso de Codebook em VQ-VAE | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0713/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0713/REPORT.md#axia-ja) |
| `B-0714` — Viés do Estimador Straight-Through (STE) e Colapso de Modo em GANs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0714/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0714/REPORT.md#axia-ja) |
| `B-0715` — Erro de Discretização, Curvatura e NFE vs FID em Modelos de Difusão | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0715/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0715/REPORT.md#axia-ja) |
| `B-0716` — Barreira de Cruzamento de Trajetórias em Rectified Flow | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0716/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0716/REPORT.md#axia-ja) |
| `B-0717` — Quebra de Leis de Conservação em Simuladores Neurais de Física | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0717/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0717/REPORT.md#axia-ja) |
| `B-0718` — Erro Cumulativo e Aliasing em Operadores Neurais (FNO / DeepONet) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0718/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0718/REPORT.md#axia-ja) |
| `B-0719` — Modos de Falha e Rigidez de Gradiente Multi-Objetivo em PINNs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0719/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0719/REPORT.md#axia-ja) |
| `B-0720` — Barreira de Espectralidade em Redes Coordenadas (SIREN) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0720/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0720/REPORT.md#axia-ja) |
| `B-0721` — Explosão de Rigidez e Erro no Método Adjunto Reverso em Neural ODEs | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0721/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0721/REPORT.md#axia-ja) |
| `B-0722` — Deriva de Energia e Transferabilidade em Potenciais Interatômicos Neurais | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0722/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0722/REPORT.md#axia-ja) |
| `B-0723` — Tríade Mortal em Aprendizado por Reforço e Viés de Superestimação em Q-Learning | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0723/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0723/REPORT.md#axia-ja) |
| `B-0724` — Explosão de Variância em Importance Sampling Off-Policy (Curse of Horizon) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0724/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0724/REPORT.md#axia-ja) |
| `B-0725` — Problema de Atribuição de Crédito Temporal e Recompensas Esparsas (Combination Lock) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0725/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0725/REPORT.md#axia-ja) |
| `B-0726` — Acúmulo de Erro de Modelo em MBRL e Coeficiente de Concentrabilidade em RL Offline | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0726/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0726/REPORT.md#axia-ja) |
| `B-0727` — Não-Estacionariedade em Aprendizado Multiagente | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0727/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0727/REPORT.md#axia-ja) |
| `B-0728` — Redundância de Lempel-Ziv (em dados reais estruturados) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0728/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0728/REPORT.md#axia-ja) |
| `B-0729` — Horizonte de Janela Deslizante em LZ77/LZMA | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0729/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0729/REPORT.md#axia-ja) |
| `B-0730` — Parede de RAM de Dicionário em Compressão de Janela Gigante (LZMA / Zstd Memory Wall) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0730/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0730/REPORT.md#axia-ja) |
| `B-0731` — Limite de Profundidade em Context-Tree Weighting (CTW) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0731/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0731/REPORT.md#axia-ja) |
| `B-0732` — Problema de Escape em PPM (Cleary-Witten) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0732/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0732/REPORT.md#axia-ja) |
| `B-0733` — Limite de Redundância de Huffman | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0733/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0733/REPORT.md#axia-ja) |
| `B-0734` — Limite de Precisão de ANS (Asymmetric Numeral Systems) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0734/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0734/REPORT.md#axia-ja) |
| `B-0735` — Sobrecarga de Renormalização em Codificação Aritmética Finita | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0735/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0735/REPORT.md#axia-ja) |
| `B-0736` — Sobrecarga de Metadados em Compressão de Micro-Blocos e Piso de Cabeçalho em Micro-Arquivos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0736/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0736/REPORT.md#axia-ja) |
| `B-0737` — Perda de Eficiência de Contexto em Compressão Paralela por Particionamento de Blocos | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0737/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0737/REPORT.md#axia-ja) |
| `B-0738` — Aproximação de Gramática Mínima, Construção em Fluxo Contínuo e Limite de Re-Pair | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0738/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0738/REPORT.md#axia-ja) |
| `B-0739` — Minimização de Runs de BWT, Macro Schemes e Dicionário Estático Ótimo | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0739/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0739/REPORT.md#axia-ja) |
| `B-0740` — Barreira de Acesso Aleatório em Dados Comprimidos (Rank/Select / SLP / Índice FM / r-Index / Árvores de Sufixos Comprimidas / LZ77 / Grafos de Wheeler) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0740/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0740/REPORT.md#axia-ja) |
| `B-0741` — Barreira de Compressão de Imagens por Entropia Perceptual (Ballé) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0741/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0741/REPORT.md#axia-ja) |
| `B-0742` — Barreira de Compressão de Nuvens de Pontos 3D (Octree / V-PCC), Campos de Luz 4D e Malhas Planares | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0742/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0742/REPORT.md#axia-ja) |
| `B-0743` — Saturação de Precisão em Compressão com Perdas Iterativa (Generation Loss) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0743/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0743/REPORT.md#axia-ja) |
| `B-0744` — Limite Empírico de Entropia do Texto Natural (~1–1,5 Bits/Caractere) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0744/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0744/REPORT.md#axia-ja) |
| `B-0745` — Aliasing (Serrilhamento Espectral), Vazamento Espectral e Fenômeno Picket-Fence na DFT | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0745/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0745/REPORT.md#axia-ja) |
| `B-0746` — Ruído de Quantização, Limite SQNR, Distorção Delta-Sigma e Ciclos Limite em Filtros IIR | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0746/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0746/REPORT.md#axia-ja) |
| `B-0747` — Efeito Penhasco (Cliff Effect) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0747/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0747/REPORT.md#axia-ja) |
| `B-0748` — Piso de Erro, Conjuntos de Armadilha, Conjuntos Absorventes e Pseudopalavras em Decodificação LDPC | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0748/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0748/REPORT.md#axia-ja) |
| `B-0749` — Complexidade Exponencial de Viterbi | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0749/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0749/REPORT.md#axia-ja) |
| `B-0750` — Overhead de Grau em Códigos Fountain / LT / Raptor | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0750/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0750/REPORT.md#axia-ja) |
| `B-0751` — Barreira de Deconvolução de Movimento (Motion Blur Zeros) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0751/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0751/REPORT.md#axia-ja) |
| `B-0752` — Problema da Abertura em Estimação de Fluxo Óptico | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0752/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0752/REPORT.md#axia-ja) |
| `B-0753` — Ambiguidade de Correspondência Estéreo em Superfícies Sem Textura | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0753/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0753/REPORT.md#axia-ja) |
| `B-0754` — Desenrolamento de Fase (Phase Unwrapping) | **VERIFIED_BROKEN (7/7 PASS)** | [`proof_report.json`](axia_barriers/barriers/B-0754/proof_report.json) · [`REPORT.md`](axia_barriers/barriers/B-0754/REPORT.md#axia-ja) |

- **進捗：** `368 / 811`（45.3761%）。`VERIFIED_BROKEN` 314 件、`VERIFIED_PARADIGM_SHIFT` 54 件、`VERIFIED_FRONTIER_LIMIT` 0 件、`PENDING` 443 件。
- **セクション：** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32。**優先度：** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25。
- **B 種ベンチマーク**（実時間・ハードウェア依存）は PC 使用中には [`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) に保留されます。A 種（厳密な決定論的カウンタ）は常に実行されます。

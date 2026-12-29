<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-102 · Linux x64

**Revisão 2 do compilador** · Os exemplos de assinaturas em português e inglês geram o mesmo binário em cada um dos quatro destinos. O laço direto com `range` dispensa a lista intermediária. Na soma de um milhão de inteiros, o programa em inglês passou de 2.200 para 1.669 bytes no Linux x64. O programa em português manteve 1.669 bytes. A mediana de 16 processos por versão caiu de 9,086 para 0,924 ms. O relógio inclui a criação do processo e a saída. O resultado vale para esse laço. As quatro bancadas da 0.20.0-dev permanecem idênticas byte a byte.

[PT](src/faixa_pt.ax) · [EN](src/faixa_en.ax) · [CSV](resultados/run_02/faixas.csv) · [JSON](resultados/run_02/metadados.json)

[Protocolo / Protocol](README.md#axia-pt) · [CSV](resultados/run_01/assinaturas.csv) · [A/B](resultados/run_01/controles.csv) · [JSON](resultados/run_01/metadados.json)

| Perfil | Plano | Regiões | Automático | Assinaturas | Variação |
|---|---:|---:|---:|---:|---:|
| pares_1 | 2266.5 | 2545.0 | 2292.0 | 1494.0 | -34.08% |
| pares_64 | 1841.5 | 2275.5 | 2128.0 | 1314.5 | -28.62% |
| ineditas_64 | 1710.5 | 2069.0 | 1763.0 | 2574.0 | +50.48% |
| livre_64 | 1441.0 | 1740.0 | 1397.5 | 2024.0 | +40.46% |

Medianas em µs de quatro processos B, incluindo preparação. O lote individual e o lote de 64 reduziram as buscas de 1.024 para 4 ao custo de 1.808 bytes adicionais com k = 10. As 40.960 posições por método coincidiram com a referência. Os casos de chaves inéditas e sem grupos perderam para o plano direto. A medição usa um relógio em microssegundos por lote e soma os intervalos. A preparação das assinaturas vem por último. A ordem das quatro consultas alterna por quadrado latino. Uma primeira tentativa de gerar consultas internas excedeu o intervalo da segunda coordenada. O teste de contagens falhou e a faixa foi corrigida antes da coleta.

Em oito bases separadas, a verificação comparou 17.160 pares de linhas, 21.120 distâncias entre consultas e linhas e 104.640 IDs. A dimensão variou de 0 a 32. O controle modular perdeu uma dimensão porque a coluna de índice 28 é constante. Entre as versões, 15 de 63 controles ultrapassaram +5% na primeira coleta local. O maior aumento foi +17,81% na via protegida de franja. É preciso repetir para separar variação da máquina de uma regressão persistente.

<a id="axia-en"></a>

## EXP-102 · Linux x64

**Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list. For a million-integer sum, the Linux x64 English binary shrank from 2,200 to 1,669 bytes and matched the unchanged Portuguese binary. Median elapsed time across 16 processes per version fell from 9.086 to 0.924 ms including process startup and output. This result applies to the loop alone. All four 0.20.0-dev benchmark binaries are unchanged.

[PT](src/faixa_pt.ax) · [EN](src/faixa_en.ax) · [CSV](resultados/run_02/faixas.csv) · [JSON](resultados/run_02/metadados.json)

[Protocolo / Protocol](README.md#axia-en) · [CSV](resultados/run_01/assinaturas.csv) · [A/B](resultados/run_01/controles.csv) · [JSON](resultados/run_01/metadados.json)

| Case | Plan | Regions | Auto | Signatures | Change |
|---|---:|---:|---:|---:|---:|
| pares_1 | 2266.5 | 2545.0 | 2292.0 | 1494.0 | -34.08% |
| pares_64 | 1841.5 | 2275.5 | 2128.0 | 1314.5 | -28.62% |
| ineditas_64 | 1710.5 | 2069.0 | 1763.0 | 2574.0 | +50.48% |
| livre_64 | 1441.0 | 1740.0 | 1397.5 | 2024.0 | +40.46% |

Median µs across four B processes including setup. Single queries and 64-query batches both went from 1,024 searches to 4, using 1,808 extra bytes at k = 10. All 40,960 IDs per method matched. Unseen keys and ungrouped columns lost to the plan. Batch timings sum microsecond intervals, with signatures prepared last and a balanced Latin square for query order. The first generator exceeded the second coordinate range. The count check caught it before data collection.

Eight other bases covered 17,160 row pairs, 21,120 query distances and 104,640 IDs across 0 to 32 dimensions. Column 28 in the modular control is constant. Of 63 historical controls, 15 exceeded +5% locally, peaking at +17.81% for protected fringe queries. Repeat before interpreting timing changes.

<a id="axia-zh"></a>

## EXP-102 · Linux x64

**编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。 一百万个整数求和的英语版 Linux x64 程序从 2,200 字节降至 1,669 字节，与原葡萄牙语版完全相同。每个版本各运行 16 次，含启动和输出的耗时中位数从 9.086 毫秒降至 0.924 毫秒。该结果仅适用于此循环。四个 0.20.0-dev 基准程序的字节均未改变。

[PT](src/faixa_pt.ax) · [EN](src/faixa_en.ax) · [CSV](resultados/run_02/faixas.csv) · [JSON](resultados/run_02/metadados.json)

[Protocolo / Protocol](README.md#axia-zh) · [CSV](resultados/run_01/assinaturas.csv) · [A/B](resultados/run_01/controles.csv) · [JSON](resultados/run_01/metadados.json)

| 场景 | 计划 | 区域 | 自动 | 签名 | 变化 |
|---|---:|---:|---:|---:|---:|
| pares_1 | 2266.5 | 2545.0 | 2292.0 | 1494.0 | -34.08% |
| pares_64 | 1841.5 | 2275.5 | 2128.0 | 1314.5 | -28.62% |
| ineditas_64 | 1710.5 | 2069.0 | 1763.0 | 2574.0 | +50.48% |
| livre_64 | 1441.0 | 1740.0 | 1397.5 | 2024.0 | +40.46% |

四次 B 的中位数，单位为微秒，含准备。逐条及每批 64 条时，搜索均从 1,024 次降至 4 次，k = 10 时额外使用 1,808 字节。每种方法的 40,960 个 ID 均一致。新签名及无法分组的样本慢于固定计划。按批累加微秒时间，最后准备签名，调用顺序使用平衡拉丁方。首次生成的数据超出第二列范围，计数检查发现后已在采集前修正。

另八组数据验证了 17,160 个行对、21,120 个查询距离和 104,640 个 ID，维数为 0 至 32。取模对照中第 28 列为常量。63 项历史对照有 15 项在本地增幅超过 5%，最高为受保护边缘查询的 17.81%。需重复测量后再判断。

<a id="axia-ja"></a>

## EXP-102 · Linux x64

**コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。 100 万個の整数の合計を求める Linux x64 英語版は 2,200 バイトから 1,669 バイトになり、従来のポルトガル語版と一致しました。起動と出力を含む実行時間の中央値は各 16 回で 9.086 ms から 0.924 ms になりました。このループに限った数値です。0.20.0-dev のベンチマーク 4 本の内容は変わりません。

[PT](src/faixa_pt.ax) · [EN](src/faixa_en.ax) · [CSV](resultados/run_02/faixas.csv) · [JSON](resultados/run_02/metadados.json)

[Protocolo / Protocol](README.md#axia-ja) · [CSV](resultados/run_01/assinaturas.csv) · [A/B](resultados/run_01/controles.csv) · [JSON](resultados/run_01/metadados.json)

| 条件 | プラン | 領域 | 自動 | シグネチャ | 変化 |
|---|---:|---:|---:|---:|---:|
| pares_1 | 2266.5 | 2545.0 | 2292.0 | 1494.0 | -34.08% |
| pares_64 | 1841.5 | 2275.5 | 2128.0 | 1314.5 | -28.62% |
| ineditas_64 | 1710.5 | 2069.0 | 1763.0 | 2574.0 | +50.48% |
| livre_64 | 1441.0 | 1740.0 | 1397.5 | 2024.0 | +40.46% |

準備を含む B 4 回の中央値で単位は µs です。1 件ずつでも 64 件ずつでも探索は 1,024 回から 4 回になり、k = 10 で 1,808 バイト追加しました。各方式 40,960 件の ID が一致しました。新規キーとグループのない場合は固定プランより遅くなりました。各バッチのマイクロ秒単位の時間を合計し、シグネチャを最後に準備して呼び出し順は均衡ラテン方格で回しました。最初の生成器は第二座標の範囲を超え、回数検証で発見して収集前に修正しました。

別の 8 データセットで 17,160 行対、21,120 クエリ距離、104,640 ID を照合し、次元は 0 から 32 でした。剰余を使う対照の列 28 は定数です。比較 63 件中 15 件で 5% 超の増加があり、最大は境界での保護方式の 17.81% でした。判定には再測定が必要です。

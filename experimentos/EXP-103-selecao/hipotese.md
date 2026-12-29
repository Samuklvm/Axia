<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-103 · Hipótese

Conferir 92.160 posições de IDs por método em nove perfis e 1.152 lotes. Exigir 68 buscas em pares de 64 e zero construções em ineditas, livre, fim e duas. Medir o tempo total contra o plano fixo e publicar os casos de perda. Os limites funcionais entram na CI. O tempo depende da máquina.

Em um modelo isolado, pagar B para preparar evita uma unidade por uso. Para horizonte h, o ótimo com informação completa custa min(h,B). Ao preparar no uso t, o custo é h se h < t e B + t − 1 caso contrário. A Axia enumera B de 2 a 12, h de 1 a 2B e t de 1 a 2B+1. Verifica a razão determinística 2 − 1/B para t = B e a razão esperada Bᴮ / (Bᴮ − (B−1)ᴮ) com pesos B^(t−1)(B−1)^(B−t) em 1..B, para cada h fixo. São 2.750 pares de decisão e duração e 154 expectativas exatas. É um controle finito de Ski Rental. O seletor real usa votos e enfrenta ganhos variáveis. Essa razão não se transfere ao tempo real.

[Axia](src/horizonte.ax) · [Python](src/referencia.py) · [TXT](resultados/run_01/horizonte.txt) · [Resultados](conclusao.md#axia-pt)

<a id="axia-en"></a>

## EXP-103 · Hypothesis

Check 92,160 ID positions per method in nine profiles and 1,152 batches. Require 68 searches for pairs of 64 and no map in ineditas, livre, fim or duas. Compare total time with the fixed plan and publish losses. CI enforces functional results. Timing depends on hardware.

In a separate ski rental model, setup costs B and saves one unit per use. The offline cost is min(h,B). Buying at t costs h for h < t and B + t − 1 otherwise. Axia checks B = 2..12, h = 1..2B and t = 1..2B+1. It verifies the deterministic ratio 2 − 1/B at t = B and the expected ratio Bᴮ / (Bᴮ − (B−1)ᴮ) using weights B^(t−1)(B−1)^(B−t) over 1..B for each fixed h. These 2,750 pairs and 154 exact expectations are finite controls. The voting selector has variable savings and carries no such timing guarantee.

[Axia](src/horizonte.ax) · [Python](src/referencia.py) · [TXT](resultados/run_01/horizonte.txt) · [Results](conclusao.md#axia-en)

<a id="axia-zh"></a>

## EXP-103 · 假设

九种场景共 1,152 批，每种方法核对 92,160 个 ID 位置。要求每批 64 个配对查询时搜索 68 次，ineditas、livre、fim、duas 不建映射。与固定方案比较总耗时，记录慢的场景。持续集成检查功能结果，时间取决于硬件。

独立的滑雪租赁模型中，准备成本为 B，每次节省一个单位。离线最优为 min(h,B)。第 t 次购买时，若 h < t 则成本为 h，否则为 B + t − 1。Axia 枚举 B = 2..12、h = 1..2B、t = 1..2B+1，验证 t = B 时的确定性比值 2 − 1/B。对每个固定 h，以 1..B 上的 B^(t−1)(B−1)^(B−t) 为权重，期望比值为 Bᴮ / (Bᴮ − (B−1)ᴮ)。共验证 2,750 对参数和 154 个精确期望。实际投票策略的收益可变，不能据此保证耗时。

[Axia](src/horizonte.ax) · [Python](src/referencia.py) · [TXT](resultados/run_01/horizonte.txt) · [结果](conclusao.md#axia-zh)

<a id="axia-ja"></a>

## EXP-103 · 仮説

9 条件、1,152 バッチで各方式の 92,160 件の ID を確認します。64 件のペアで探索 68 回、ineditas、livre、fim、duas で写像の構築 0 回を要求します。固定方式との総時間の差と遅くなった条件を公開します。CI は機能を確認し、時間は機器に依存します。

別のスキーレンタル模型で準備費を B、毎回の節約を 1 とします。事前に期間を知る最適費用は min(h,B)。購入時点 t に対して h < t なら費用は h、それ以外は B + t − 1 です。B = 2..12、h = 1..2B、t = 1..2B+1 を列挙し、t = B の確定的比率 2 − 1/B と、固定した h ごとに 1..B の重み B^(t−1)(B−1)^(B−t) による期待比率 Bᴮ / (Bᴮ − (B−1)ᴮ) を検証します。2,750 組と 154 の厳密な期待値の有限検証であり、節約量の変わる投票方式の時間は保証しません。

[Axia](src/horizonte.ax) · [Python](src/referencia.py) · [TXT](resultados/run_01/horizonte.txt) · [結果](conclusao.md#axia-ja)

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-109 · Soma exata de valores f64

A soma de `2^53, 1, 1, −2^53` devolve 2. A referência em frações exatas confirmou 5.155 totais, incluindo oito que ultrapassam a faixa de um f64.

`soma_f64(v)` recebe uma lista de reais finitos e arredonda o total uma vez, com desempate para o par. `partes_soma_f64(v)` devolve o sinal e 71 dígitos de 30 bits em ordem crescente de peso, com unidade 2⁻¹⁰⁷⁴. Essa representação conserva o total mesmo quando a saída escalar excederia a faixa. `bits_f64` e `f64_de_bits` preservam a representação.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-110](../EXP-110-literais/README.md#axia-pt) · [EXP-111](../EXP-111-utf16/README.md#axia-pt) · [EXP-112](../EXP-112-cauda/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-109 · Exact f64 summation

Summing `2^53, 1, 1, −2^53` returns 2. Exact rational arithmetic confirmed 5,155 totals, including eight outside the f64 output range.

`sum_f64(v)` sums finite f64 inputs with one final rounding to nearest, ties to even. `f64_sum_parts(v)` returns the sign and 71 base-2³⁰ digits, least significant first, in units of 2⁻¹⁰⁷⁴. This preserves the exact total even if the scalar result would overflow. `f64_bits` and `f64_from_bits` preserve the bit pattern.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-110](../EXP-110-literais/README.md#axia-en) · [EXP-111](../EXP-111-utf16/README.md#axia-en) · [EXP-112](../EXP-112-cauda/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-109 · f64 精确求和

对 `2^53, 1, 1, −2^53` 求和得到 2。有理数参考验证了 5,155 个精确总和，其中八个超出 f64 输出范围。

`sum_f64(v)` 仅在有限输入求和结束后舍入一次，取最近值，遇到中点取偶数。`f64_sum_parts(v)` 返回符号和 71 个 30 位数位，低位在前，单位为 2⁻¹⁰⁷⁴。标量结果溢出时仍可获得精确总和。`f64_bits` 和 `f64_from_bits` 保留位模式。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-110](../EXP-110-literais/README.md#axia-zh) · [EXP-111](../EXP-111-utf16/README.md#axia-zh) · [EXP-112](../EXP-112-cauda/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-109 · f64 の正確な総和

`2^53, 1, 1, −2^53` の合計は 2 です。有理数で検証した 5,155 件のうち、8 件は f64 の出力範囲を超えました。

`sum_f64(v)` は有限な値を加算し、最後に 1 回だけ最近接偶数丸めを行います。`f64_sum_parts(v)` は符号と 30 ビットの桁を下位から 71 個返します。単位は 2⁻¹⁰⁷⁴ で、スカラーの範囲を超えた総和も保持します。`f64_bits` と `f64_from_bits` はビット列を保ちます。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-110](../EXP-110-literais/README.md#axia-ja) · [EXP-111](../EXP-111-utf16/README.md#axia-ja) · [EXP-112](../EXP-112-cauda/README.md#axia-ja)

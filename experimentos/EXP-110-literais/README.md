<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-110 · Literais com escapes em tempo linear

O leitor guarda trechos e junta todos ao fechar as aspas. Em um literal com 256 escapes de nova linha, o modelo do alocador prevê 8.200 bytes reservados por literal, ante 36.352. A conta exclui a lista vazia de 24 bytes compartilhada pelo arquivo e não mede o pico de RAM.

`juntar_textos(["A", "xia"])` devolve `"Axia"`. O teste confere 89 literais, nove diagnósticos, cinco rejeições e a precedência de uma função local.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-109](../EXP-109-soma/README.md#axia-pt) · [EXP-111](../EXP-111-utf16/README.md#axia-pt) · [EXP-112](../EXP-112-cauda/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-110 · Linear processing of escaped literals

The lexer collects spans and joins them at the closing quote. For 256 newline escapes the allocator model predicts 8,200 bytes per literal, down from 36,352. This excludes a shared 24-byte empty list per file. Peak memory was not measured.

`join_texts(["A", "xia"])` returns `"Axia"`. Tests cover 89 literals, nine diagnostics, five rejected calls and local function precedence.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-109](../EXP-109-soma/README.md#axia-en) · [EXP-111](../EXP-111-utf16/README.md#axia-en) · [EXP-112](../EXP-112-cauda/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-110 · 线性处理转义字面量

词法分析器在读到结束引号时合并片段。对含 256 个换行转义的字面量，分配器模型预计每个字面量的预留空间从 36,352 字节减到 8,200 字节。未计入每个文件共享的 24 字节空列表，未测量峰值内存。

`join_texts(["A", "xia"])` 返回 `"Axia"`。测试覆盖 89 个字面量、九条诊断、五个拒绝用例及局部函数的优先级。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-109](../EXP-109-soma/README.md#axia-zh) · [EXP-111](../EXP-111-utf16/README.md#axia-zh) · [EXP-112](../EXP-112-cauda/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-110 · エスケープを含むリテラルの線形処理

字句解析器は閉じ引用符で断片を結合します。改行エスケープ 256 個の場合、アロケータのモデルではリテラルごとの確保量が 36,352 バイトから 8,200 バイトに減ります。ファイルごとに共有する空リストの 24 バイトを除き、ピークメモリは測定していません。

`join_texts(["A", "xia"])` は `"Axia"` を返します。89 個のリテラル、9 件の診断、5 件の拒否とローカル関数の優先順位を確認します。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-109](../EXP-109-soma/README.md#axia-ja) · [EXP-111](../EXP-111-utf16/README.md#axia-ja) · [EXP-112](../EXP-112-cauda/README.md#axia-ja)

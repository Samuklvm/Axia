<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-111 · Caminhos UTF-16 no Windows

Para 60 conversões, a reserva de caminhos caiu de 10.208 para 5.536 bytes no piloto Windows x64. Nomes ASCII ocuparam o mesmo espaço. O grupo de 24 ideogramas usou 63,16% menos.

A primeira chamada conta unidades UTF-16, incluindo o terminador. A segunda preenche o espaço. A medição cobre a reserva da conversão. O tempo da chamada adicional ainda precisa ser medido.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-109](../EXP-109-soma/README.md#axia-pt) · [EXP-110](../EXP-110-literais/README.md#axia-pt) · [EXP-112](../EXP-112-cauda/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-111 · UTF-16 paths on Windows

The Windows x64 pilot reduced path storage from 10,208 to 5,536 bytes over 60 conversions. ASCII names used the same space. The 24-ideograph group used 63.16% less.

The first call counts UTF-16 units including the terminator. The second fills the buffer. Only path allocations were measured. Timing the extra call remains open.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-109](../EXP-109-soma/README.md#axia-en) · [EXP-110](../EXP-110-literais/README.md#axia-en) · [EXP-112](../EXP-112-cauda/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-111 · Windows 的 UTF-16 路径

Windows x64 试验中，60 次转换的路径预留空间从 10,208 字节降至 5,536 字节。ASCII 名称不变，24 个汉字组减少 63.16%。

第一次调用计算含终止符的 UTF-16 单元数，第二次写入缓冲区。测量仅覆盖路径分配，尚未测量额外调用的耗时。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-109](../EXP-109-soma/README.md#axia-zh) · [EXP-110](../EXP-110-literais/README.md#axia-zh) · [EXP-112](../EXP-112-cauda/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-111 · Windows の UTF-16 パス

Windows x64 の試験では 60 回の変換でパスの確保量が 10,208 バイトから 5,536 バイトに減りました。ASCII 名は同量で、漢字 24 文字のグループは 63.16% 減少しました。

最初の呼び出しで終端を含む UTF-16 単位数を求め、次の呼び出しでバッファに書き込みます。測定はパスの確保量に限り、追加呼び出しの時間は未測定です。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-109](../EXP-109-soma/README.md#axia-ja) · [EXP-110](../EXP-110-literais/README.md#axia-ja) · [EXP-112](../EXP-112-cauda/README.md#axia-ja)

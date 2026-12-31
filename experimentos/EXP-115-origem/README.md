<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-115 · Origem dos tokens no compilador

O leitor guarda um caminho por leitura e combina o número da linha e o índice do arquivo em um inteiro por token. Para os mesmos 33.053 tokens do piloto Windows x64, essas duas colunas passaram de 528.848 para 264.640 bytes de dados úteis. O cálculo exclui capacidade ociosa e as demais estruturas.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-113](../EXP-113-listas/README.md#axia-pt) · [EXP-114](../EXP-114-softmax/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-115 · Source locations in the compiler

The lexer stores a path per file read and combines the line number and file index into one integer per token. For the same 33,053 tokens in the Windows x64 pilot, the two columns went from 528,848 to 264,640 bytes of payload. Unused capacity and other structures are excluded.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-113](../EXP-113-listas/README.md#axia-en) · [EXP-114](../EXP-114-softmax/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-115 · 编译器中的词元来源

每次读取只保存一次文件路径，每个词元的行号和文件索引合并存入一个整数。在 Windows x64 试验中，对同样的 33,053 个词元，两列的有效数据量从 528,848 字节降至 264,640 字节。计算不含闲置容量及其他结构。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-113](../EXP-113-listas/README.md#axia-zh) · [EXP-114](../EXP-114-softmax/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-115 · コンパイラのトークン位置情報

読み込みごとにパスを一度だけ保持し、行番号とファイル番号を一つの整数に格納します。Windows x64 の試験で同じ 33,053 トークンを表す 2 列のデータは、528,848 バイトから 264,640 バイトに減りました。未使用容量と他の構造は除外しています。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-113](../EXP-113-listas/README.md#axia-ja) · [EXP-114](../EXP-114-softmax/README.md#axia-ja)

### Reprodução

[Hipótese](hipotese.md) · [Código do teste](src/verificar.py) · [Resultados e limites](conclusao.md)

Na raiz do repositório, substitua o último argumento pelo caminho do compilador nativo.

```sh
python -B experimentos/EXP-115-origem/src/verificar.py CAMINHO_AXIA
```

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-113 · Crescimento de listas no fim da arena

O Core pode expandir a tabela da lista no próprio endereço quando ela termina no cursor e o bloco ainda comporta a nova capacidade. Na lista isolada foram 32.760 bytes de reserva para 4.092 inteiros, ante 65.176 na 0.25. Duas listas intercaladas usaram 7.728 bytes nas duas versões.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-114](../EXP-114-softmax/README.md#axia-pt) · [EXP-115](../EXP-115-origem/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-113 · Growing lists at the end of an arena

A list can grow in place when its backing array ends at the cursor and the current block has room. The isolated list of 4,092 integers used 32,760 bytes instead of 65,176 in 0.25. Two interleaved lists used 7,728 bytes in both versions.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-114](../EXP-114-softmax/README.md#axia-en) · [EXP-115](../EXP-115-origem/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-113 · 在内存区末尾扩展列表

若列表数据的末端正好位于分配指针且当前内存块空间充足，就可以原地扩容。单个 4,092 整数列表的预留空间从 0.25 版的 65,176 字节减至 32,760 字节。两个交错扩容的列表在两个版本中都用了 7,728 字节。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-114](../EXP-114-softmax/README.md#axia-zh) · [EXP-115](../EXP-115-origem/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-113 · アリーナ末尾でのリスト拡張

配列の末尾が確保位置と一致し、現在のブロックに余裕があれば、その場で拡張できます。整数 4,092 個のリストを単独で拡張すると、確保量は 0.25 の 65,176 バイトから 32,760 バイトに減りました。二つのリストを交互に拡張すると両版とも 7,728 バイトでした。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-114](../EXP-114-softmax/README.md#axia-ja) · [EXP-115](../EXP-115-origem/README.md#axia-ja)

### Reprodução

[Hipótese](hipotese.md) · [Código do teste](src/verificar.py) · [Resultados e limites](conclusao.md)

Na raiz do repositório, substitua o último argumento pelo caminho do compilador nativo.

```sh
python -B experimentos/EXP-113-listas/src/verificar.py CAMINHO_AXIA
```

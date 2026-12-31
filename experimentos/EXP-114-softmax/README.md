<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-114 · Softmax e soma logarítmica de exponenciais

O teste compara os resultados com duas precisões decimais. A subtração do máximo mantém a exponencial no intervalo de zero a um antes da mudança de escala. As entradas que quase se cancelam recebem uma segunda avaliação.

`softmax_f64(v)` devolve as probabilidades na ordem da entrada. `soma_log_exp_f64(v)` calcula o logaritmo natural da soma das exponenciais. As duas funções exigem uma lista não vazia de reais finitos. A referência decimal cobriu 347 vetores e 3.180 probabilidades. Os limites medidos são específicos desses casos.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-113](../EXP-113-listas/README.md#axia-pt) · [EXP-115](../EXP-115-origem/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-114 · Softmax and log-sum-exp

The tests use two decimal precisions. Subtracting the maximum keeps each exponential between zero and one before scaling. A second evaluation handles near cancellation.

`softmax_f64(v)` returns probabilities in input order. `logsumexp_f64(v)` computes the natural logarithm of the sum of exponentials. Both require a nonempty list of finite f64 values. The decimal reference covered 347 vectors and 3,180 probabilities. The measured error bounds apply to those cases.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-113](../EXP-113-listas/README.md#axia-en) · [EXP-115](../EXP-115-origem/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-114 · Softmax 与对数指数和

测试使用两种十进制精度。减去最大值后，缩放前的每个指数项都在零到一之间。对接近相消的输入进行第二次计算。

`softmax_f64(v)` 按输入顺序返回概率。`logsumexp_f64(v)` 计算指数和的自然对数。两者均要求非空的有限浮点数列表。十进制参考覆盖 347 个向量和 3,180 个概率，测得的误差范围仅适用于这些用例。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-113](../EXP-113-listas/README.md#axia-zh) · [EXP-115](../EXP-115-origem/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-114 · Softmax と指数和の対数

二つの十進精度で照合します。最大値を引くと各指数項はスケーリング前に 0 から 1 の範囲に収まります。桁落ちが起きそうな場合は再計算します。

`softmax_f64(v)` は入力順に確率を返します。`logsumexp_f64(v)` は指数和の自然対数を求めます。どちらも有限な実数を含む空でないリストを受け取ります。十進演算で 347 ベクトルと 3,180 個の確率を照合しました。測定した誤差はこれらの例に限られます。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-113](../EXP-113-listas/README.md#axia-ja) · [EXP-115](../EXP-115-origem/README.md#axia-ja)

### Reprodução

[Hipótese](hipotese.md) · [Código do teste](src/referencia.py) · [Resultados e limites](conclusao.md)

Na raiz do repositório, substitua o último argumento pelo caminho do compilador nativo.

```sh
python -B experimentos/EXP-114-softmax/src/referencia.py CAMINHO_AXIA
```

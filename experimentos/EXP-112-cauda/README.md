<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-112 · Recursão terminal direta

Em `retorne f(...);` dentro de `f`, o compilador avalia os argumentos antes de substituir os parâmetros e saltar ao início da função. O piloto completou 200.003 rotações e verificou a inversão de 480 parâmetros.

A otimização só entra quando a chamada direta ocupa o retorno inteiro. Recursão mútua, chamadas internas a expressões e alocações na arena seguem as regras anteriores.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-109](../EXP-109-soma/README.md#axia-pt) · [EXP-110](../EXP-110-literais/README.md#axia-pt) · [EXP-111](../EXP-111-utf16/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-112 · Direct tail recursion

For `return f(...);` inside `f`, the compiler evaluates arguments before replacing parameters and jumping to the function entry. The pilot completed 200,003 rotations and verified a reversal of 480 parameters.

Only a direct call that is the entire return expression qualifies. Mutual recursion, calls inside expressions and arena allocations retain their previous behavior.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-109](../EXP-109-soma/README.md#axia-en) · [EXP-110](../EXP-110-literais/README.md#axia-en) · [EXP-111](../EXP-111-utf16/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-112 · 直接尾递归

对 `f` 中的 `return f(...);`，编译器先求所有实参的值，再替换形参并跳转到函数入口。测试完成了 200,003 次轮换并验证了 480 个参数的逆序传递。

仅当整个返回表达式为直接自调用时才适用。相互递归、表达式中的调用和内存区分配仍遵循原有规则。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-109](../EXP-109-soma/README.md#axia-zh) · [EXP-110](../EXP-110-literais/README.md#axia-zh) · [EXP-111](../EXP-111-utf16/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-112 · 直接末尾再帰

`f` 内の `return f(...);` では全引数を評価してから仮引数を置き換え、関数の先頭に移ります。試験では 200,003 回の回転と 480 引数の反転を確認しました。

戻り式全体が直接の自己呼び出しである場合に適用します。相互再帰、式中の呼び出し、アリーナの割り当ては従来どおりです。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-109](../EXP-109-soma/README.md#axia-ja) · [EXP-110](../EXP-110-literais/README.md#axia-ja) · [EXP-111](../EXP-111-utf16/README.md#axia-ja)

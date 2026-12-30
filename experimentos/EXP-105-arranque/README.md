<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-105 · Reuso de consultas desde o primeiro lote

Em 1.024 consultas diferentes com quatro assinaturas recorrentes, o seletor reduziu as buscas de 68 para 4 em lotes de 64. Em 61 lotes com colisões, a reserva reduziu as buscas de 55 para 17 por lote com a mesma área de trabalho. As duas reduções dependem dos dados.

Em lotes de 16 a 127 consultas, se o primeiro grupo de oito deixar o seletor com um único voto, a Axia confere as oito últimas. Antecipar o reuso exige pelo menos cinco consultas distintas entre as oito primeiras e até quatro triplas. Só antecipa o uso se todas as triplas da cauda já apareceram na primeira janela. A decisão pode errar sobre o miolo. A resposta ainda exige igualdade da assinatura inteira.

[Resultados](conclusao.md) · [Axia](../../axia/rt/selecao_l1.ax) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-106](../EXP-106-lotes/README.md)

### Método e limites

[Critérios](hipotese.md) · [Pares binários](pares.md) · [Controle de nove perfis](../../axia/matematica/controle_selecao.ax) · [Referência independente](src/diferencial.py) · [Regressões](../../axia/testes/arranque.ax)

A confirmação antecipada só ocorre quando a janela inicial deixa um único voto favorável. Um sinal insuficiente mantém esse voto para a chamada seguinte. Se houve dois votos em chamadas diferentes, a via de assinaturas continua disponível. Lotes de até 15 e a partir de 128 consultas preservam a regra anterior. A reserva continua em 1.728 + 32k bytes. Uma tentativa com menos de 25% de acertos em pelo menos oito consultas muda a testemunha e suspende a via por três lotes não vazios.

Em uma base com 16 pares binários certificados, a projeção grava a chave em 16 escritas de 64 bits. A via geral fazia 48. A etapa de certificação inspeciona a base completa antes de aceitar o atalho. Uma falha tardia pode encarecer o preparo.

### Reproduzir a verificação funcional no Windows x64

Execute na raiz da árvore da 0.23 usando uma pasta temporária nova. Para conferir a 0.22, use a [semente anterior](https://github.com/Samuklvm/Axia/tree/6ea7e251a3c2ae1e42610abe4d1698a2b686e865/axia/bin) com o mesmo fonte e substitua `--atual` por `--anterior`.

```powershell
$ax = 'axia/bin/windows-x64/axia.exe'
$d = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$src = 'experimentos/EXP-105-arranque/src'
& $ax build axia/matematica/controle_selecao.ax -o "$d/trilha.exe"
& "$d/trilha.exe" | python -B "$src/arranque.py" --atual
python -B "$src/diferencial.py" $ax
```

Para comparar o tempo, passe ao [comparador](src/arranque.py) os caminhos das duas bancadas e de um diretório de saída ainda inexistente. Os binários são identificados por SHA-256. O programa alterna oito processos na ordem ABBABAAB e preserva os relatórios. Para recalcular as medianas sem executar as bancadas, passe apenas esse diretório.

<a id="axia-en"></a>

## EXP-105 · Reusing results from the first batch

For 1,024 distinct queries with four recurring signatures, the selector cut searches from 68 to 4 in batches of 64. In 61 collision cases, a secondary table cut searches from 55 to 17 per batch using the same workspace. Both reductions depend on the data.

In batches of 16 to 127, Axia checks the last eight queries only if the first window leaves the selector with one vote. Early reuse requires at least five distinct queries and at most four triples in the first eight. Early reuse requires every tail triple to occur in the first window. The middle can still mislead the selector. Returning IDs requires an exact match of the full signature.

[Results](conclusao.md) · [Axia](../../axia/rt/selecao_l1.ax) · [API](../../axia/matematica/README.md#axia-en) · [EXP-106](../EXP-106-lotes/README.md)

<a id="axia-zh"></a>

## EXP-105 · 从首批查询开始复用结果

在四种签名反复出现的 1,024 个不同查询中，每批 64 条时，选择器将搜索次数从 68 次降至 4 次。在 61 组冲突测试中，备用表将每批搜索次数从 55 次降至 17 次，工作区大小不变。两项收益均取决于数据。

对于 16 至 127 条查询的批次，只有首窗口投票后恰好累计一票，Axia 才检查最后八条。提前复用要求前八条中至少有五个不同查询，三元组不超过四种，且尾部所有三元组均在首窗口中出现。中间部分可能导致误判。返回结果仍需完整签名精确匹配。

[结果](conclusao.md) · [Axia](../../axia/rt/selecao_l1.ax) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-106](../EXP-106-lotes/README.md)

<a id="axia-ja"></a>

## EXP-105 · 最初のバッチから検索結果を再利用

4 種類のシグネチャが繰り返される 1,024 件の異なるクエリを 64 件ずつ処理すると、検索回数は 68 回から 4 回に減りました。衝突が起きる 61 ケースでは、作業領域を増やさずに予備表でバッチあたりの検索を 55 回から 17 回に減らしました。効果はデータに依存します。

16～127 件のバッチでは、先頭の窓を判定した後に累計が 1 票の場合に限り、末尾 8 件を確認します。早期の再利用には先頭 8 件の異なるクエリが 5 件以上、三つ組が 4 種類以下で、末尾の三つ組がすべて先頭に現れることが必要です。中央のデータによっては予測が外れます。ID を返すにはシグネチャ全体の一致が必要です。

[結果](conclusao.md) · [Axia](../../axia/rt/selecao_l1.ax) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-106](../EXP-106-lotes/README.md)

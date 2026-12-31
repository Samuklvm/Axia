<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-108 · Ordenação completa e preparo do filtro L1

Em 4.096 linhas permutadas, a consulta com todos os IDs levou de 83,65% a 94,69% menos tempo que na 0.23 nos quatro sistemas testados. A estimativa depende da ordem de entrada. As três rodadas incluem as regressões em listas curtas e quase ordenadas.

Quando k = n e n ≥ 256, a Axia pode ordenar por até cinco bytes da distância. A inserção SIMD continua disponível para dados i27. A ordem dos empates segue os IDs crescentes. O filtro aproveita os vetores distintos e reutiliza o espaço dos códigos para testar extremos.

[Resultados](conclusao.md) · [API](../../axia/matematica/README.md#axia-pt) · [EXP-107](../EXP-107-ordem/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-108 · Full ranking and L1 filter preparation

With 4,096 permuted rows, returning every ID took 83.65% to 94.69% less time than in 0.23 across the four systems. Input order matters. The three runs include regressions on short and nearly sorted lists.

For k = n and n ≥ 256, Axia can sort by up to five bytes of each distance. SIMD insertion remains available for i27 data. Ties follow ascending IDs. Filter preparation processes distinct vectors and uses the code buffer to check extrema.

[Results](conclusao.md) · [API](../../axia/matematica/README.md#axia-en) · [EXP-107](../EXP-107-ordem/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-108 · 完整排序与 L1 过滤器预处理

在四个测试系统上，针对 4,096 行打乱顺序的数据，返回所有 ID 的时间比 0.23 版缩短了 83.65% 至 94.69%。性能取决于输入顺序。三轮报告保留了短列表和接近有序列表上的性能回退。

当 k = n 且 n ≥ 256 时，Axia 可按距离的最多五个字节进行排序。i27 数据仍可使用 SIMD 插入排序。距离相同时按 ID 升序排列。过滤器仅对不同向量编码，并复用编码区来检查极值。

[结果](conclusao.md) · [API](../../axia/matematica/README.md#axia-zh) · [EXP-107](../EXP-107-ordem/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-108 · 全件の順位付けと L1 フィルターの準備

順序を入れ替えた 4,096 行で全 ID を返す時間が、4 環境で 0.23 版より 83.65%～94.69% 短縮されました。効果は入力順に依存します。短い列やほぼ整列済みの列で遅くなった結果も 3 回の記録に含めています。

k = n かつ n ≥ 256 の場合、距離の最大 5 バイトを使って整列できます。i27 データには SIMD 挿入ソートも使います。同距離の ID は昇順です。フィルターの準備では異なるベクトルごとに符号を計算し、符号用の領域を極値の確認に再利用します。

[結果](conclusao.md) · [API](../../axia/matematica/README.md#axia-ja) · [EXP-107](../EXP-107-ordem/README.md#axia-ja)

### Reprodução

Use as sementes ou bancadas das revisões [0.22](https://github.com/Samuklvm/Axia/tree/6ea7e251a3c2ae1e42610abe4d1698a2b686e865/axia), [0.23](https://github.com/Samuklvm/Axia/tree/8fbc5059b073394faa3b4f01da023f1ff2fed319/axia) e desta versão, no mesmo sistema e arquitetura. Substitua os caminhos a partir da raiz. Use um diretório de saída novo. O terceiro comando relê as amostras sem rodar os binários.

```sh
python -B experimentos/EXP-108-filtro/src/referencia_filtro.py ./axia024
python -B experimentos/EXP-108-filtro/src/comparar.py ./bancada023 ./bancada024 ./amostras108
python -B experimentos/EXP-108-filtro/src/comparar.py ./amostras108
```

O filtro ainda confere as distâncias exatas dos candidatos que ficam. A preparação calcula um código por vetor distinto. Se a soma das distâncias L1 a dois cantos opostos é a distância entre eles, todas as coordenadas estão dentro da caixa. A linha não altera os segundos extremos. As duas linhas que podem sair da faixa aparada continuam no caminho com saturação.

Para uma diferença inteira `d` dentro do intervalo e passo `p`, a aproximação por cima do recíproco introduz erro inferior a `d / 2^48 < 2^-21`. Como `1 ≤ p ≤ 2^19`, esse erro fica abaixo da menor distância positiva de `d/p` ao próximo inteiro. Usar o byte dos bits 48 a 55 do produto produz o mesmo quociente inteiro de 0 a 255 nos quatro destinos.

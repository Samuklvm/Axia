<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-104 · Quando a repetição engana o seletor L1

No teste de colisão com 1.024 consultas, a Axia evitou construir um mapa que não teria nenhum acerto. Quando quatro assinaturas se repetiram, manteve as 68 buscas em lotes de 64 e as 19 em chamadas individuais. A nova sonda usa os mesmos 64 bytes. Outra distribuição ainda pode induzir uma escolha cara.

[Axia](../../axia/rt/selecao_l1.ax) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [API](../../axia/matematica/README.md#axia-pt) · [Resultados](conclusao.md#axia-pt)

Cada componente é a distância à linha zero menos a distância a outra linha. A 0.21 somava duas diferenças com pesos 1 e 31. Variações opostas podiam se anular. Agora guardamos ambas e, quando há pelo menos quatro linhas distintas, acrescentamos a diferença para a segunda linha interna. Uma assinatura igual preserva a tripla. A recíproca pode falhar.

Cada diferença tem módulo menor que 2³⁷. As duas partes de 19 bits de c + 2³⁷ cabem nos bits inferiores de dois inteiros com sinal. Cada palavra fica em módulo abaixo de 2⁵⁶. Quatro triplas ocupam 64 bytes. Para até três linhas, bastam as diferenças disponíveis.

`u = 2¹⁹ · t = c + 2³⁷ · (a × u + ⌊t/u⌋, b × u + t mod u)`

O sétimo campo do perfil indica a primeira linha interna. Se houver uma segunda, o seletor usa também a próxima, voltando ao início do intervalo interno quando necessário. Cinco triplas distintas já vetam a janela de oito. As posições restantes contam para a janela, sem novas sondagens. Só uma assinatura completa igual autoriza o reaproveitamento.

### [H₂](src/janelas.ax) · [Python](src/janelas.py) · [4,140](resultados/run_01/janelas.txt)

As 4.140 partições das oito posições passaram pelo seletor real. 2.795 deram um voto. A probabilidade empírica de colisão em duas amostras com reposição é a soma dos quadrados das frequências dividida por 64. As contagens (3,3,1,1) e (4,1,1,1,1) têm a mesma entropia de colisão H₂ = −log₂(20/64), mas decisões opostas. A primeira distribuição cabe nas quatro entradas e a outra não. A enumeração cobre padrões de igualdade e não estima a frequência de uso real.

[sonda.ax](../../axia/testes/sonda.ax) · O teste divide a janela nos sete cortes possíveis e verifica a recuperação. Em outra base, só uma quinta linha revela a mudança. A primeira tentativa falha, a sonda troca de referência e pausa por três lotes. A ordem dos IDs é conferida por força bruta.

### Reproduzir na raiz do repositório em Linux x64

```sh
set -eu
d=$(mktemp -d)
p=experimentos/EXP-104-sonda
axia/bin/linux-x64/axia build "$p/src/janelas.ax" -o "$d/janelas"
"$d/janelas" > "$d/particoes"
python3 -B "$p/src/janelas.py" < "$d/particoes" > "$d/massas"
diff "$p/resultados/run_01/janelas.txt" "$d/massas"
axia/bin/linux-x64/axia build axia/testes/sonda.ax -o "$d/teste"
"$d/teste"
git show b8711dad7c2e8ced6287d0a316c7a757db100ac8:axia/bin/linux-x64/bancada > "$d/anterior"
chmod +x "$d/anterior"
python3 -B "$p/src/sonda.py" "$d/anterior" axia/bin/linux-x64/bancada "$d/AB"
```

<a id="axia-en"></a>

## EXP-104 · When repetition misleads the L1 selector

Across 1,024 queries in the collision test, Axia skipped a map that would have produced zero hits. With four recurring signatures it retained 68 searches in batches of 64 and 19 in single calls. The probe still uses 64 bytes. Other distributions can still trigger costly decisions.

[Axia](../../axia/rt/selecao_l1.ax) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [API](../../axia/matematica/README.md#axia-en) · [Results](conclusao.md#axia-en)

Each component subtracts a row distance from the distance to row zero. The 0.21 sum with weights 1 and 31 allowed cancellation. We keep both differences and add a second interior row when at least four distinct rows exist. Equal signatures imply equal triples. The converse can fail.

Every absolute difference is below 2³⁷. The two 19-bit halves of c + 2³⁷ fit in the low bits of two signed integers. Each word has magnitude below 2⁵⁶. Four triples use 64 bytes. With at most three rows, only available differences are needed.

`u = 2¹⁹ · t = c + 2³⁷ · (a × u + ⌊t/u⌋, b × u + t mod u)`

Profile field seven gives the first interior row. Where available the next interior row is also used, wrapping within the interior. Five distinct triples reject an eight-sample window. Remaining slots advance the window without more probes. Only full signature equality permits reuse.

### [H₂](src/janelas.ax) · [Python](src/janelas.py) · [4,140](resultados/run_01/janelas.txt)

The actual selector tested all 4,140 partitions of eight positions. 2,795 earned one vote. The empirical collision probability for two draws with replacement is the sum of squared counts divided by 64. Counts (3,3,1,1) and (4,1,1,1,1) have the same collision entropy H₂ = −log₂(20/64), yet opposite votes. Only the former fits four slots. Enumeration covers equality patterns without predicting traffic frequencies.

[sonda.ax](../../axia/testes/sonda.ax) · The test splits the window at all seven boundaries and verifies recovery. In a different index only a fifth row exposes the change. The first attempt misses, then the probe rotates and pauses for three batches. Brute force checks ID order.

### Reproduce from the repository root on Linux x64

```sh
set -eu
d=$(mktemp -d)
p=experimentos/EXP-104-sonda
axia/bin/linux-x64/axia build "$p/src/janelas.ax" -o "$d/janelas"
"$d/janelas" > "$d/particoes"
python3 -B "$p/src/janelas.py" < "$d/particoes" > "$d/massas"
diff "$p/resultados/run_01/janelas.txt" "$d/massas"
axia/bin/linux-x64/axia build axia/testes/sonda.ax -o "$d/teste"
"$d/teste"
git show b8711dad7c2e8ced6287d0a316c7a757db100ac8:axia/bin/linux-x64/bancada > "$d/anterior"
chmod +x "$d/anterior"
python3 -B "$p/src/sonda.py" "$d/anterior" axia/bin/linux-x64/bancada "$d/AB"
```

<a id="axia-zh"></a>

## EXP-104 · 重复信号何时会误导 L1 选择器

在 1,024 次查询的碰撞测试中，Axia 避免了构建零命中的映射。四种签名重复时，每批 64 条仍只需搜索 68 次，逐条调用则为 19 次。探测区仍占 64 字节。其他分布仍可能导致代价较高的决策。

[Axia](../../axia/rt/selecao_l1.ax) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [API](../../axia/matematica/README.md#axia-zh) · [结果](conclusao.md#axia-zh)

每个分量为到第零行的距离减去到另一行的距离。0.21 使用权重 1 和 31 求和，差值可能互相抵消。现在保留两个差值，有至少四个不同的行时再加入第二条内部行的差值。相同签名一定产生相同三元组，反之未必。

各差值的绝对值小于 2³⁷。将 c + 2³⁷ 分为两段 19 位，存入两个有符号整数的低位。每个整数的绝对值小于 2⁵⁶，四组三元组共 64 字节。行数不超过三时仅使用已有差值。

`u = 2¹⁹ · t = c + 2³⁷ · (a × u + ⌊t/u⌋, b × u + t mod u)`

状态第七项表示第一条内部参考行。有第二条时，按内部行的循环顺序选取下一条。八个样本中出现五种三元组即可否决该窗口。剩余位置继续计数，无需探测。仅完整签名相同才会复用。

### [H₂](src/janelas.ax) · [Python](src/janelas.py) · [4,140](resultados/run_01/janelas.txt)

实际选择器验证了八个位置的全部 4,140 种划分，其中 2,795 种获得一票。有放回抽样两次的经验碰撞概率为各类计数平方和除以 64。(3,3,1,1) 与 (4,1,1,1,1) 的碰撞熵均为 H₂ = −log₂(20/64)，但只有前者能放入四个槽位。枚举覆盖相等模式，不能预测实际流量频率。

[sonda.ax](../../axia/testes/sonda.ax) · 测试覆盖窗口的七种切分并验证恢复。另一组数据只有第五行能揭示变化。首次尝试未命中，随后参考行轮换并暂停三批。用穷举核对 ID 顺序。

### 在 Linux x64 的仓库根目录复现

```sh
set -eu
d=$(mktemp -d)
p=experimentos/EXP-104-sonda
axia/bin/linux-x64/axia build "$p/src/janelas.ax" -o "$d/janelas"
"$d/janelas" > "$d/particoes"
python3 -B "$p/src/janelas.py" < "$d/particoes" > "$d/massas"
diff "$p/resultados/run_01/janelas.txt" "$d/massas"
axia/bin/linux-x64/axia build axia/testes/sonda.ax -o "$d/teste"
"$d/teste"
git show b8711dad7c2e8ced6287d0a316c7a757db100ac8:axia/bin/linux-x64/bancada > "$d/anterior"
chmod +x "$d/anterior"
python3 -B "$p/src/sonda.py" "$d/anterior" axia/bin/linux-x64/bancada "$d/AB"
```

<a id="axia-ja"></a>

## EXP-104 · 反復が L1 選択器を誤らせるとき

1,024 件の衝突テストで、ヒットが一度もない写像の構築を回避しました。4 種のシグネチャが繰り返される場合、探索は 64 件ずつで 68 回、個別呼び出しで 19 回を維持しました。検査領域は従来どおり 64 バイトです。別の分布では高コストの判断が残ります。

[Axia](../../axia/rt/selecao_l1.ax) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [API](../../axia/matematica/README.md#axia-ja) · [結果](conclusao.md#axia-ja)

各成分は行 0 への距離から別の行への距離を引いた値です。0.21 の重み 1 と 31 の和では相殺が起きました。今回は両方を保持し、異なる行が 4 行以上なら 2 番目の内部行との差も加えます。同じシグネチャなら三つ組も同じですが、逆は限りません。

各差の絶対値は 2³⁷ 未満です。c + 2³⁷ を 19 ビットずつに分け、二つの符号付き整数の下位に格納します。各整数の絶対値は 2⁵⁶ 未満で、4 組は 64 バイトです。3 行以下では利用できる差だけを使います。

`u = 2¹⁹ · t = c + 2³⁷ · (a × u + ⌊t/u⌋, b × u + t mod u)`

プロファイルの第 7 項目は最初の内部行です。内部行が複数なら次の行も循環順で調べます。8 件中 5 種の三つ組で不採用が確定し、残りは位置だけを進めます。再利用には完全なシグネチャの一致が必要です。

### [H₂](src/janelas.ax) · [Python](src/janelas.py) · [4,140](resultados/run_01/janelas.txt)

実際の選択器で 8 位置の全 4,140 分割を検証し、2,795 通りが 1 票を得ました。復元抽出 2 回の経験的衝突確率は各度数の二乗和を 64 で割った値です。(3,3,1,1) と (4,1,1,1,1) は衝突エントロピー H₂ = −log₂(20/64) が同じでも、4 枠に収まるのは前者だけです。列挙は等値パターンを網羅しますが、実際の出現頻度は予測しません。

[sonda.ax](../../axia/testes/sonda.ax) · 全 7 通りの境界で窓を分け、復帰を確認します。別の索引では 5 行目だけが変化を示します。初回の失敗後に参照行を切り替え、3 バッチ休止します。ID の順序は総当たりと照合します。

### Linux x64 のリポジトリ直下で再現

```sh
set -eu
d=$(mktemp -d)
p=experimentos/EXP-104-sonda
axia/bin/linux-x64/axia build "$p/src/janelas.ax" -o "$d/janelas"
"$d/janelas" > "$d/particoes"
python3 -B "$p/src/janelas.py" < "$d/particoes" > "$d/massas"
diff "$p/resultados/run_01/janelas.txt" "$d/massas"
axia/bin/linux-x64/axia build axia/testes/sonda.ax -o "$d/teste"
"$d/teste"
git show b8711dad7c2e8ced6287d0a316c7a757db100ac8:axia/bin/linux-x64/bancada > "$d/anterior"
chmod +x "$d/anterior"
python3 -B "$p/src/sonda.py" "$d/anterior" axia/bin/linux-x64/bancada "$d/AB"
```

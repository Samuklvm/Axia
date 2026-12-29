<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-102 · Assinaturas exatas para buscas L1

**Revisão 2 do compilador** · Os exemplos de assinaturas em português e inglês geram o mesmo binário em cada um dos quatro destinos. O laço direto com `range` dispensa a lista intermediária.

O compilador reconhece `for i in range(a,b)` como um laço de dois limites. A chamada `list_get` com índice literal elegível usa o mesmo acesso de `lista_obter`. A otimização preserva funções declaradas pelo usuário, variáveis com o nome range, concatenação de listas e limites aninhados. A primeira tentativa falhou em `range(0,3)+[9]`. O analisador agora verifica se o fechamento da chamada precede o corpo do laço. A CI compara os programas de assinaturas e executa os casos de regressão.

[PT](../../axia/testes/assinaturas_pt.ax) · [EN](../../axia/testes/signatures.ax) · [range + list](../../axia/testes/expressao_faixa.ax) · [range / list_get](../../axia/testes/nomes_faixa.ax)

[Hipótese](hipotese.md#axia-pt) · [Resultados](conclusao.md#axia-pt) · [Axia PT](../../axia/testes/assinaturas.ax) · [Axia EN](../../axia/testes/signatures.ax)

Em uma base de 1.024 vetores, a Axia reduziu 32 coordenadas a 16 e respondeu a 1.024 consultas internas distintas com quatro buscas. A ordem dos dez vizinhos foi preservada até nas chamadas individuais. O ganho depende da estrutura das colunas e da repetição das assinaturas. A nova via é opcional. Cada assinatura inédita ainda exige uma busca. O preparo percorre os vetores distintos e pode custar mais que a economia.

### Por que a ordem é preservada

A caixa do índice limita cada coordenada da consulta q ao mínimo e ao máximo da coluna. Chame essa projeção de p. Para cada linha x, vale **d(q,x) = d(q,p) + d(p,x)**. O primeiro termo é comum a todos os IDs.

A Axia descarta colunas constantes. Cada coluna com dois valores marca as linhas que diferem da primeira. Colunas com a mesma marcação formam um grupo, mesmo que tenham escalas e sentidos opostos. Nele, S é a soma das distâncias de p à primeira ponta de cada coluna e W é a soma das amplitudes. Uma linha contribui S ou W − S. A coordenada reduzida da linha é 0 ou W. Sua distância a S reproduz exatamente essa contribuição. Eixos restantes conservam seu valor projetado.

Logo a transformação conserva todas as distâncias entre linhas do índice e todas as distâncias da projeção às linhas. Preserva também empates e a ordem por ID. Duas consultas com a mesma chave podem ter distâncias diferentes entre si. Em uma base com (0,0) e (10,10), as consultas (2,8) e (8,2) viram 10 e a distância entre elas cai de 12 para zero. A redução vale para essa estrutura. A barreira geral da linha 2654 permanece aberta.

### Como reproduzir

Na raiz, use uma pasta nova para a coleta. Extraia a bancada anterior da revisão indicada. A execução normal da bancada dispensa Python. No Windows, use os binários .exe e o PowerShell para enviar a saída de geometria.exe ao verificador.

```sh
s=experimentos/EXP-102-assinaturas/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/geometria.ax" -o "$d/geo"
"$d/geo" | python3 -B "$s/geometria.py"
git show 7ba5f507d4c88b555ac196b6c7e984017bf20130:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar.py" "$d/run"
```

[Core](../../axia/rt/assinaturas_l1.ax) · [Benchmark](../../axia/matematica/bancada_assinaturas.ax) · [API](../../axia/matematica/README.md#axia-pt)

<a id="axia-en"></a>

## EXP-102 · Exact signatures for L1 search

**Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list.

The compiler lowers `for i in range(a,b)` to a counted loop and optimizes eligible literal indices in `list_get`. User functions, variables named range, concatenation and nested bounds retain their semantics. The first attempt failed on `range(0,3)+[9]`. The parser now checks that the call ends immediately before the loop body. CI compares the signature binaries and runs regression cases.

[PT](../../axia/testes/assinaturas_pt.ax) · [EN](../../axia/testes/signatures.ax) · [range + list](../../axia/testes/expressao_faixa.ax) · [range / list_get](../../axia/testes/nomes_faixa.ax)

[Hypothesis](hipotese.md#axia-en) · [Results](conclusao.md#axia-en) · [Axia PT](../../axia/testes/assinaturas.ax) · [Axia EN](../../axia/testes/signatures.ax)

On a structured index of 1,024 vectors, Axia reduced 32 coordinates to 16 and answered 1,024 distinct interior queries with four searches. All ten neighbors stayed in order, even across single calls. The benefit depends on the columns and on repeated signatures. This path is opt-in. Every new signature still needs a search. Scanning the distinct vectors during setup can cost more than reuse saves.

### Why ranking is exact

Clip q to the index box to obtain p. For every row x, **d(q,x) = d(q,p) + d(p,x)**. The first term is independent of the ID. Drop constant columns. For each binary column, mark rows different from row zero. Group identical masks, allowing different widths and orientations. Let S sum the distances from p to the first endpoints and W sum the widths. Every row contributes S or W − S, exactly the distance from S to 0 or W. Other columns keep their projected values.

All row-to-row and projected-query-to-row distances survive, including ties by ID. Query pairs need not. In an index containing (0,0) and (10,10), queries (2,8) and (8,2) both map to 10 despite being 12 apart. This restricted construction leaves the general question on line 2654 open.

### Reproduce

Run from the repository root with a fresh output folder. Extract the previous benchmark from the indicated revision. The standalone benchmark needs no Python. On Windows use .exe binaries and pipe the output of geometria.exe to the verifier in PowerShell.

```sh
s=experimentos/EXP-102-assinaturas/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/geometria.ax" -o "$d/geo"
"$d/geo" | python3 -B "$s/geometria.py"
git show 7ba5f507d4c88b555ac196b6c7e984017bf20130:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar.py" "$d/run"
```

[Core](../../axia/rt/assinaturas_l1.ax) · [Benchmark](../../axia/matematica/bancada_assinaturas.ax) · [API](../../axia/matematica/README.md#axia-en)

<a id="axia-zh"></a>

## EXP-102 · L1 检索的精确签名

**编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。

编译器将 `for i in range(a,b)` 编译为计数循环，并优化 `list_get` 中符合条件的常量下标。用户函数、名为 range 的变量、拼接和嵌套边界保留原语义。首次尝试在 `range(0,3)+[9]` 上失败。现在解析器会检查调用结束后是否紧跟循环体。持续集成比较签名示例的二进制文件并执行回归测试。

[PT](../../axia/testes/assinaturas_pt.ax) · [EN](../../axia/testes/signatures.ax) · [range + list](../../axia/testes/expressao_faixa.ax) · [range / list_get](../../axia/testes/nomes_faixa.ax)

[假设](hipotese.md#axia-zh) · [结果](conclusao.md#axia-zh) · [Axia PT](../../axia/testes/assinaturas.ax) · [Axia EN](../../axia/testes/signatures.ax)

在含 1,024 个向量的结构化索引上，Axia 将 32 维缩减为 16 维。1,024 个不同的内部查询只触发了四次搜索。即使逐条调用，十个近邻的顺序也完全一致。收益取决于列的结构及签名的重复程度。 这条路径按需启用。每个新签名仍需一次搜索。准备阶段需要扫描所有不同的向量，开销可能超过复用所节省的时间。

### 为什么排序不变

将查询 q 的每个坐标限制在索引列的最小值与最大值之间，得到 p。对每一行 x 都有 **d(q,x) = d(q,p) + d(p,x)**。第一项与行号无关。去掉常量列。对每个只有两种取值的列，标记与首行取值不同的行。将标记完全相同的列分组，允许方向或幅度不同。令 S 为 p 到各列首端点的距离之和，W 为各列跨度之和。每行的贡献为 S 或 W − S，恰好等于 S 到 0 或 W 的距离。其余列保留投影值。

索引各行之间以及投影到各行的距离完全保留，距离相同时仍按 ID 排序。查询之间的距离可能改变。例如索引为 (0,0) 和 (10,10) 时，(2,8) 和 (8,2) 都映射到 10，原距离是 12。第 2654 行的一般性问题仍未解决。

### 复现步骤

请在仓库根目录运行，使用新的结果目录。从指定版本提取上次的基准程序。单独运行基准不需要 Python。在 Windows 上使用 .exe，并在 PowerShell 中将 geometria.exe 的输出传给验证器。

```sh
s=experimentos/EXP-102-assinaturas/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/geometria.ax" -o "$d/geo"
"$d/geo" | python3 -B "$s/geometria.py"
git show 7ba5f507d4c88b555ac196b6c7e984017bf20130:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar.py" "$d/run"
```

[Core](../../axia/rt/assinaturas_l1.ax) · [Benchmark](../../axia/matematica/bancada_assinaturas.ax) · [API](../../axia/matematica/README.md#axia-zh)

<a id="axia-ja"></a>

## EXP-102 · L1 検索の厳密なシグネチャ

**コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。

コンパイラは `for i in range(a,b)` をカウンタによるループに変換し、`list_get` の対象となる定数添字も最適化します。ユーザー関数、range という変数、連結、入れ子の境界を保持します。最初の試行で `range(0,3)+[9]` が失敗したため、呼び出し直後にループ本体があることを確認します。CI で生成物の比較と回帰テストを行います。

[PT](../../axia/testes/assinaturas_pt.ax) · [EN](../../axia/testes/signatures.ax) · [range + list](../../axia/testes/expressao_faixa.ax) · [range / list_get](../../axia/testes/nomes_faixa.ax)

[仮説](hipotese.md#axia-ja) · [結果](conclusao.md#axia-ja) · [Axia PT](../../axia/testes/assinaturas.ax) · [Axia EN](../../axia/testes/signatures.ax)

構造を持つ 1,024 ベクトルの索引で、Axia は 32 次元を 16 次元に縮約しました。内部の異なる 1,024 件のクエリを 4 回の探索で処理し、1 件ずつ呼んでも上位 10 件の順序が一致しました。効果は列の構造とシグネチャの再利用率に依存します。 この方式は任意で選べます。新しいシグネチャごとに探索が必要です。準備時に異なるベクトルを走査するため、節約時間を上回る場合があります。

### 順位が保存される理由

クエリ q の各座標を列の最小値と最大値の間に収めた点を p とします。全ての行 x で **d(q,x) = d(q,p) + d(p,x)** が成り立ち、第一項は行に依存しません。定数列を除き、値が二つだけの列で先頭行と異なる行に印を付けます。幅や向きが異なっても、印の集合が同じ列はまとめられます。p から先頭側の端点までの距離の総和を S、幅の総和を W とすると、行の寄与は S または W − S であり、S と 0 または W の距離に一致します。残りの列は射影値を使います。

行間と射影から各行までの距離が保たれ、同距離なら ID 順になります。クエリ間の距離は変わり得ます。索引が (0,0) と (10,10) の場合、距離 12 の (2,8) と (8,2) は共に 10 に写ります。2654 行目の一般的な課題は未解決です。

### 再現手順

リポジトリ直下で新しい出力先を使い、指定の版から比較用プログラムを取得します。ベンチマーク単体に Python は不要です。Windows では .exe を使い、PowerShell から geometria.exe の出力を検証器に渡します。

```sh
s=experimentos/EXP-102-assinaturas/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/geometria.ax" -o "$d/geo"
"$d/geo" | python3 -B "$s/geometria.py"
git show 7ba5f507d4c88b555ac196b6c7e984017bf20130:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar.py" "$d/run"
```

[Core](../../axia/rt/assinaturas_l1.ax) · [Benchmark](../../axia/matematica/bancada_assinaturas.ax) · [API](../../axia/matematica/README.md#axia-ja)

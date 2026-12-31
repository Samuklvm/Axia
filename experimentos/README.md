# Protocolo de Experimentos — Laboratório Axia

Cada experimento vive em sua própria pasta numerada (`EXP-XXX-nome-curto/`) e segue rigorosamente a estrutura abaixo:

```text
experimentos/
└── EXP-XXX-nome-curto/
    ├── hipotese.md          # O que estamos provando/refutando + critérios numéricos falsificáveis
    ├── src/                 # Código limpo, modular, testável e determinístico (seeds fixas)
    ├── resultados/
    │   ├── run_01/          # Dados brutos (.json/.csv) + gráficos (.png) da rodada 1 (IMUTÁVEL)
    │   └── run_02/          # Nova rodada se hiperparâmetros/escopo mudarem (nunca sobrescrever run_01)
    └── conclusao.md         # Análise honesta dos resultados, comparação vs. baselines e próximos passos
```

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

**[EXP-113 · Core 0.26.0-dev · Listas, probabilidades e memória do compilador](EXP-113-listas#axia-pt)** · [EXP-114](EXP-114-softmax#axia-pt) · [EXP-115](EXP-115-origem#axia-pt)

Uma lista de 4.092 inteiros cresceu sem copiar os dados no teste isolado, com 49,74% menos bytes na arena. Duas listas intercaladas não tiveram ganho. O Core também passou a calcular softmax e a soma logarítmica de exponenciais e a guardar o caminho do arquivo uma vez por leitura.

**[EXP-109 · Core 0.25.0-dev · Soma exata de valores f64 e recursão terminal direta](EXP-109-soma#axia-pt)** · [EXP-110](EXP-110-literais#axia-pt) · [EXP-111](EXP-111-utf16#axia-pt) · [EXP-112](EXP-112-cauda#axia-pt)

A soma de `2^53, 1, 1, −2^53` agora pode devolver 2 mesmo quando as unidades se perderiam nas somas intermediárias. A nova operação passou em 5.155 casos com referência racional. O compilador também reutiliza o quadro de pilha na recursão terminal direta, junta textos com uma cópia final e reserva o espaço exato de caminhos UTF-16 no Windows.

**[EXP-107 · Core 0.24.0-dev · Ordenação completa e preparo do filtro L1](EXP-107-ordem#axia-pt)** · [EXP-108](EXP-108-filtro#axia-pt)

Em 4.096 linhas permutadas, a consulta com todos os IDs levou de 83,65% a 94,69% menos tempo que na 0.23 nos quatro sistemas testados. A estimativa depende da ordem de entrada. As três rodadas incluem as regressões em listas curtas e quase ordenadas.

**[EXP-105 · Core 0.23.0-dev · Reuso de consultas desde o primeiro lote](EXP-105-arranque#axia-pt)** · [EXP-106](EXP-106-lotes)

Em 1.024 consultas diferentes com quatro assinaturas recorrentes, o seletor reduziu as buscas de 68 para 4 em lotes de 64. Em 61 lotes com colisões, a reserva reduziu as buscas de 55 para 17 por lote com a mesma área de trabalho. As duas reduções dependem dos dados.

**[EXP-104 · Core 0.22.0-dev · Quando a repetição engana o seletor L1](EXP-104-sonda/README.md#axia-pt)**

No teste de colisão com 1.024 consultas, a Axia evitou construir um mapa que não teria nenhum acerto. Quando quatro assinaturas se repetiram, manteve as 68 buscas em lotes de 64 e as 19 em chamadas individuais. A nova sonda usa os mesmos 64 bytes. Outra distribuição ainda pode induzir uma escolha cara.

**[EXP-103 · Core 0.21.0-dev · Quando usar assinaturas L1](EXP-103-selecao/README.md#axia-pt)**

Em dois fluxos de 1.024 consultas, as primeiras 64 são iguais. Quando o reuso continua, o seletor da Axia faz 68 buscas completas. Quando termina, mantém o plano fixo e evita construir o mapa. O seletor é opcional. Uma previsão ruim pode aumentar o tempo, mas a fila só entrega IDs após conferir a chave exata.

**[EXP-102 · Core 0.20.0-dev · Assinaturas exatas para buscas L1](EXP-102-assinaturas/README.md#axia-pt)**

Em uma base de 1.024 vetores, a Axia reduziu 32 coordenadas a 16 e respondeu a 1.024 consultas internas distintas com quatro buscas. A ordem dos dez vizinhos foi preservada até nas chamadas individuais. O ganho depende da estrutura das colunas e da repetição das assinaturas. A nova via é opcional. Cada assinatura inédita ainda exige uma busca. O preparo percorre os vetores distintos e pode custar mais que a economia.

<a id="axia-en"></a>

**[EXP-113 · Core 0.26.0-dev · Lists, probabilities and compiler memory](EXP-113-listas#axia-en)** · [EXP-114](EXP-114-softmax#axia-en) · [EXP-115](EXP-115-origem#axia-en)

A list of 4,092 integers grew without copying its elements in the isolated test and used 49.74% fewer arena bytes. Two interleaved lists saw no improvement. The Core also adds softmax and log-sum-exp and stores the source path once per file read.

**[EXP-109 · Core 0.25.0-dev · Exact f64 sums and direct tail recursion](EXP-109-soma#axia-en)** · [EXP-110](EXP-110-literais#axia-en) · [EXP-111](EXP-111-utf16#axia-en) · [EXP-112](EXP-112-cauda#axia-en)

The new sum of `2^53, 1, 1, −2^53` returns 2 even when intermediate rounding would lose both units. It passed 5,155 tests against rational arithmetic. The compiler also reuses the stack frame for direct tail recursion, joins strings in a single final copy and sizes UTF-16 path buffers precisely on Windows.

**[EXP-107 · Core 0.24.0-dev · Full ranking and L1 filter preparation](EXP-107-ordem#axia-en)** · [EXP-108](EXP-108-filtro#axia-en)

With 4,096 permuted rows, returning every ID took 83.65% to 94.69% less time than in 0.23 across the four systems. Input order matters. The three runs include regressions on short and nearly sorted lists.

**[EXP-105 · Core 0.23.0-dev · Reusing results from the first batch](EXP-105-arranque#axia-en)** · [EXP-106](EXP-106-lotes)

For 1,024 distinct queries with four recurring signatures, the selector cut searches from 68 to 4 in batches of 64. In 61 collision cases, a secondary table cut searches from 55 to 17 per batch using the same workspace. Both reductions depend on the data.

**[EXP-104 · Core 0.22.0-dev · When repetition misleads the L1 selector](EXP-104-sonda/README.md#axia-en)**

Across 1,024 queries in the collision test, Axia skipped a map that would have produced zero hits. With four recurring signatures it retained 68 searches in batches of 64 and 19 in single calls. The probe still uses 64 bytes. Other distributions can still trigger costly decisions.

**[EXP-103 · Core 0.21.0-dev · When to use L1 signatures](EXP-103-selecao/README.md#axia-en)**

Two streams of 1,024 queries share their first 64 inputs. When reuse continues, the Axia selector performs 68 full searches. When it ends, the selector keeps the fixed plan and skips the map. This is opt-in. A bad forecast can cost time. The cache only returns IDs after checking the exact key.

**[EXP-102 · Core 0.20.0-dev · Exact signatures for L1 search](EXP-102-assinaturas/README.md#axia-en)**

On a structured index of 1,024 vectors, Axia reduced 32 coordinates to 16 and answered 1,024 distinct interior queries with four searches. All ten neighbors stayed in order, even across single calls. The benefit depends on the columns and on repeated signatures. This path is opt-in. Every new signature still needs a search. Scanning the distinct vectors during setup can cost more than reuse saves.

<a id="axia-zh"></a>

**[EXP-113 · Core 0.26.0-dev · 列表、概率与编译器内存](EXP-113-listas#axia-zh)** · [EXP-114](EXP-114-softmax#axia-zh) · [EXP-115](EXP-115-origem#axia-zh)

在单独测试中，含 4,092 个整数的列表扩容时无需复制元素，内存区预留字节数减少 49.74%。两个交错扩容的列表没有节省。Core 还新增了 softmax 和对数指数和计算，并将源文件路径改为每次读取只存一次。

**[EXP-109 · Core 0.25.0-dev · f64 精确求和与直接尾递归](EXP-109-soma#axia-zh)** · [EXP-110](EXP-110-literais#axia-zh) · [EXP-111](EXP-111-utf16#axia-zh) · [EXP-112](EXP-112-cauda#axia-zh)

对 `2^53, 1, 1, −2^53` 求和时，即使逐步舍入会丢掉两个 1，新函数仍返回 2。5,155 个测试用例均通过了有理数参考验证。编译器还会为直接尾递归复用栈帧，一次性合并文本片段，并在 Windows 上精确计算 UTF-16 路径缓冲区大小。

**[EXP-107 · Core 0.24.0-dev · 完整排序与 L1 过滤器预处理](EXP-107-ordem#axia-zh)** · [EXP-108](EXP-108-filtro#axia-zh)

在四个测试系统上，针对 4,096 行打乱顺序的数据，返回所有 ID 的时间比 0.23 版缩短了 83.65% 至 94.69%。性能取决于输入顺序。三轮报告保留了短列表和接近有序列表上的性能回退。

**[EXP-105 · Core 0.23.0-dev · 从首批查询开始复用结果](EXP-105-arranque#axia-zh)** · [EXP-106](EXP-106-lotes)

在四种签名反复出现的 1,024 个不同查询中，每批 64 条时，选择器将搜索次数从 68 次降至 4 次。在 61 组冲突测试中，备用表将每批搜索次数从 55 次降至 17 次，工作区大小不变。两项收益均取决于数据。

**[EXP-104 · Core 0.22.0-dev · 重复信号何时会误导 L1 选择器](EXP-104-sonda/README.md#axia-zh)**

在 1,024 次查询的碰撞测试中，Axia 避免了构建零命中的映射。四种签名重复时，每批 64 条仍只需搜索 68 次，逐条调用则为 19 次。探测区仍占 64 字节。其他分布仍可能导致代价较高的决策。

**[EXP-103 · Core 0.21.0-dev · 何时使用 L1 签名](EXP-103-selecao/README.md#axia-zh)**

两组各 1,024 条查询的前 64 条相同。若复用持续，Axia 选择器只做 68 次完整搜索。若复用停止，选择器沿用固定方案，不构建映射。该功能可选。预测错误可能增加耗时，缓存仅在完整键精确匹配后才返回 ID。

**[EXP-102 · Core 0.20.0-dev · L1 检索的精确签名](EXP-102-assinaturas/README.md#axia-zh)**

在含 1,024 个向量的结构化索引上，Axia 将 32 维缩减为 16 维。1,024 个不同的内部查询只触发了四次搜索。即使逐条调用，十个近邻的顺序也完全一致。收益取决于列的结构及签名的重复程度。 这条路径按需启用。每个新签名仍需一次搜索。准备阶段需要扫描所有不同的向量，开销可能超过复用所节省的时间。

<a id="axia-ja"></a>

**[EXP-113 · Core 0.26.0-dev · リスト、確率とコンパイラのメモリ](EXP-113-listas#axia-ja)** · [EXP-114](EXP-114-softmax#axia-ja) · [EXP-115](EXP-115-origem#axia-ja)

整数 4,092 個のリストを単独で拡張した試験では、要素をコピーせずに済み、アリーナの確保量が 49.74% 減りました。二つのリストを交互に拡張した場合は変わりませんでした。softmax と指数和の対数を計算する関数が加わり、ソースのパスは読み込みごとに一度だけ記録されます。

**[EXP-109 · Core 0.25.0-dev · f64 の正確な総和と直接末尾再帰](EXP-109-soma#axia-ja)** · [EXP-110](EXP-110-literais#axia-ja) · [EXP-111](EXP-111-utf16#axia-ja) · [EXP-112](EXP-112-cauda#axia-ja)

`2^53, 1, 1, −2^53` の合計は、途中の丸めで二つの 1 が消える場合でも新しい関数では 2 になります。有理数を使った 5,155 件の照合に合格しました。直接末尾再帰ではスタックフレームを再利用し、文字列の断片は最後にまとめてコピーします。Windows では UTF-16 パスの必要な容量を計算します。

**[EXP-107 · Core 0.24.0-dev · 全件の順位付けと L1 フィルターの準備](EXP-107-ordem#axia-ja)** · [EXP-108](EXP-108-filtro#axia-ja)

順序を入れ替えた 4,096 行で全 ID を返す時間が、4 環境で 0.23 版より 83.65%～94.69% 短縮されました。効果は入力順に依存します。短い列やほぼ整列済みの列で遅くなった結果も 3 回の記録に含めています。

**[EXP-105 · Core 0.23.0-dev · 最初のバッチから検索結果を再利用](EXP-105-arranque#axia-ja)** · [EXP-106](EXP-106-lotes)

4 種類のシグネチャが繰り返される 1,024 件の異なるクエリを 64 件ずつ処理すると、検索回数は 68 回から 4 回に減りました。衝突が起きる 61 ケースでは、作業領域を増やさずに予備表でバッチあたりの検索を 55 回から 17 回に減らしました。効果はデータに依存します。

**[EXP-104 · Core 0.22.0-dev · 反復が L1 選択器を誤らせるとき](EXP-104-sonda/README.md#axia-ja)**

1,024 件の衝突テストで、ヒットが一度もない写像の構築を回避しました。4 種のシグネチャが繰り返される場合、探索は 64 件ずつで 68 回、個別呼び出しで 19 回を維持しました。検査領域は従来どおり 64 バイトです。別の分布では高コストの判断が残ります。

**[EXP-103 · Core 0.21.0-dev · L1 シグネチャを使う条件](EXP-103-selecao/README.md#axia-ja)**

各 1,024 件の二つの列で先頭 64 件は同じです。再利用が続く場合、Axia の選択器は 68 回の完全探索を行います。再利用が止まる場合は固定方式を保ち、写像を作りません。この機能は任意です。予測の誤りは時間を増やし得ますが、ID を返す前にキャッシュで完全なキーを照合します。

**[EXP-102 · Core 0.20.0-dev · L1 検索の厳密なシグネチャ](EXP-102-assinaturas/README.md#axia-ja)**

構造を持つ 1,024 ベクトルの索引で、Axia は 32 次元を 16 次元に縮約しました。内部の異なる 1,024 件のクエリを 4 回の探索で処理し、1 件ずつ呼んでも上位 10 件の順序が一致しました。効果は列の構造とシグネチャの再利用率に依存します。 この方式は任意で選べます。新しいシグネチャごとに探索が必要です。準備時に異なるベクトルを走査するため、節約時間を上回る場合があります。

[EXP-101 · Escolha e suspensão do cache de regiões L1](EXP-101-cache/README.md)

[EXP-100 · Reuso exato de classificações L1 e políticas de substituição](EXP-100-regioes/README.md) · [Resultados e pior caso com seis chaves](EXP-100-regioes/conclusao.md)

[EXP-099 · Custo de confirmar a retomada da busca L1](EXP-099-retomada/README.md)

[EXP-098 · Adaptação da busca L1 entre lotes](EXP-098-fluxo/README.md)

[EXP-097 · Escolha local do plano de busca L1](EXP-097-plano/README.md)

[EXP-096 · Filtro de bytes para busca L1 exata](EXP-096-filtro/README.md)

[EXP-095 · Busca exata em blocos contíguos e intercalados](EXP-095-blocos/README.md)

[EXP-094 · Poda exata de distâncias L1 em consultas distintas](EXP-094-poda/README.md)

[EXP-093 · Consultas L1 em lote e memória reutilizável](EXP-093-lotes/README.md)

[EXP-092 · Estabilidade das medições e custo da escolha do plano X](EXP-092-medicoes/README.md)

[EXP-091 · Escolha de estratégia, pares reversíveis e contador de energia](EXP-091-adaptativo/README.md)

[EXP-090 · Custo das faixas horizontais no Core 0.8.1-dev](EXP-090-faixas/README.md) · [EXP-089 · Córtex Q16 e índice L1](EXP-089-cortex/README.md)

## Checklist Obrigatório de Todo Experimento

1. **Hipótese pré-registrada:** critérios numéricos de sucesso e falha definidos em `hipotese.md` antes da execução.
2. **Smoke tests & testes unitários:** verificação automática de estabilidade numérica (`NaN`-free), fluxo de gradiente e equivalência de limites antes do benchmark completo.
3. **Metadados automáticos no `.json`:**
   - `git_commit`
   - `timestamp`
   - `seeds`
   - `hardware` (CPU, GPU, RAM)
   - `versoes_bibliotecas`
   - `hiperparametros`
   - `tempo_execucao_segundos`
4. **Avaliação em inferência dura real:** sempre reportar métricas do operador discreto real e o gap em relação à relaxação diferenciável usada no treinamento.
5. **Preservação de resultados negativos:** falhas, divergências e derrotas para baselines são documentadas com diagnóstico causal completo.

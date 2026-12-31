# Axia Core 0.26.0-dev

Compile um programa Axia ou recompile o próprio compilador usando apenas um executável e arquivos `.ax`. O analisador, o verificador de tipos, os geradores x86-64 e AArch64, os formatos ELF e PE e a biblioteca de execução estão escritos em Axia. Não é preciso instalar Python, C, Zig, montador, linker, bibliotecas de terceiros ou pacotes de desenvolvimento.

Esta é uma prévia para programas de console em **Linux e Windows, em x64 e ARM64**. O arquivo executável de partida de cada sistema fica em `bin`. Ele já contém a biblioteca de execução para os dois sistemas. Para compilar seus próprios programas, basta copiar o executável compatível com sua máquina.

O [perfil de busca Q16](matematica/README.md#córtex-q16-e-busca-l1) é o primeiro caminho nativo para um exemplo de `axia_lang/examples`. Ele inclui a codificação de oito passos e a recuperação exata das linhas do índice compactado. Os demais perfis de IA e o Mako completo continuam no caminho de compatibilidade.

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

**[EXP-113 · Core 0.26.0-dev · Listas, probabilidades e memória do compilador](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-pt)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-pt) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-pt)

Uma lista de 4.092 inteiros cresceu sem copiar os dados no teste isolado, com 49,74% menos bytes na arena. Duas listas intercaladas não tiveram ganho. O Core também passou a calcular softmax e a soma logarítmica de exponenciais e a guardar o caminho do arquivo uma vez por leitura.

**[EXP-109 · Core 0.25.0-dev · Soma exata de valores f64 e recursão terminal direta](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-pt)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-pt) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-pt) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-pt)

A soma de `2^53, 1, 1, −2^53` agora pode devolver 2 mesmo quando as unidades se perderiam nas somas intermediárias. A nova operação passou em 5.155 casos com referência racional. O compilador também reutiliza o quadro de pilha na recursão terminal direta, junta textos com uma cópia final e reserva o espaço exato de caminhos UTF-16 no Windows.

**[EXP-107 · Core 0.24.0-dev · Ordenação completa e preparo do filtro L1](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-pt)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-pt)

Em 4.096 linhas permutadas, a consulta com todos os IDs levou de 83,65% a 94,69% menos tempo que na 0.23 nos quatro sistemas testados. A estimativa depende da ordem de entrada. As três rodadas incluem as regressões em listas curtas e quase ordenadas.

**[EXP-105 · Core 0.23.0-dev · Reuso de consultas desde o primeiro lote](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-pt)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

Em 1.024 consultas diferentes com quatro assinaturas recorrentes, o seletor reduziu as buscas de 68 para 4 em lotes de 64. Em 61 lotes com colisões, a reserva reduziu as buscas de 55 para 17 por lote com a mesma área de trabalho. As duas reduções dependem dos dados.

**[EXP-104 · Core 0.22.0-dev · Quando a repetição engana o seletor L1](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-pt)**

No teste de colisão com 1.024 consultas, a Axia evitou construir um mapa que não teria nenhum acerto. Quando quatro assinaturas se repetiram, manteve as 68 buscas em lotes de 64 e as 19 em chamadas individuais. A nova sonda usa os mesmos 64 bytes. Outra distribuição ainda pode induzir uma escolha cara.

**[EXP-103 · Core 0.21.0-dev · Quando usar assinaturas L1](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-pt)**

Em dois fluxos de 1.024 consultas, as primeiras 64 são iguais. Quando o reuso continua, o seletor da Axia faz 68 buscas completas. Quando termina, mantém o plano fixo e evita construir o mapa. O seletor é opcional. Uma previsão ruim pode aumentar o tempo, mas a fila só entrega IDs após conferir a chave exata.

**Revisão 2 do compilador** · Os exemplos de assinaturas em português e inglês geram o mesmo binário em cada um dos quatro destinos. O laço direto com `range` dispensa a lista intermediária.

**[EXP-102 · Core 0.20.0-dev · Assinaturas exatas para buscas L1](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-pt)**

Em uma base de 1.024 vetores, a Axia reduziu 32 coordenadas a 16 e respondeu a 1.024 consultas internas distintas com quatro buscas. A ordem dos dez vizinhos foi preservada até nas chamadas individuais. O ganho depende da estrutura das colunas e da repetição das assinaturas. A nova via é opcional. Cada assinatura inédita ainda exige uma busca. O preparo percorre os vetores distintos e pode custar mais que a economia.

<a id="axia-en"></a>

**[EXP-113 · Core 0.26.0-dev · Lists, probabilities and compiler memory](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-en)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-en) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-en)

A list of 4,092 integers grew without copying its elements in the isolated test and used 49.74% fewer arena bytes. Two interleaved lists saw no improvement. The Core also adds softmax and log-sum-exp and stores the source path once per file read.

**[EXP-109 · Core 0.25.0-dev · Exact f64 sums and direct tail recursion](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-en)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-en) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-en) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-en)

The new sum of `2^53, 1, 1, −2^53` returns 2 even when intermediate rounding would lose both units. It passed 5,155 tests against rational arithmetic. The compiler also reuses the stack frame for direct tail recursion, joins strings in a single final copy and sizes UTF-16 path buffers precisely on Windows.

**[EXP-107 · Core 0.24.0-dev · Full ranking and L1 filter preparation](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-en)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-en)

With 4,096 permuted rows, returning every ID took 83.65% to 94.69% less time than in 0.23 across the four systems. Input order matters. The three runs include regressions on short and nearly sorted lists.

**[EXP-105 · Core 0.23.0-dev · Reusing results from the first batch](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-en)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

For 1,024 distinct queries with four recurring signatures, the selector cut searches from 68 to 4 in batches of 64. In 61 collision cases, a secondary table cut searches from 55 to 17 per batch using the same workspace. Both reductions depend on the data.

**[EXP-104 · Core 0.22.0-dev · When repetition misleads the L1 selector](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-en)**

Across 1,024 queries in the collision test, Axia skipped a map that would have produced zero hits. With four recurring signatures it retained 68 searches in batches of 64 and 19 in single calls. The probe still uses 64 bytes. Other distributions can still trigger costly decisions.

**[EXP-103 · Core 0.21.0-dev · When to use L1 signatures](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-en)**

Two streams of 1,024 queries share their first 64 inputs. When reuse continues, the Axia selector performs 68 full searches. When it ends, the selector keeps the fixed plan and skips the map. This is opt-in. A bad forecast can cost time. The cache only returns IDs after checking the exact key.

**Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list.

**[EXP-102 · Core 0.20.0-dev · Exact signatures for L1 search](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-en)**

On a structured index of 1,024 vectors, Axia reduced 32 coordinates to 16 and answered 1,024 distinct interior queries with four searches. All ten neighbors stayed in order, even across single calls. The benefit depends on the columns and on repeated signatures. This path is opt-in. Every new signature still needs a search. Scanning the distinct vectors during setup can cost more than reuse saves.

<a id="axia-zh"></a>

**[EXP-113 · Core 0.26.0-dev · 列表、概率与编译器内存](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-zh)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-zh) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-zh)

在单独测试中，含 4,092 个整数的列表扩容时无需复制元素，内存区预留字节数减少 49.74%。两个交错扩容的列表没有节省。Core 还新增了 softmax 和对数指数和计算，并将源文件路径改为每次读取只存一次。

**[EXP-109 · Core 0.25.0-dev · f64 精确求和与直接尾递归](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-zh)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-zh) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-zh) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-zh)

对 `2^53, 1, 1, −2^53` 求和时，即使逐步舍入会丢掉两个 1，新函数仍返回 2。5,155 个测试用例均通过了有理数参考验证。编译器还会为直接尾递归复用栈帧，一次性合并文本片段，并在 Windows 上精确计算 UTF-16 路径缓冲区大小。

**[EXP-107 · Core 0.24.0-dev · 完整排序与 L1 过滤器预处理](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-zh)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-zh)

在四个测试系统上，针对 4,096 行打乱顺序的数据，返回所有 ID 的时间比 0.23 版缩短了 83.65% 至 94.69%。性能取决于输入顺序。三轮报告保留了短列表和接近有序列表上的性能回退。

**[EXP-105 · Core 0.23.0-dev · 从首批查询开始复用结果](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-zh)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

在四种签名反复出现的 1,024 个不同查询中，每批 64 条时，选择器将搜索次数从 68 次降至 4 次。在 61 组冲突测试中，备用表将每批搜索次数从 55 次降至 17 次，工作区大小不变。两项收益均取决于数据。

**[EXP-104 · Core 0.22.0-dev · 重复信号何时会误导 L1 选择器](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-zh)**

在 1,024 次查询的碰撞测试中，Axia 避免了构建零命中的映射。四种签名重复时，每批 64 条仍只需搜索 68 次，逐条调用则为 19 次。探测区仍占 64 字节。其他分布仍可能导致代价较高的决策。

**[EXP-103 · Core 0.21.0-dev · 何时使用 L1 签名](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-zh)**

两组各 1,024 条查询的前 64 条相同。若复用持续，Axia 选择器只做 68 次完整搜索。若复用停止，选择器沿用固定方案，不构建映射。该功能可选。预测错误可能增加耗时，缓存仅在完整键精确匹配后才返回 ID。

**编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。

**[EXP-102 · Core 0.20.0-dev · L1 检索的精确签名](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-zh)**

在含 1,024 个向量的结构化索引上，Axia 将 32 维缩减为 16 维。1,024 个不同的内部查询只触发了四次搜索。即使逐条调用，十个近邻的顺序也完全一致。收益取决于列的结构及签名的重复程度。 这条路径按需启用。每个新签名仍需一次搜索。准备阶段需要扫描所有不同的向量，开销可能超过复用所节省的时间。

<a id="axia-ja"></a>

**[EXP-113 · Core 0.26.0-dev · リスト、確率とコンパイラのメモリ](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-113-listas#axia-ja)** · [EXP-114](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-114-softmax#axia-ja) · [EXP-115](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-115-origem#axia-ja)

整数 4,092 個のリストを単独で拡張した試験では、要素をコピーせずに済み、アリーナの確保量が 49.74% 減りました。二つのリストを交互に拡張した場合は変わりませんでした。softmax と指数和の対数を計算する関数が加わり、ソースのパスは読み込みごとに一度だけ記録されます。

**[EXP-109 · Core 0.25.0-dev · f64 の正確な総和と直接末尾再帰](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-109-soma#axia-ja)** · [EXP-110](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-110-literais#axia-ja) · [EXP-111](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-111-utf16#axia-ja) · [EXP-112](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-112-cauda#axia-ja)

`2^53, 1, 1, −2^53` の合計は、途中の丸めで二つの 1 が消える場合でも新しい関数では 2 になります。有理数を使った 5,155 件の照合に合格しました。直接末尾再帰ではスタックフレームを再利用し、文字列の断片は最後にまとめてコピーします。Windows では UTF-16 パスの必要な容量を計算します。

**[EXP-107 · Core 0.24.0-dev · 全件の順位付けと L1 フィルターの準備](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-107-ordem#axia-ja)** · [EXP-108](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-108-filtro#axia-ja)

順序を入れ替えた 4,096 行で全 ID を返す時間が、4 環境で 0.23 版より 83.65%～94.69% 短縮されました。効果は入力順に依存します。短い列やほぼ整列済みの列で遅くなった結果も 3 回の記録に含めています。

**[EXP-105 · Core 0.23.0-dev · 最初のバッチから検索結果を再利用](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-105-arranque#axia-ja)** · [EXP-106](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-106-lotes)

4 種類のシグネチャが繰り返される 1,024 件の異なるクエリを 64 件ずつ処理すると、検索回数は 68 回から 4 回に減りました。衝突が起きる 61 ケースでは、作業領域を増やさずに予備表でバッチあたりの検索を 55 回から 17 回に減らしました。効果はデータに依存します。

**[EXP-104 · Core 0.22.0-dev · 反復が L1 選択器を誤らせるとき](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-104-sonda#axia-ja)**

1,024 件の衝突テストで、ヒットが一度もない写像の構築を回避しました。4 種のシグネチャが繰り返される場合、探索は 64 件ずつで 68 回、個別呼び出しで 19 回を維持しました。検査領域は従来どおり 64 バイトです。別の分布では高コストの判断が残ります。

**[EXP-103 · Core 0.21.0-dev · L1 シグネチャを使う条件](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-103-selecao#axia-ja)**

各 1,024 件の二つの列で先頭 64 件は同じです。再利用が続く場合、Axia の選択器は 68 回の完全探索を行います。再利用が止まる場合は固定方式を保ち、写像を作りません。この機能は任意です。予測の誤りは時間を増やし得ますが、ID を返す前にキャッシュで完全なキーを照合します。

**コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。

**[EXP-102 · Core 0.20.0-dev · L1 検索の厳密なシグネチャ](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-102-assinaturas#axia-ja)**

構造を持つ 1,024 ベクトルの索引で、Axia は 32 次元を 16 次元に縮約しました。内部の異なる 1,024 件のクエリを 4 回の探索で処理し、1 件ずつ呼んでも上位 10 件の順序が一致しました。効果は列の構造とシグネチャの再利用率に依存します。 この方式は任意で選べます。新しいシグネチャごとに探索が必要です。準備時に異なるベクトルを走査するため、節約時間を上回る場合があります。

A 0.19 inclui [seleção automática do cache L1](matematica/README.md#seleção-automática-do-cache-l1). Aplique `preparar_cache_l1` uma vez ao plano e passe o objeto aos lotes seguintes. A sondagem tem um custo e pode errar sobre o interior do lote. Os IDs continuam exatos. Confira as [medições e os contraexemplos](https://github.com/Samuklvm/Axia/blob/main/experimentos/EXP-101-cache/conclusao.md).

A 0.18 oferece [busca L1 por regiões](matematica/README.md#busca-l1-por-regiões). Para consultas diferentes que preservam a ordem dos vizinhos, `RegioesL1` pode servir quatro respostas entre lotes. Para escolher a política, confira o custo sem reaproveitamento e o caso de seis chaves em que a política de retorno faz uma busca por pedido no [EXP-100](https://github.com/Samuklvm/Axia/blob/main/experimentos/EXP-100-regioes/conclusao.md).

A 0.17 [mede descartes sem classificar vizinhos](matematica/README.md#retomada-da-busca-por-blocos). O fluxo pode confirmar uma estratégia de blocos suspensa com quatro pares de duas buscas. Uma volta parcial ou uma medição inconclusiva preserva a comparação completa. [Resultados do EXP-099](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-099-retomada).

A 0.16 oferece um [fluxo de busca L1](matematica/README.md#fluxo-de-busca-l1) para quem recebe lotes sucessivos sem saber se a amostra inicial continuará representativa. A Axia mede uma alternativa depois de dois sinais favoráveis, suspende escolhas que perderam utilidade e testa quando retomá-las. Para manter a escolha inicial, continue passando o plano diretamente. [Medições e limites do EXP-098](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-098-fluxo).

A 0.15 inclui o [plano de busca L1](matematica/README.md#plano-de-busca-l1). Com uma amostra anterior e uma previsão de uso, o Core compara uma alternativa ao índice padrão. O plano só muda se a economia prevista cobrir o preparo e a busca alternativa for pelo menos 10% mais rápida na amostra. A escolha dura enquanto o objeto existir. [Resultados e limites do EXP-097](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-097-plano).

A 0.14 permite [filtrar candidatos com 32 bytes por ID](matematica/README.md#filtro-de-bytes). O filtro calcula um limite inferior da distância L1. Somente distâncias originais entram no ranking. Para consultas repetidas sobre a mesma base, prepare o filtro uma vez e compare os custos com o plano padrão. [Método e medições do EXP-096](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-096-filtro).

A 0.13 oferece [busca L1 por blocos](matematica/README.md#busca-por-blocos). Um diretório opcional resume grupos de 32 linhas e conserva os IDs originais. Ele também testa colunas quando detecta que os blocos consecutivos não podem eliminar candidatos em uma matriz completa de até 2.048 linhas. O índice padrão continua disponível. [Método e medições do EXP-095](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-095-blocos).

A 0.12 permite [interromper distâncias L1](matematica/README.md#poda-exata) quando a soma parcial já exclui o candidato. O teste independe da repetição de consultas. O bloco `[poda_l1]` do TXT registra os cortes fora das medições de tempo. Em x64, o Core também recompõe quatro prefixos contíguos por volta de laço nas grades. [Resultados do EXP-094](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-094-poda).

Na 0.11, a consulta ao índice L1 é compactada uma vez. Para consultar vários vetores, use [`topk_l1_lote_em`](matematica/README.md#consultas-em-lote) com uma saída e uma área de trabalho reutilizáveis. A [bancada de lotes](matematica/bancada_lotes.ax) compara cada ID com a busca direta. [Resultados do EXP-093](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-093-lotes).

Na 0.10, a [bancada](#qualidade-das-medições) detecta oscilações e o Core acelera a seleção de faixas de uma linha e a distância L1. [Medições nas quatro plataformas](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-092-medicoes).

O [guia da 0.9](matematica/README.md#escolher-e-calibrar-a-busca) mostra como comparar os planos L1 no computador que vai executar o programa. A seleção inicial usa as repetições da base. A calibração é opcional e tem custo próprio. Recompile o programa para aproveitar a nova busca.

## Matemática nativa

O [exemplo de leituras ponderadas](matematica/projecoes.ax) acompanha a diferença entre as vendas de duas colunas de uma loja. Com `projetar_em`, o programa recebe essa diferença após cada ajuste e a grade final. Se basta uma leitura da grade atual, use `produto_interno`. Consulte os [formatos e limites](matematica/README.md#leituras-ponderadas).

Para somar valores por região, use `retangulos_em(grade, largura, operacoes)`. O Core compara a soma direta com três maneiras de registrar diferenças nas bordas. Ele escolhe a que escreve menos elementos da grade, contando a conversão e a reconstrução. As funções `zeta_em` e `mobius_em` também funcionam em mais de duas dimensões. Veja o [guia com exemplos](matematica/README.md#grades-e-subconjuntos).

Com `saltar(f,x,k)`, um programa pode avançar ou recuar em uma permutação sem visitar os passos intermediários. O Core testa a regra de movimento em cada estado e, quando possível, substitui o índice de ciclos por uma [composição de fórmulas afins](matematica/README.md#saltos-afins). O código do programa permanece igual.

Com `@jato`, o compilador gera uma rotina de valor, gradiente e Hessiana para uma fórmula polinomial. Com `@previsao`, ele encontra o menor conjunto de estados suficiente para reproduzir todas as observações futuras de uma permutação finita. Rode `audit matematica/previsao.ax` para conferir um caso com redução e um controle sem redução. O [guia](matematica/README.md) cobre também a inversa, a informação descartada, a simulação de energia e os pesos ternários. A [prévia 0.1.0](https://github.com/Samuklvm/Axia/releases/tag/axia-core-v0.1.0) permanece disponível separadamente.

## Escolha o binário da máquina que vai executar o programa

Cada compilador abaixo gera os quatro alvos. Para conferir qual versão está em execução, use `axia version`. Para escolher outro destino ao compilar, use `--target` seguido pelo nome da primeira coluna. Por padrão, o destino é o do compilador em uso.

| Alvo | Compilador | Teste portátil |
|---|---|---|
| `windows-x64` | [axia.exe](bin/windows-x64/axia.exe) | [bancada.exe](bin/windows-x64/bancada.exe) |
| `windows-arm64` | [axia.exe](bin/windows-arm64/axia.exe) | [bancada.exe](bin/windows-arm64/bancada.exe) |
| `linux-x64` | [axia](bin/linux-x64/axia) | [bancada](bin/linux-x64/bancada) |
| `linux-arm64` | [axia](bin/linux-arm64/axia) | [bancada](bin/linux-arm64/bancada) |

No Windows, confira o tipo de sistema em Configurações → Sistema → Sobre. No Linux, `uname -m` normalmente mostra `x86_64` para x64 e `aarch64` para ARM64. Use a variante correspondente em todos os caminhos dos exemplos. No Linux, restaure a permissão de execução com `chmod +x` se o descompactador a tiver removido. A compilação cruzada produz um arquivo para executar na plataforma de destino.

### Bancada portátil

Na 0.8.1, o plano X valida o lote e aplica as bordas em uma única passagem pelos registros já validados. Para conferir a mudança, procure `grade_resumo 64 1` no TXT. Depois das dimensões vêm a quantidade de lotes, o plano, os tempos direto e automático em µs, a razão direto/automático e a soma de controle. Uma razão acima de 1 indica vantagem do automático. A soma esperada é 75759104. [Método e resultados do EXP-090](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-090-faixas).

Em uma pasta gravável, execute a [bancada](matematica/bancada.ax) correspondente ao seu sistema. Ela usa uma thread e não solicita privilégios administrativos. Ao final, procure `Axia-bancada-<PID>.txt` na pasta de trabalho. Não há envio automático. O relatório não identifica o modelo de CPU, a conta nem o nome do computador.

- As oito primeiras linhas mantêm as colunas de 0.3.0-dev, com uma rodada curta de aquecimento fora das seis medições. Confira as somas `410628160` e `295104279.222656` em todas as rodadas.
- `[resumo]` mostra mínimo, mediana e máximo em microssegundos, tempo por consulta e vazão. Fator acima de 1 indica vantagem do segundo método. Redução negativa indica que ele demorou mais. `n/d` indica tempo insuficiente para calcular a razão.
- `[passos_fixos]` testa nove distâncias. Compare o laço, `saltar` com um parâmetro e uma fórmula com coeficientes preparados antes de cada lote. O primeiro valor com cinco vitórias em seis é um dado daquela execução. Não há ajuste automático do compilador.
- `[grades]` compara pontos, faixas horizontais, faixas verticais e blocos em uma grade de 128 × 96. Em `grade_us`, as cinco colunas de tempo são direto, X, Y, XY e automático. Em `grade_resumo`, o fator é a mediana direta dividida pela automática na mesma forma. O número de lotes varia entre formas. O controle soma a grade automática após o aquecimento. A bancada confere todas as 12.288 células depois de cada uma das 220 execuções, antes de gravar o relatório.
- `[leituras]` compara três formas de acompanhar uma soma ponderada. Em `leitura_resumo`, o intervalo é o número de alterações por leitura. Com intervalo 1, os três métodos entregam 1.025 valores. Com intervalo 1.024, a releitura calcula só o início e o fim. Os dois outros métodos calculam a série inteira. `fator_reler` e `fator_manual` dividem a mediana de cada controle pela mediana de `projetar_em`. A [bancada](matematica/bancada_leituras.ax) confere as leituras e as grades finais.
- `[cortex_l1]` confere 896 buscas e 14 reconstruções. As colunas de `l1_resumo` são base, linhas, linhas distintas, bytes do índice, mediana do preparo, mediana direta, mediana preparada, razão direta/preparada e soma de controle. Os tempos estão em µs por lote de 64 consultas. O controle `distintas` remove repetições da base.
- `[adaptativo_l1]` registra planos inicial e escolhido, o dobro da mediana em µs para grupos e linhas, a duração da calibração, o tempo de 64 consultas após a escolha e a soma de controle. O plano 0 reutiliza distâncias por grupo. O 1 visita as linhas. O bloco `[cortex_l1]` anterior mede a seleção inicial, sem cobrar a calibração.
- `[lotes_l1]` mede uma sequência de 64 consultas individuais e uma chamada em lote com as mesmas entradas. A primeira série tem 64 consultas distintas e a segunda tem 8. Em `lote_l1_us`, confira as buscas efetivas e a soma de controle. Em `lote_l1_resumo`, confira a quantidade de entradas distintas, o total de rodadas, as duas medianas em µs, o fator individual/lote e os dois estados de estabilidade. Um fator acima de 1 favorece o lote.

- `[poda_l1]` informa base, quantidade de consultas, k, plano, vetores avaliados, cortes, coordenadas calculadas e omitidas e soma dos IDs ponderados. Cada corte dispensa 16 diferenças. O controle `completa` deve mostrar zero cortes. Os números medem o trabalho da busca, sem estimar o consumo de energia.

- `[blocos_l1]` compara três bases em lotes de 64 consultas distintas. Em `bloco_perfil`, o modo 0 usa a busca padrão, 1 agrupa linhas consecutivas e 2 examina colunas. Confira bytes adicionais, centros avaliados, blocos e linhas excluídos, total de linhas e soma ponderada dos IDs. O custo dos centros entra no tempo de busca.
- Em `bloco_resumo`, leia número de rodadas, preparo adicional do diretório, lote padrão e lote com diretório em µs. O fator divide o tempo padrão pelo tempo com diretório. Em seguida vêm as três classificações de estabilidade. Como em `[lotes_l1]`, essas séries têm repetição própria, fora das 69 séries históricas. `--confirmar` força a segunda tentativa também aqui.

- `[pares_reversiveis]` transforma e restaura uma lista ímpar de 4.097 inteiros. [Fórmula e limites](matematica/README.md#pares-reversíveis).
- `[validacao] OK` confirma a grade de derivadas, as voltas longas e todo o ciclo de 4.096 estados. A linha `pares_ciclo=16777216 retornos_ciclo=16777216` registra as comparações diretas e as voltas, fora da medição. Se o arquivo não aparecer, rode a bancada num terminal para ler o diagnóstico. A criação exclusiva preserva um relatório anterior com o mesmo nome.

Para repetir um ensaio, mantenha a carga em segundo plano e o perfil de energia semelhantes. Compare resultados da mesma versão no mesmo equipamento antes de atribuir uma mudança ao compilador.

- `[filtro_l1]` compara o plano padrão com o filtro em cinco bases. Em `filtro_perfil` aparecem bytes adicionais, passo, códigos examinados, descartes, distâncias completas pelo filtro e soma ponderada de IDs. Passo zero indica que o plano padrão atendeu às consultas. Nesse caso os contadores de trabalho do filtro ficam zerados.
- `filtro_resumo` mostra rodadas, preparo adicional, busca padrão e filtrada em µs, razão padrão/filtrada e três diagnósticos. Cada lote usa 64 consultas distintas com dez vizinhos. A verificação cobre 3.200 IDs por método e rodada. As séries são independentes das 69 históricas e aceitam `--confirmar`.

- `[plano_l1]` testa sete casos. Em `plano_us`, as rodadas 1 a 6 estimam o tempo total com uma medição de lote por método. A rodada 7 prepara outro plano e executa todos os lotes. Cada lote de 64 consultas verifica os 640 IDs de cada método. A amostra de calibração é separada da avaliação.
- Em `plano_resumo`, leia horizonte em lotes, preparo, tempos unitários padrão e com plano, total projetado e fator projetado. Os últimos três campos são o ciclo padrão medido, o ciclo medido com preparo e o fator real. Os tempos estão em µs. Um fator menor que 1 indica perda. Essa seção tem seis rodadas fixas mais o ciclo real e não faz parte das 69 séries de estabilidade.

- Em `[assinaturas_l1]`, leia os quatro tempos totais depois do tamanho do lote. A ordem é plano, regiões, automático e assinaturas. Cada total já incorpora o preparo. As quatro colunas seguintes detalham esse custo. Em `pares`, as 1.024 consultas têm quatro chaves. Em `ineditas` e `livre`, cada consulta exige busca.

- Em `[regioes_l1]`, a quarta via usa `CacheL1`. Compare o primeiro número de `cache_resumo` ao primeiro de `regiao_resumo` para o mesmo caso. Ambos incluem o preparo do plano. Os dois números seguintes de `cache_resumo` contam buscas e lotes na via regional. Confira a escolha em `cache_us` e a validação de 107.520 IDs em `cache_validacao`.

- `[regioes_l1]` testa sete perfis de 24 lotes. Os cinco números de `regiao_resumo` após o nome são os tempos totais em µs do plano, de LRU e da política de retorno, seguidos das buscas efetivas de cada cache. Os tempos incluem os preparos específicos. Os quatro resultados guardados podem permanecer entre lotes. Compare `retorno`, `parcial` e `interior`. O rodízio `cinco` ultrapassa a capacidade em uma chave.

- `[fluxo_l1]` compara o índice, o plano fixo e o fluxo adaptativo em nove ciclos. O caso `persistente` repete o lote distante 32 vezes. Os demais usam 24 lotes diferentes cada. `fluxo_inicio` traz o modo inicial, os bytes adicionais e os dois preparos em µs. `fluxo_us` registra a decisão anterior, os dois perfis ao fim do lote e os três tempos. Em `fluxo_us retorno 16`, o último número é o tempo da busca adaptativa no lote de confirmação. As colunas `curtos` e `aceitos` mostram quantas verificações curtas foram tentadas e aprovadas até então. O caso `parcial` inclui 24 perguntas externas no fim do lote 15.
- Em `fluxo_resumo`, os três primeiros números são os totais do índice, do plano com preparo e do fluxo com ambos os preparos. Seguem a razão fixo/fluxo, as comparações completas, as trocas persistentes e o modo final. Acima de 1 o fluxo venceu. Cada caso tem uma medição de ciclo por processo, fora das 69 séries. `fluxo_validacao OK` exige 143.360 IDs corretos em cada método.

### Qualidade das medições

O duplo clique ativa a verificação automática. Para obter duas tentativas de todos os grupos, use `./bin/linux-x64/bancada --confirmar` ou, no PowerShell, `.\bin\windows-x64\bancada.exe --confirmar`. Escolha apenas um modo por execução. A bancada não inspeciona outros processos.

Os dois grupos de `[lotes_l1]` têm quatro séries próprias. Eles seguem os mesmos critérios de repetição e aparecem na sua seção, separados das 69 séries históricas. Use as duas classificações ao avaliar o fator.

Procure a seção `[qualidade]` no TXT. A primeira linha conta 69 séries em 20 grupos. Cada grupo inclui os métodos comparados na mesma carga. `repetido` identifica um grupo executado novamente e `rever` indica qual série ficou inconclusiva.

- `amostra_us` conserva as durações individuais de cada tentativa em ordem de execução.
- `variacao` registra mediana, desvio absoluto mediano (MAD), quantidade de picos, distância entre as medianas da primeira e da segunda metade e motivo principal da decisão.
- `qualidade` mostra o número total de medições, a mediana conjunta e o estado. `estavel` indica uma tentativa sem alerta. `confirmada` exige uma segunda série regular com mediana próxima da primeira e sem leituras de resolução insuficiente. `inconclusiva` pede outra execução antes de atribuir uma diferença à versão.

O grupo se repete se algum tempo for zero, se houver desvio acima de 40% da mediana, MAD acima de 8% ou diferença entre metades acima de 15%. Os três critérios percentuais também exigem mais de 2 µs. Uma mudança de mediana entre tentativas superior a 10% da inicial e a 2 µs deixa o resultado inconclusivo. Esses limites são heurísticos. Uma carga externa constante pode passar sem alerta.

As tabelas anteriores e os contadores de verificações nas respectivas seções se referem à primeira tentativa. A segunda faz as mesmas verificações e entra na seção de qualidade. A calibração opcional do índice, os pares reversíveis e o medidor externo têm protocolos próprios.

### Medir energia

O teste comum deixa a energia como `n/d`. Para registrar energia é necessário um **contador acumulado em microjoules** em um arquivo legível. No Linux, um caminho de zona pode terminar em `energy_uj`. No Windows, use um medidor externo que atualize o arquivo durante a execução. Confira a unidade e a zona medida. Uma potência em watts ou um valor fixo não serve.

```powershell
.\bin\windows-x64\bancada.exe --energia "C:\medidor\energy_uj" 128
```

```sh
./bin/linux-x64/bancada --energia /caminho/da/zona/energy_uj 128
```

Substitua o caminho pelo do medidor. O contador deve fornecer de 1 a 19 dígitos ASCII, entre zero e o máximo de i64, com LF ou CRLF opcional. `sistema.contador_uj(caminho)` devolve −1 se a leitura falhar. As oito janelas alternam busca direta e indexada. Cada janela inclui 1 a 2.048 lotes de 64 consultas, com a construção do índice uma vez na opção indexada. A codificação e o aquecimento ficam fora. O TXT `Axia-energia-<PID>.txt` registra contagens iniciais e finais, duração, trabalho, variação em µJ e consultas por joule. Uma leitura ausente, inválida, parada ou em queda produz `n/d`.

Use janelas longas em relação à frequência de atualização do sensor e curtas em relação ao período de volta do contador. Duas leituras não detectam todas as voltas. A zona inclui outros consumidores. Controle o trabalho em segundo plano e compare apenas a mesma zona e carga. [Método e dados](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-091-adaptativo).

### Cargas para medição externa

Sem argumentos, a bancada continua produzindo o TXT habitual. Para medir a tarefa inteira com instrumentação externa, rode a mesma quantidade de lotes em cada método. Por exemplo, no Windows x64, a partir da pasta `axia`, execute `.\bin\windows-x64\bancada.exe --carga direta 128` e depois `.\bin\windows-x64\bancada.exe --carga indice 128`. Use de 1 a 2.048 lotes. Cada comando imprime `carga_l1`, método, lotes, consultas, soma de controle e microssegundos internos. O programa prepara as entradas e verifica os resultados. O modo `indice` constrói o índice uma vez. Estes comandos não criam TXT nem leem sensores.

## Comece aqui

No pacote extraído, abra a pasta que contém este README. No repositório, entre na pasta `axia`. Escolha um nome de saída novo a cada compilação. O Core se recusa a sobrescrever um arquivo existente.

### Windows x64 · PowerShell

```powershell
$ax = ".\bin\windows-x64\axia.exe"
& $ax version
& $ax check .\exemplos\carga.ax
& $ax build .\exemplos\carga.ax -o .\calculo.exe
.\calculo.exe
```

### Linux x64

```sh
./bin/linux-x64/axia version
./bin/linux-x64/axia check exemplos/carga.ax
./bin/linux-x64/axia build exemplos/carga.ax -o calculo
./calculo
```

A saída de `calculo` deve ser `377848`. No Linux, prefira o pacote tar.gz para preservar a permissão de execução. Se o descompactador remover essa permissão, use `chmod +x bin/linux-x64/axia`.

## Um programa do zero

Salve o trecho em `media.ax` e use `build media.ax -o media.exe` no Windows ou `build media.ax -o media` no Linux com o executável acima.

```axia
fn principais() -> Unit {
    let tempos: Lista[Real] = [12.25, 14.5, 10.75];
    mut soma = 0.0;
    para t em tempos { soma = soma + t; }
    let media = soma / lista_tamanho(tempos);
    imprimir("Tempo médio em ms", formatar_f64(media, 2));
}
```

O resultado é `Tempo médio em ms 12.50`. Por exemplo, `--target linux-arm64` gera um executável para Linux ARM64 a partir de qualquer uma das quatro variantes. O comando `check` valida o código e as referências sem gravar arquivos.

## Reproduzir os compiladores

A cópia inicial de um compilador que compila a si mesmo é chamada de semente. Os comandos abaixo recompilam o Core usando a semente local e verificam se os bytes são iguais aos distribuídos. O Core carrega os módulos ao lado de `axia.ax` e embute os arquivos de `rt/`. Preserve os finais de linha LF para reproduzir os hashes.

### Windows

```powershell
$ax = ".\bin\windows-x64\axia.exe"
& $ax build axia.ax -o segunda.exe
if ($LASTEXITCODE -ne 0) { throw "Falhou a segunda geração" }
.\segunda.exe build axia.ax -o terceira.exe
if ($LASTEXITCODE -ne 0) { throw "Falhou a terceira geração" }
.\terceira.exe build axia.ax --target linux-x64 -o linux
if ($LASTEXITCODE -ne 0) { throw "Falhou a compilação cruzada" }
(Get-FileHash $ax).Hash -eq (Get-FileHash segunda.exe).Hash
(Get-FileHash segunda.exe).Hash -eq (Get-FileHash terceira.exe).Hash
(Get-FileHash .\bin\linux-x64\axia).Hash -eq (Get-FileHash linux).Hash
```

Os três resultados devem ser `True`.

### Linux

```sh
set -e
sha256sum -c SHA256SUMS
env -i PATH= ./bin/linux-x64/axia build axia.ax -o segunda
env -i PATH= ./segunda build axia.ax -o terceira
env -i PATH= ./terceira build axia.ax --target windows-x64 -o windows.exe
cmp bin/linux-x64/axia segunda
cmp segunda terceira
cmp bin/windows-x64/axia.exe windows.exe
```

Os comandos `cmp` terminam silenciosamente se os arquivos forem idênticos. Os hashes publicados em [SHA256SUMS](SHA256SUMS) permitem verificar a integridade. A igualdade demonstra reprodutibilidade. A confiança inicial ainda depende da origem da semente. Há uma [receita de auditoria da primeira geração](origem/README.md).

## Cobertura da prévia

- Funções, recursão, escopos, `let`, `mut`, `se`, `senao`, `enquanto`, `para`, `intervalo` e aliases de controle em inglês. A entrada é `principais()` ou `main()`. Os identificadores usam ASCII.
- `Inteiro` e `i64` têm 64 bits com sinal. Soma, subtração e multiplicação são modulares. A divisão inteira trunca em direção a zero. `Natural` é um alias de inteiro nesta prévia.
- `Real` e `f64` usam SSE2 em x64 e as instruções de ponto flutuante escalar em ARM64. Literais decimais aceitam ponto e até 15 algarismos, sem expoente. Operações mistas promovem inteiros. `formatar_f64` permite 0 a 12 casas e arredonda empates para o par. `texto` usa até 9 casas. A formatação exige valores finitos com parte inteira na faixa de i64.
- `Booleano`, `Unit`, `Texto` e listas homogêneas. Listas de inteiros e de textos permitem um segundo nível. Índices, tamanhos e cortes de texto usam bytes. `minusculo` cobre ASCII. Caminhos e argumentos aceitam UTF-8.
- Módulos `.ax` locais, entrada e saída, relógio, PID, funções de texto, escape JSON e `blake3_texto`. A leitura aceita arquivos regulares de até 64 MiB. `sistema.criar_diretorio` cria um nível. `sistema.salvar_dados` pode substituir dados. `sistema.criar_dados` usa criação exclusiva. `sistema.microssegundos()` mede intervalos por diferença entre leituras e retorna −1 em caso de falha.
- `@mul_zero` e `@no_mul` proíbem o operador de multiplicação no corpo anotado. Essa regra local não audita a cadeia de chamadas. Os contratos finitos com domínio são verificados. A forma antiga `@reversivel` sem domínio e as demais anotações descritivas são metadados.
- A memória de textos e listas fica reservada até o fim do processo. Prefira tarefas finitas. Recursão profunda pode esgotar a pilha. Use fontes confiáveis, pois programas compilados podem acessar arquivos com suas permissões.

## Limites e arquitetura

O Core é o caminho autônomo para este conjunto de recursos. O compilador de compatibilidade em `axia_native`, o interpretador em `axia_lang`, os sensores, os tensores, o treinamento e o Mako Studio ainda têm dependências próprias. O escopo de portabilidade aqui é o Core de console. O Mako completo, macOS, Android, iOS e alvos de 32 bits ficam fora desta matriz. Recursos como FFI, arenas, tipos refinados, proveniência, UI e GPU ficam fora deste pacote. Fontes incompatíveis precisam ser adaptadas. O Core não aciona outro compilador como alternativa.

O Linux usa chamadas do kernel e um ELF estático. O Windows usa apenas `KERNEL32.dll` e `SHELL32.dll` do sistema. Ambos recebem o código de máquina e as constantes diretamente do emissor Axia.

| Arquivo | Função |
|---|---|
| [axia.ax](axia.ax) | CLI, importação do runtime e ordem das fases |
| [leitura.ax](leitura.ax) e [estado.ax](estado.ax) | Tokens, tipos, módulos, símbolos, referências e constantes |
| [comandos.ax](comandos.ax) e [expressoes.ax](expressoes.ax) | Checagem e emissão de comandos e expressões |
| [reais.ax](reais.ax) e [alvo.ax](alvo.ax) | Instruções dos alvos, chamadas e operações escalares |
| [finito.ax](finito.ax) | Verificação exaustiva, classes de preimagem e inversão |
| [rt/cortex.ax](rt/cortex.ax) · [rt/modelo_v4.ax](rt/modelo_v4.ax) | Codificação Q16 R8 e constantes do perfil |
| [rt/amostras.ax](rt/amostras.ax) · [rt/indice_l1.ax](rt/indice_l1.ax) | Entradas sintéticas, consultas, reconstrução e vizinhos L1 |
| [rt/projecoes.ax](rt/projecoes.ax) | Produto interno e histórico de leituras ponderadas |
| [rt/pares.ax](rt/pares.ax) | Levantamento reversível sobre pares de inteiros e reconstrução |
| [rt/incidencia.ax](rt/incidencia.ax) | Transformadas inteiras e seleção de planos para lotes de retângulos |
| [orbitas.ax](orbitas.ax) | Refinamento de classes, verificação de quocientes e índice de ciclos |
| [saltos.ax](saltos.ax) | Verificação da regra afim, índice de coeficientes e código nativo para saltos fixos e variáveis |
| [jatos.ax](jatos.ax) | Grafo de expressões, diferenciação formal e emissão nativa x64 e ARM64 |
| [arm64.ax](arm64.ax) | AArch64, referências a literais, desvios, pilha, registradores e interface do Windows |
| [formato.ax](formato.ax) | Imagens ELF64 e PE32+ |
| [rt/](rt/) | Memória, texto, números, listas, BLAKE3 e serviços do sistema |
| [testes/](testes/) | Casos válidos, rejeição de fontes e erros de execução |

Consulte as [medições históricas da versão 0.1.0](MEDIDAS.md) e os [testes de recompilação nos dois sistemas](https://github.com/Samuklvm/Axia/actions/workflows/axia-core.yml).

### Regressões entre caminhos de execução

O workflow Core roda em todos os pushes e pull requests para `main`, antes da integração.
A matriz nativa continua validando os quatro alvos sem dependências externas.
Uma tarefa adicional em Windows e Linux x64 compara cinco caminhos de execução
(`axia_lang run`, Core recompilado, Stage0 Python, Stage0 C99 e Stage2) com um
oráculo independente, em vez de apenas comparar os compiladores entre si.

A bateria verifica 4.225 pares de inteiros (incluindo negativos e zero), casos acima de 32 e 53 bits, recursão,
listas, texto UTF-8, divisão exata e as fronteiras de divisão inteira, resto e
tamanho de texto, incluindo divisão por zero. Divergências já conhecidas do legado
são registradas como tais e não contam como paridade. Uma divergência inédita ou
uma violação do contrato do Core falha o teste. A validação usa Python e Zig apenas
para executar as ferramentas de compatibilidade, não para compilar o Core.

Para reproduzir em Windows/Linux x64 a partir da raiz do repositório (Python 3.12):

```sh
python -m pip install numpy==2.3.5 ziglang==0.17.1
python scripts/check_execution_parity.py
```

As divergências de referência são explícitas no script: a divisão inteira,
o resto negativo e o comprimento UTF-8 diferem no interpretador legado; a divisão
por zero retorna zero nos compiladores C99 legados, em vez de falhar como no Core.
Cada divergência conhecida tem um ID explícito em `KNOWN_GAPS`. Ao corrigir
uma delas, retire o ID na mesma mudança; o teste falha se a lista não coincidir
com os resultados. Assim, uma correção confirmada não pode reintroduzir o erro
antigo sem falhar. Não adicione novas tolerâncias para contornar a proteção. Isso não prova equivalência de toda a linguagem, nem mede
desempenho.


O job final `Axia Regression Gate` exige sucesso da matriz Core, da paridade
e do empacotamento, inclusive se algum job falhar ou for cancelado. Configure
esse check como obrigatório na proteção de `main` e impeça pushes diretos para
que a barreira também seja imposta pelo GitHub. A prévia de distribuição só é
publicada depois da barreira. Os relatórios de bancada de cada plataforma ficam
nos artefatos de cada execução para comparar resultados e tendências. Tempos de
runners hospedados variam; uma oscilação abaixo da resolução de medição
não constitui prova de perda de capacidade. Nenhum teste finito garante zero
regressões em todos os programas possíveis.

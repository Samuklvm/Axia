<div align="center">

<p align="center">
  <a href="../README.md"><img src="https://img.shields.io/badge/%E2%86%90%20Voltar%20ao%20README-141413?style=for-the-badge" alt="Voltar ao README"></a>
  <a href="MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/Ver%20Novidades%20do%20Mako%20Studio%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Novidades do Mako"></a>
</p>

# ⚡ Axia (`.ax`) — Linguagem, IR SSA, `Axia-ZL0` & Hyper-Forge

**Tudo o que há de novo no compilador, runtime nativo C99/AVX2, shaders Vulkan/WGSL `0-MUL` e codecs Zero-Descarte da Axia.**

</div>

---

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

**[EXP-113 · Core 0.26.0-dev · Listas, probabilidades e memória do compilador](../experimentos/EXP-113-listas#axia-pt)** · [EXP-114](../experimentos/EXP-114-softmax#axia-pt) · [EXP-115](../experimentos/EXP-115-origem#axia-pt)

Uma lista de 4.092 inteiros cresceu sem copiar os dados no teste isolado, com 49,74% menos bytes na arena. Duas listas intercaladas não tiveram ganho. O Core também passou a calcular softmax e a soma logarítmica de exponenciais e a guardar o caminho do arquivo uma vez por leitura.

**[EXP-109 · Core 0.25.0-dev · Soma exata de valores f64 e recursão terminal direta](../experimentos/EXP-109-soma#axia-pt)** · [EXP-110](../experimentos/EXP-110-literais#axia-pt) · [EXP-111](../experimentos/EXP-111-utf16#axia-pt) · [EXP-112](../experimentos/EXP-112-cauda#axia-pt)

A soma de `2^53, 1, 1, −2^53` agora pode devolver 2 mesmo quando as unidades se perderiam nas somas intermediárias. A nova operação passou em 5.155 casos com referência racional. O compilador também reutiliza o quadro de pilha na recursão terminal direta, junta textos com uma cópia final e reserva o espaço exato de caminhos UTF-16 no Windows.

**[EXP-107 · Core 0.24.0-dev · Ordenação completa e preparo do filtro L1](../experimentos/EXP-107-ordem#axia-pt)** · [EXP-108](../experimentos/EXP-108-filtro#axia-pt)

Em 4.096 linhas permutadas, a consulta com todos os IDs levou de 83,65% a 94,69% menos tempo que na 0.23 nos quatro sistemas testados. A estimativa depende da ordem de entrada. As três rodadas incluem as regressões em listas curtas e quase ordenadas.

**[EXP-105 · Core 0.23.0-dev · Reuso de consultas desde o primeiro lote](../experimentos/EXP-105-arranque#axia-pt)** · [EXP-106](../experimentos/EXP-106-lotes)

Em 1.024 consultas diferentes com quatro assinaturas recorrentes, o seletor reduziu as buscas de 68 para 4 em lotes de 64. Em 61 lotes com colisões, a reserva reduziu as buscas de 55 para 17 por lote com a mesma área de trabalho. As duas reduções dependem dos dados.

**[EXP-104 · Core 0.22.0-dev · Quando a repetição engana o seletor L1](../experimentos/EXP-104-sonda/README.md#axia-pt)**

No teste de colisão com 1.024 consultas, a Axia evitou construir um mapa que não teria nenhum acerto. Quando quatro assinaturas se repetiram, manteve as 68 buscas em lotes de 64 e as 19 em chamadas individuais. A nova sonda usa os mesmos 64 bytes. Outra distribuição ainda pode induzir uma escolha cara.

**[EXP-103 · Core 0.21.0-dev · Quando usar assinaturas L1](../experimentos/EXP-103-selecao/README.md#axia-pt)**

Em dois fluxos de 1.024 consultas, as primeiras 64 são iguais. Quando o reuso continua, o seletor da Axia faz 68 buscas completas. Quando termina, mantém o plano fixo e evita construir o mapa. O seletor é opcional. Uma previsão ruim pode aumentar o tempo, mas a fila só entrega IDs após conferir a chave exata.

**Revisão 2 do compilador** · Os exemplos de assinaturas em português e inglês geram o mesmo binário em cada um dos quatro destinos. O laço direto com `range` dispensa a lista intermediária.

**[EXP-102 · Core 0.20.0-dev · Assinaturas exatas para buscas L1](../experimentos/EXP-102-assinaturas/README.md#axia-pt)**

Em uma base de 1.024 vetores, a Axia reduziu 32 coordenadas a 16 e respondeu a 1.024 consultas internas distintas com quatro buscas. A ordem dos dez vizinhos foi preservada até nas chamadas individuais. O ganho depende da estrutura das colunas e da repetição das assinaturas. A nova via é opcional. Cada assinatura inédita ainda exige uma busca. O preparo percorre os vetores distintos e pode custar mais que a economia.

<a id="axia-en"></a>

**[EXP-113 · Core 0.26.0-dev · Lists, probabilities and compiler memory](../experimentos/EXP-113-listas#axia-en)** · [EXP-114](../experimentos/EXP-114-softmax#axia-en) · [EXP-115](../experimentos/EXP-115-origem#axia-en)

A list of 4,092 integers grew without copying its elements in the isolated test and used 49.74% fewer arena bytes. Two interleaved lists saw no improvement. The Core also adds softmax and log-sum-exp and stores the source path once per file read.

**[EXP-109 · Core 0.25.0-dev · Exact f64 sums and direct tail recursion](../experimentos/EXP-109-soma#axia-en)** · [EXP-110](../experimentos/EXP-110-literais#axia-en) · [EXP-111](../experimentos/EXP-111-utf16#axia-en) · [EXP-112](../experimentos/EXP-112-cauda#axia-en)

The new sum of `2^53, 1, 1, −2^53` returns 2 even when intermediate rounding would lose both units. It passed 5,155 tests against rational arithmetic. The compiler also reuses the stack frame for direct tail recursion, joins strings in a single final copy and sizes UTF-16 path buffers precisely on Windows.

**[EXP-107 · Core 0.24.0-dev · Full ranking and L1 filter preparation](../experimentos/EXP-107-ordem#axia-en)** · [EXP-108](../experimentos/EXP-108-filtro#axia-en)

With 4,096 permuted rows, returning every ID took 83.65% to 94.69% less time than in 0.23 across the four systems. Input order matters. The three runs include regressions on short and nearly sorted lists.

**[EXP-105 · Core 0.23.0-dev · Reusing results from the first batch](../experimentos/EXP-105-arranque#axia-en)** · [EXP-106](../experimentos/EXP-106-lotes)

For 1,024 distinct queries with four recurring signatures, the selector cut searches from 68 to 4 in batches of 64. In 61 collision cases, a secondary table cut searches from 55 to 17 per batch using the same workspace. Both reductions depend on the data.

**[EXP-104 · Core 0.22.0-dev · When repetition misleads the L1 selector](../experimentos/EXP-104-sonda/README.md#axia-en)**

Across 1,024 queries in the collision test, Axia skipped a map that would have produced zero hits. With four recurring signatures it retained 68 searches in batches of 64 and 19 in single calls. The probe still uses 64 bytes. Other distributions can still trigger costly decisions.

**[EXP-103 · Core 0.21.0-dev · When to use L1 signatures](../experimentos/EXP-103-selecao/README.md#axia-en)**

Two streams of 1,024 queries share their first 64 inputs. When reuse continues, the Axia selector performs 68 full searches. When it ends, the selector keeps the fixed plan and skips the map. This is opt-in. A bad forecast can cost time. The cache only returns IDs after checking the exact key.

**Compiler revision 2** · The Portuguese and English signature examples produce identical binaries on each of the four targets. A direct loop over `range` no longer builds a temporary list.

**[EXP-102 · Core 0.20.0-dev · Exact signatures for L1 search](../experimentos/EXP-102-assinaturas/README.md#axia-en)**

On a structured index of 1,024 vectors, Axia reduced 32 coordinates to 16 and answered 1,024 distinct interior queries with four searches. All ten neighbors stayed in order, even across single calls. The benefit depends on the columns and on repeated signatures. This path is opt-in. Every new signature still needs a search. Scanning the distinct vectors during setup can cost more than reuse saves.

<a id="axia-zh"></a>

**[EXP-113 · Core 0.26.0-dev · 列表、概率与编译器内存](../experimentos/EXP-113-listas#axia-zh)** · [EXP-114](../experimentos/EXP-114-softmax#axia-zh) · [EXP-115](../experimentos/EXP-115-origem#axia-zh)

在单独测试中，含 4,092 个整数的列表扩容时无需复制元素，内存区预留字节数减少 49.74%。两个交错扩容的列表没有节省。Core 还新增了 softmax 和对数指数和计算，并将源文件路径改为每次读取只存一次。

**[EXP-109 · Core 0.25.0-dev · f64 精确求和与直接尾递归](../experimentos/EXP-109-soma#axia-zh)** · [EXP-110](../experimentos/EXP-110-literais#axia-zh) · [EXP-111](../experimentos/EXP-111-utf16#axia-zh) · [EXP-112](../experimentos/EXP-112-cauda#axia-zh)

对 `2^53, 1, 1, −2^53` 求和时，即使逐步舍入会丢掉两个 1，新函数仍返回 2。5,155 个测试用例均通过了有理数参考验证。编译器还会为直接尾递归复用栈帧，一次性合并文本片段，并在 Windows 上精确计算 UTF-16 路径缓冲区大小。

**[EXP-107 · Core 0.24.0-dev · 完整排序与 L1 过滤器预处理](../experimentos/EXP-107-ordem#axia-zh)** · [EXP-108](../experimentos/EXP-108-filtro#axia-zh)

在四个测试系统上，针对 4,096 行打乱顺序的数据，返回所有 ID 的时间比 0.23 版缩短了 83.65% 至 94.69%。性能取决于输入顺序。三轮报告保留了短列表和接近有序列表上的性能回退。

**[EXP-105 · Core 0.23.0-dev · 从首批查询开始复用结果](../experimentos/EXP-105-arranque#axia-zh)** · [EXP-106](../experimentos/EXP-106-lotes)

在四种签名反复出现的 1,024 个不同查询中，每批 64 条时，选择器将搜索次数从 68 次降至 4 次。在 61 组冲突测试中，备用表将每批搜索次数从 55 次降至 17 次，工作区大小不变。两项收益均取决于数据。

**[EXP-104 · Core 0.22.0-dev · 重复信号何时会误导 L1 选择器](../experimentos/EXP-104-sonda/README.md#axia-zh)**

在 1,024 次查询的碰撞测试中，Axia 避免了构建零命中的映射。四种签名重复时，每批 64 条仍只需搜索 68 次，逐条调用则为 19 次。探测区仍占 64 字节。其他分布仍可能导致代价较高的决策。

**[EXP-103 · Core 0.21.0-dev · 何时使用 L1 签名](../experimentos/EXP-103-selecao/README.md#axia-zh)**

两组各 1,024 条查询的前 64 条相同。若复用持续，Axia 选择器只做 68 次完整搜索。若复用停止，选择器沿用固定方案，不构建映射。该功能可选。预测错误可能增加耗时，缓存仅在完整键精确匹配后才返回 ID。

**编译器修订版 2** · 葡萄牙语和英语签名示例在四个目标平台上分别生成完全相同的二进制文件。直接遍历 `range` 时无需创建临时列表。

**[EXP-102 · Core 0.20.0-dev · L1 检索的精确签名](../experimentos/EXP-102-assinaturas/README.md#axia-zh)**

在含 1,024 个向量的结构化索引上，Axia 将 32 维缩减为 16 维。1,024 个不同的内部查询只触发了四次搜索。即使逐条调用，十个近邻的顺序也完全一致。收益取决于列的结构及签名的重复程度。 这条路径按需启用。每个新签名仍需一次搜索。准备阶段需要扫描所有不同的向量，开销可能超过复用所节省的时间。

<a id="axia-ja"></a>

**[EXP-113 · Core 0.26.0-dev · リスト、確率とコンパイラのメモリ](../experimentos/EXP-113-listas#axia-ja)** · [EXP-114](../experimentos/EXP-114-softmax#axia-ja) · [EXP-115](../experimentos/EXP-115-origem#axia-ja)

整数 4,092 個のリストを単独で拡張した試験では、要素をコピーせずに済み、アリーナの確保量が 49.74% 減りました。二つのリストを交互に拡張した場合は変わりませんでした。softmax と指数和の対数を計算する関数が加わり、ソースのパスは読み込みごとに一度だけ記録されます。

**[EXP-109 · Core 0.25.0-dev · f64 の正確な総和と直接末尾再帰](../experimentos/EXP-109-soma#axia-ja)** · [EXP-110](../experimentos/EXP-110-literais#axia-ja) · [EXP-111](../experimentos/EXP-111-utf16#axia-ja) · [EXP-112](../experimentos/EXP-112-cauda#axia-ja)

`2^53, 1, 1, −2^53` の合計は、途中の丸めで二つの 1 が消える場合でも新しい関数では 2 になります。有理数を使った 5,155 件の照合に合格しました。直接末尾再帰ではスタックフレームを再利用し、文字列の断片は最後にまとめてコピーします。Windows では UTF-16 パスの必要な容量を計算します。

**[EXP-107 · Core 0.24.0-dev · 全件の順位付けと L1 フィルターの準備](../experimentos/EXP-107-ordem#axia-ja)** · [EXP-108](../experimentos/EXP-108-filtro#axia-ja)

順序を入れ替えた 4,096 行で全 ID を返す時間が、4 環境で 0.23 版より 83.65%～94.69% 短縮されました。効果は入力順に依存します。短い列やほぼ整列済みの列で遅くなった結果も 3 回の記録に含めています。

**[EXP-105 · Core 0.23.0-dev · 最初のバッチから検索結果を再利用](../experimentos/EXP-105-arranque#axia-ja)** · [EXP-106](../experimentos/EXP-106-lotes)

4 種類のシグネチャが繰り返される 1,024 件の異なるクエリを 64 件ずつ処理すると、検索回数は 68 回から 4 回に減りました。衝突が起きる 61 ケースでは、作業領域を増やさずに予備表でバッチあたりの検索を 55 回から 17 回に減らしました。効果はデータに依存します。

**[EXP-104 · Core 0.22.0-dev · 反復が L1 選択器を誤らせるとき](../experimentos/EXP-104-sonda/README.md#axia-ja)**

1,024 件の衝突テストで、ヒットが一度もない写像の構築を回避しました。4 種のシグネチャが繰り返される場合、探索は 64 件ずつで 68 回、個別呼び出しで 19 回を維持しました。検査領域は従来どおり 64 バイトです。別の分布では高コストの判断が残ります。

**[EXP-103 · Core 0.21.0-dev · L1 シグネチャを使う条件](../experimentos/EXP-103-selecao/README.md#axia-ja)**

各 1,024 件の二つの列で先頭 64 件は同じです。再利用が続く場合、Axia の選択器は 68 回の完全探索を行います。再利用が止まる場合は固定方式を保ち、写像を作りません。この機能は任意です。予測の誤りは時間を増やし得ますが、ID を返す前にキャッシュで完全なキーを照合します。

**コンパイラ改訂 2** · 署名のポルトガル語版と英語版の例から各ターゲットで同一のバイナリが得られます。`range` を直接反復する際に一時リストを作りません。

**[EXP-102 · Core 0.20.0-dev · L1 検索の厳密なシグネチャ](../experimentos/EXP-102-assinaturas/README.md#axia-ja)**

構造を持つ 1,024 ベクトルの索引で、Axia は 32 次元を 16 次元に縮約しました。内部の異なる 1,024 件のクエリを 4 回の探索で処理し、1 件ずつ呼んでも上位 10 件の順序が一致しました。効果は列の構造とシグネチャの再利用率に依存します。 この方式は任意で選べます。新しいシグネチャごとに探索が必要です。準備時に異なるベクトルを走査するため、節約時間を上回る場合があります。

## Axia Core 0.19.0-dev

O novo [CacheL1](../axia/matematica/README.md#seleção-automática-do-cache-l1) pode escolher entre o plano direto e o cache de quatro regiões em cada lote. Em um índice grande, a preparação começa com oito vetores. O Core só usa uma resposta depois de confirmar a projeção com os limites de todo o índice. Um lote com menos de um acerto a cada oito consultas suspende a via regional por até três lotes.

O [EXP-101](../experimentos/EXP-101-cache/conclusao.md) mede quatro opções com as mesmas consultas e testa dois casos que enganam a seleção. A bancada registra a escolha, a preparação, os acertos indiretos por diferença de buscas e a pausa. A comparação com a versão anterior inclui os controles históricos.

O [ensaio de dois eixos ocultos](../experimentos/EXP-099-retomada/README.md#dois-eixos-ocultos) amplia o teste de complexidade de consulta do EXP-099. O Core identificou todos os 5.456 pares e conferiu os empates com a ordenação exaustiva.

## Axia Core 0.18.0-dev

O novo tipo [RegioesL1](../axia/matematica/README.md#busca-l1-por-regiões) guarda os IDs dos vizinhos quando várias consultas têm a mesma projeção na caixa do índice. Cada instância mantém quatro respostas e a chave da última expulsão. As duas opções de substituição usam a mesma quantidade de memória.

O [EXP-100](../experimentos/EXP-100-regioes/conclusao.md) inclui sete ciclos com 107.520 IDs conferidos por método. A comparação com o menor número de faltas possível em 3.845 sequências inclui casos em que a troca de política piora o resultado. O [ensaio de seis chaves](../experimentos/EXP-100-regioes/src/limite.ax) verifica em Axia uma família que atinge no limite cinco vezes o número ótimo de faltas. A CI guarda os oito relatórios de comparação por plataforma e os metadados para repetir a análise. O fluxo da 0.17 permanece disponível. Os comparadores das duas versões compartilham a coleta das séries. O verificador individual de regiões lê o conteúdo pela entrada padrão.

## Axia Core 0.17.0-dev

O [fluxo de busca](../axia/matematica/README.md#retomada-da-busca-por-blocos) agora calcula os descartes geométricos de uma sondagem sem resolver a busca inteira. A retomada por blocos pode usar 16 buscas de confirmação quando dois lotes provisórios não tiveram recuos. Se houver dúvida, o Core faz a comparação completa. A nova API `perfil_retomada_l1` expõe as decisões e os tempos curtos sem alterar a lista de 17 campos do perfil anterior.

O [EXP-099](../experimentos/EXP-099-retomada/conclusao.md) acrescenta dois ciclos à bancada, mede a volta parcial e a mudança persistente e verifica quantas chamadas de distância bastam em uma família de consultas com um eixo oculto.

## Axia Core 0.16.0-dev

O novo [FluxoL1](../axia/matematica/README.md#fluxo-de-busca-l1) permite rever a escolha do plano entre lotes, preservando o índice e o plano de origem. Duas observações sucessivas e uma comparação de tempos controlam a promoção de uma alternativa. Uma estratégia suspensa pode atender provisoriamente o lote atual. O relatório mostra quando isso aconteceu e quantas buscas voltaram ao padrão.

O [EXP-098](../experimentos/EXP-098-fluxo/conclusao.md) testa sete perfis com consultas novas em cada lote. A conferência externa reproduz as transições e compara os IDs com uma ordenação completa. Em x64, o gerador do Core também passou a processar oito diferenças de inteiros por iteração nas grades, com testes de cauda e sobreposição.

## Axia Core 0.15.0-dev

`PlanoL1` escolhe a busca por lotes a partir de consultas anteriores, do custo de calibração e da quantidade esperada de lotes. Quando três buscas consecutivas não descartam candidatos, a Axia usa o índice padrão no restante do lote. O lote seguinte começa com a estratégia escolhida na preparação. As APIs anteriores continuam disponíveis.

A [bancada](../axia/README.md) agora separa projeções e ciclos medidos em sete situações. O [EXP-097](../experimentos/EXP-097-plano/conclusao.md) inclui os casos em que o preparo não se pagou. O teste cruzado usa um único índice para verificar a influência da amostra sobre a escolha, o recuo e a retomada.

## Axia Core 0.14.0-dev

O [filtro de bytes](../axia/matematica/README.md#filtro-de-bytes) permite descartar candidatos antes de ler todas as coordenadas originais. Nos lotes Q16, evita 28.578 de 32.768 avaliações completas e preserva a ordem original em empates. Quando muitos códigos coincidem, a busca pode usar o plano anterior. As chamadas com `IndiceL1` e `BlocosL1` continuam disponíveis.

A bancada inclui cinco cenários, tempos de preparo e um comparador com a 0.13. O compilador x64 também alinha os laços de prefixos e diferenças para reduzir a sensibilidade da grade à posição do código. O [EXP-096](../experimentos/EXP-096-filtro/conclusao.md) registra a perda observada antes do ajuste e os custos da versão final.

## Axia Core 0.13.0-dev

O tipo [`BlocosL1`](../axia/matematica/README.md#busca-por-blocos) permite excluir grupos de candidatos com a desigualdade triangular. O diretório compartilha o índice existente e os lotes usam as mesmas listas de saída e trabalho. O modo por colunas mantém os IDs originais mesmo quando várias colunas empatam.

A bancada compara grupos contíguos, as mesmas fontes intercaladas e o exemplo Q16. O [EXP-095](../experimentos/EXP-095-blocos/conclusao.md) separa o tempo de preparo do tempo de consulta e contabiliza os centros avaliados. A CI compara 242.400 IDs com uma ordenação independente e repete os controles da 0.12.

## Axia Core 0.12.0-dev

As buscas preparadas passaram a testar um limite inferior para eliminar candidatos depois de metade das coordenadas. O caminho rápido usa a faixa de inteiros com sinal de 27 bits e preserva o desempate por ID. Os demais casos mantêm o cálculo completo em 64 bits. Recompile os programas para aproveitar a mudança.

A nova operação [`perfil_l1`](../axia/matematica/README.md#poda-exata) retorna os contadores seguidos dos IDs. A [bancada](../experimentos/EXP-094-poda/README.md) separa a contagem do tempo medido e inclui um controle em que todos os vizinhos precisam ser retornados.

A recomposição de prefixos contíguos em x64 passa a tratar quatro entradas por iteração. Os testes verificam as sobras de uma, duas e três entradas e a inversão completa das grades.

Nos [quatro executores da revisão final](../experimentos/EXP-094-poda/conclusao.md), o lote com 64 consultas distintas levou de 54,34% a 70,44% menos tempo que na 0.11. A seção de preparo registra a oscilação local e os resultados do controle isolado.

## Axia Core 0.11.0-dev

O índice L1 valida as 32 coordenadas antes de compactá-las. A busca compacta cada consulta uma vez e preserva a distância em 64 bits, os IDs originais e a ordem dos empates. Recompile o programa para usar essas mudanças.

Com [`topk_l1_lote_em`](../axia/matematica/README.md#consultas-em-lote), a aplicação pode manter a saída e a área de trabalho entre chamadas. A bancada compara dois perfis de repetição e inclui os custos de validação e cópia. O [EXP-093](../experimentos/EXP-093-lotes/README.md) separa essa comparação da mudança entre versões.

Nos [quatro executores da CI](../experimentos/EXP-093-lotes/conclusao.md), a busca individual preparada levou de 4,28% a 17,12% menos tempo que na 0.10. Dentro da 0.11, o lote de 64 consultas com 8 distintas reduziu o tempo de 84,93% a 86,10%. Com 64 distintas, a diferença ficou abaixo de 1%.

## Axia Core 0.10.0-dev

A [bancada](../axia/README.md#qualidade-das-medições) verifica os tempos das trajetórias, derivadas, saltos, grades, leituras e buscas. Repete no máximo uma vez cada grupo suspeito e marca resultados inconclusivos. `--confirmar` repete todos os grupos. O modo comum continua gerando um único arquivo local.

O [EXP-092](../experimentos/EXP-092-medicoes/README.md) compara a seleção nativa de faixas horizontais à versão anterior nas mesmas entradas. O índice L1 reúne quatro coordenadas por vetor, calcula as magnitudes em u32 e as acumula em 64 bits. Recompile os programas para aproveitar as duas mudanças.

## Axia Core 0.9.0-dev

A distância L1 no índice preparado usa SSE2 em x64 e Advanced SIMD em ARM64. O [guia](../axia/matematica/README.md#escolher-e-calibrar-a-busca) cobre o seletor, a calibração por índice e o desempate por ID. O Core também transforma listas inteiras em coeficientes e recupera os valores na ordem original.

A [bancada](../axia/README.md#medir-energia) inclui um modo opcional para ler energia acumulada em µJ. O [EXP-091](../experimentos/EXP-091-adaptativo/conclusao.md) compara a 0.8.1 e a 0.9.0 nas quatro plataformas. No Windows x64, o tempo de 64 buscas com índice pronto caiu de 1.545,5 para 337,5 µs na base com repetições. A busca direta levou 5,36% a mais nessa mesma base.

## Axia Core 0.8.1-dev

O plano X do [Core](../axia/README.md) processa as bordas dos retângulos em lote nas duas arquiteturas. A mudança beneficia o plano forçado e a seleção automática, inclusive na grade final das projeções. Os contratos de validação, desempate e aritmética modular continuam iguais. Para usar a mudança em seus programas, recompile os fontes com o novo Core.

O [EXP-090](../experimentos/EXP-090-faixas/conclusao.md) compara a versão anterior e a nova com a mesma carga. Os [testes](../axia/testes/faixas.ax) verificam cada célula com cálculo independente.

## Axia Core 0.8.0-dev

O [programa original de busca](../axia_lang/examples/cortex_indice_l1.ax) passou a rodar diretamente no Core. O perfil inclui a codificação Q16 com os pesos do modelo v4 em oito passos, uma busca direta e um índice que agrupa linhas repetidas mantendo suas posições. A linguagem aceita `@ cpu` após a assinatura, rótulos nas chamadas desse perfil e igualdade por conteúdo entre listas de inteiros.

A bancada acrescenta `[cortex_l1]` e dois modos de carga isolada para um medidor externo. O [EXP-089](../experimentos/EXP-089-cortex/README.md) descreve as entradas, os controles externos, o custo de memória com e sem repetição e os limites das medições. A compatibilidade do exemplo é parcial em relação à linguagem completa. Os outros quatro exemplos de `axia_lang/examples` ainda exigem o caminho anterior.

## Axia Core 0.7.0-dev

O [Core](../axia/README.md) ganhou `produto_interno` para uma leitura ponderada e `projetar_em` para a sequência completa de leituras após adições retangulares. O [exemplo](../axia/matematica/projecoes.ax) acompanha a diferença de vendas entre colunas. A seção `[leituras]` da bancada compara a releitura da grade, uma implementação manual da fórmula e a nova função.

A soma por faixas e as transformadas agora usam instruções vetoriais em x64 e ARM64. Com o mesmo programa da versão 0.6, a mediana do plano automático para blocos de 64 × 48 caiu de 94 para 28 µs no ensaio local Linux x64. O [EXP-088](../experimentos/EXP-088-projecoes/conclusao.md) registra também o custo de memória e os casos em que há pouca vantagem.

## Axia Core 0.6.0-dev

A biblioteca do [Core autônomo](../axia/README.md) ganhou quatro funções para trabalhar com grades de inteiros. `zeta_em` calcula somas acumuladas e `mobius_em` recupera os valores de entrada. `retangulos_em` escolhe como aplicar um lote de alterações. `retangulos_via_em` permite repetir a operação com um método específico.

O [EXP-087](../experimentos/EXP-087-incidencia/README.md) mede desde pontos isolados até blocos de 64 × 48. A [bancada](../axia/matematica/bancada.ax) preserva os testes anteriores de saltos e derivadas e acrescenta 2.703.360 comparações de células em cada execução. A numeração do Core é independente da versão do Mako Studio.

## 🎯 Linha do Tempo da Axia (Núcleo, Compilador & Motores)

| Release | Marco | Evidência Científica | Notas |
| :---: | :--- | :--- | :--- |
| **`v0.7.5`** | **Axia `v0.8–v0.9.5` + Codec Zero-Descarte `Axia-ZL0` + Orçamento `1.511 MiB` (`EXP-074..077`):** bilinguismo PT-BR ↔ EN, `enum`/`match` exaustivo, tipos refinados, `?`, `@SoA` 64 B, [`Axia-IR` SSA](../axia_lang/ir_ssa.py) com verificação formal `@no_mul` pré-C99, Arenas `O(1)`, `axia build --release` com estampa `.sha256` e 14 DLLs Zero-Zig; codec C99/AVX2 [`axia_zl0_codec.c`](../axia_forge/csrc/axia_zl0_codec.c) (`phi4` 16/16, `ulpack_phi16` 65.536/65.536, `[RWH]_4`, `givens_lift_fwd/inv`, `wavelet53`, fix `split1 >= 1`), `69` camadas `KDA` (`207 MiB`) 100% em RAM (`0 B` swap), shader Vega 7 [`shannonic_tans_rwh4_vega7.wgsl`](../axia_engine/shaders/shannonic_tans_rwh4_vega7.wgsl) e formato elástico `.axed75`. | [`EXP-074`](../experimentos/EXP-074-axia-zl0-wreath-lifting/resultados/run_01/resultado_exp074_run_01.json)..[`EXP-077`](../experimentos/EXP-077-axed75-top4-mdmoc/resultados/run_01/resultado_exp077_run_01.json): **4/4 PASS** · **`0` MUL/DIV** no `.s` · **`0` pesos descartados (`SHA-256` exato)** · `1.511 MiB` RAM · `.axed75` `47,64 KiB` (`MDM-OC diff=0`) | [`RELEASE_NOTES_v0.7.5.md`](RELEASE_NOTES_v0.7.5.md) |
| **`v0.7.4`** | **Axia Nativa 24/7 + `Axia Hyper-Forge` (`EXP-061..065`) + `Mako Overdrive G2` (`EXP-052`):** resolvedor estático em 2 passagens (zero funções inexistentes passando para o C), ARC+Arena+SSO zero-leak (`≤ 4 MiB` após 1M iterações), `f32`/`f64` preservando `@no_mul`, `extern "C"` + `std.win32` + [`nexo_sensor_daemon.ax`](../examples/nexo_sensor_daemon.ax) (`≤ 3 MiB` RSS); `Zero-Dequant` AVX2+Vega 7, `Zero-Temp IORING`, `BitNest Tri-Plane` `0,0 ULP` e fix multi-linha `PQ-LUT-16` (`M_TILE=64`) na Vega 7. | [`EXP-052`](../experimentos/EXP-052-mako-overdrive-g2/resultados/run_01/resultado_exp052_run_01.json) + [`EXP-061..065`](../experimentos/EXP-061-hyperforge-zerodequant-60x/resultados/run_01/resultado_exp061_run_01.json): **6/6 PASS** · `0 B` temp · `0` bits divergentes · `max_diff == 0` | [`RELEASE_NOTES_v0.7.4.md`](RELEASE_NOTES_v0.7.4.md) |
| **`v0.7.3`** | **Motor C99 AVX2+FMA+F16C Multi-Thread (`<= 4T`) Zero-Perda (`axia_forge/csrc/forge_fast.c`):** aceleração real de **`~18–20×`** na compressão `SC-SLBF-Delta` / `MXFP4` / `T-CSD` mantendo **0% de perda (`0,000000000%`)** frente ao Python puro + canário real `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` `L0..L1` selado (`20,3×`). | [`test_forge_fast_zero_loss.py`](../mako/tests/test_forge_fast_zero_loss.py): MXFP4 & T-CSD **bit-exact** · `min_logit_cos = 1.00000000` | [`RELEASE_NOTES_v0.7.3.md`](RELEASE_NOTES_v0.7.3.md) |
| **`v0.6.7`** | **Forja Anti-Crash + Ponte Híbrida Kimi (`.axpkg-v6.5`):** `StreamingSafetensorsReader` em `seek()` + `readinto()` (`0 mmap`), `SystemRAMWatchdog` global (`<= 75%` RAM), bases `SC-SLBF-Delta` em FP16 (`<= 4` threads), `896/896` experts MXFP4 U8 e motor `kimi_k31_axpkg65`. | [`EXP-037`](../experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md): **3/3 PASS** · RSS **`50,86 MiB`** · Tier-0 `cos ≥ 0,9931` | [`RELEASE_NOTES_v0.6.7.md`](RELEASE_NOTES_v0.6.7.md) |
| **`v0.6.6`** | **Operação Endurecimento Total:** forja streaming real `Safetensors` (`weight_map`), `--resume` BLAKE3, `MX4Engine ≤ 200 MiB`, `/api/status < 50 ms`, DBSP persistente e CIM real NVMe/SATA. | [`EXP-036`](../experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md): **3/3 PASS** · `0` fallback sintético | [`RELEASE_NOTES_v0.6.6.md`](RELEASE_NOTES_v0.6.6.md) |
| **`v0.6.5`** | **LocalForge Split 72 GiB & Storage Livre:** kernels `MXFP6/T-CSD` 0-MUL (AVX2 + Vega 7 WGSL), `SC-SLBF-Delta` 3-Tier, `Full-NullAblate-CoT` reversível e layout multi-SSD NVMe+SATA com migração BLAKE3. | [`EXP-035`](../experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md): **8/8 PASS** · `0` bits divergentes no resume | [`RELEASE_NOTES_v0.6.5.md`](RELEASE_NOTES_v0.6.5.md) |
| **`v0.6.1`–`v0.6.3`** | **`G_rms` + `DFlash2` + `Axia-Mesh` MLS-Diode + Self-Hosting DDC & `PolyΔ-WIT-Immune`:** `0,00%` router flip, especulação lossless `5,38×`, ponto fixo `Stage1 == Stage2` e layout Q24.8 `0-MUL / 0-DIV`. | [`EXP-030`](../experimentos/EXP-030-self-hosting-ddc/conclusao.md) · [`EXP-031`](../experimentos/EXP-031-polydelta-wit-immune/conclusao.md) · [`EXP-032`](../experimentos/EXP-032-dflash2-speculative-nvme/resultados/run_01/conclusao.md) · [`EXP-033`](../experimentos/EXP-033-axia-mesh-mls-diode/resultados/run_01/conclusao.md) | [`RELEASE_NOTES_v0.6.3.md`](RELEASE_NOTES_v0.6.3.md) |

---

## ⚙️ Pilares Técnicos da Linguagem `.ax`

1. **`Axia-IR` SSA & Aritmética `0-MUL / 0-DIV`:** verificação formal de `@no_mul` direto na IR antes de emitir C99/AVX2 ([`axia_engine/csrc/`](../axia_engine/csrc/), [`axia_forge/csrc/`](../axia_forge/csrc/)) e shaders WGSL ([`axia_engine/shaders/`](../axia_engine/shaders/)).
2. **Memória Determinística Zero-Leak:** ARC + RAII + SSO (`≤ 23 B`) + Arenas `O(1)` e layout `@SoA` alinhado em `64 B` para daemons 24/7 sem coletor de lixo.
3. **Proveniência Estática & Capacidades Lineares:** dados externos nascem `[untrusted] @ io.web` (anti-XSS em compilação), mutações exigem `ProvaPortao` de uso único e `Segredo<T>` usa Windows DPAPI.
4. **Zero-Zig & Zero-Descarte:** 14 DLLs nativas pré-estampadas (`axia_native/native_dll_manifest.json`) e codec bijetivo `Axia-ZL0` com reconstrução `SHA-256` exata.

```powershell
# Compilar binário nativo estampado + verificar contratos .ax + rodar todos os 111 arquivos de teste
axia build examples/nexo_sensor_daemon.ax --release
axia check mako/app/mako_desktop.ax
python scripts/run_exp074_081.py
python scripts/run_all_tests.py
```

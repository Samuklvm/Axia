<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-103 · Quando usar assinaturas L1

Em dois fluxos de 1.024 consultas, as primeiras 64 são iguais. Quando o reuso continua, o seletor da Axia faz 68 buscas completas. Quando termina, mantém o plano fixo e evita construir o mapa. O seletor é opcional. Uma previsão ruim pode aumentar o tempo, mas a fila só entrega IDs após conferir a chave exata.

[Hipótese](hipotese.md#axia-pt) · [Resultados](conclusao.md#axia-pt) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [Core](../../axia/rt/selecao_l1.ax) · [Benchmark](../../axia/matematica/bancada_selecao.ax) · [Ski Rental](src/horizonte.ax)

Para a linha x, a distância é a da consulta projetada mais uma constante que independe de x. A mesma assinatura preserva todas essas diferenças. Com dᵢ = distância até a linha distinta i e u linhas distintas, a sonda usa (d₀ − dᵤ₋₁) + 31(d₀ − dⱼ). O segundo termo só aparece se u > 2. O módulo é no máximo 32 × 32 × (2³² − 1), dentro de i64. A igualdade do escalar não prova igualdade de chaves. Só a transformação completa do EXP-102 permite servir respostas.

Duas janelas consecutivas de oito consultas com até quatro valores distintos ativam o mapa. São as primeiras oito de cada lote e também as últimas oito se houver pelo menos 128. Lotes menores que oito acumulam amostras enquanto o mapa está inativo. Um lote maior reinicia a amostra parcial. Na via ativa, a cada oito ou mais consultas acumuladas, menos de 25% de acertos muda a testemunha interna e suspende o teste por três lotes não vazios. A fila mantém quatro respostas. Não há leitura antecipada do próximo lote.

Conserve o seletor entre chamadas sequenciais ao mesmo plano. O retorno é o número de buscas. O perfil contém bytes extras, mapa pronto, votos, via do último lote não vazio (0 plano, 1 assinaturas), buscas nele, pausa restante e índice da testemunha interna (ignorado com até duas linhas distintas). Cada instância reserva 1.728 + 32k bytes, inclusive antes de montar o mapa. Lote vazio preserva o estado. O custo do primeiro mapeamento é O(32u) para u linhas distintas.

Na raiz de um clone completo, Linux x64. Use um diretório novo por série.

```sh
s=experimentos/EXP-103-selecao/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/horizonte.ax" -o "$d/h"
"$d/h"
python3 -B "$s/referencia.py"
git show 93f43b265aac88686b62a5c1f80aaa7466cb444b:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar_selecao.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar_selecao.py" "$d/run"
```

<a id="axia-en"></a>

## EXP-103 · When to use L1 signatures

Two streams of 1,024 queries share their first 64 inputs. When reuse continues, the Axia selector performs 68 full searches. When it ends, the selector keeps the fixed plan and skips the map. This is opt-in. A bad forecast can cost time. The cache only returns IDs after checking the exact key.

[Hypothesis](hipotese.md#axia-en) · [Results](conclusao.md#axia-en) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [Core](../../axia/rt/selecao_l1.ax) · [Benchmark](../../axia/matematica/bancada_selecao.ax) · [Ski Rental](src/horizonte.ax)

Projection changes the distance to every row by the same additive constant. Equal signatures therefore preserve distance differences. With dᵢ the distance to distinct row i, the probe uses (d₀ − dᵤ₋₁) + 31(d₀ − dⱼ), omitting the second term for u ≤ 2 distinct rows. Its magnitude is at most 32 × 32 × (2³² − 1), within i64. Matching scalars can collide. Only the full EXP-102 map authorizes a cached result.

Two consecutive eight-query windows with at most four distinct values activate the map. Sample the first eight per batch and also the last eight for batches of at least 128. Smaller calls accumulate samples while inactive. A batch of eight or more resets a partial sample. On the active path, after accumulating at least eight queries, a hit rate below 25% rotates the interior witness and pauses probing for three nonempty calls. The queue holds four results. No future batch is read.

Keep the selector across sequential calls on one plan. The call returns search count. The profile lists extra bytes, map ready, votes, last nonempty path (0 plan, 1 signatures), its searches, remaining pause and interior witness index (ignored for at most two distinct rows). Each instance reserves 1,728 + 32k bytes up front. Empty batches preserve state. First map construction costs O(32u) for u distinct rows.

From the root of a full clone on Linux x64. Use a fresh directory per series.

```sh
s=experimentos/EXP-103-selecao/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/horizonte.ax" -o "$d/h"
"$d/h"
python3 -B "$s/referencia.py"
git show 93f43b265aac88686b62a5c1f80aaa7466cb444b:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar_selecao.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar_selecao.py" "$d/run"
```

<a id="axia-zh"></a>

## EXP-103 · 何时使用 L1 签名

两组各 1,024 条查询的前 64 条相同。若复用持续，Axia 选择器只做 68 次完整搜索。若复用停止，选择器沿用固定方案，不构建映射。该功能可选。预测错误可能增加耗时，缓存仅在完整键精确匹配后才返回 ID。

[假设](hipotese.md#axia-zh) · [结果](conclusao.md#axia-zh) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [Core](../../axia/rt/selecao_l1.ax) · [Benchmark](../../axia/matematica/bancada_selecao.ax) · [Ski Rental](src/horizonte.ax)

投影使查询到每一行的距离改变同一个常数，因此相同签名保留距离差。设 dᵢ 是到第 i 个不同行的距离，探针计算 (d₀ − dᵤ₋₁) + 31(d₀ − dⱼ)。不同行数 u ≤ 2 时省略第二项。绝对值上界为 32 × 32 × (2³² − 1)，可用 i64 表示。标量相等可能发生碰撞。只有 EXP-102 完整映射的精确匹配才能复用结果。

连续两个八条查询的窗口各有至多四个不同值时启用映射。每批取前八条，至少 128 条时也取末八条。未启用时，短批次累计样本，至少八条的批次会重置未满窗口。启用后每累计至少八条查询，命中率低于 25% 就轮换内部参考行，并暂停探测三个非空批次。队列保存四条结果，不读取未来批次。

同一方案的连续调用应复用同一选择器。返回值为搜索次数。状态依次为额外字节、映射就绪标志、票数、最近非空批次路径（0 固定，1 签名）、搜索次数、剩余暂停批数、内部参考行下标（不同的行不超过两行时忽略）。每个实例预留 1,728 + 32k 字节。空批次保持状态。首次映射复杂度为 O(32u)，u 为不同的行数。

在 Linux x64 完整克隆根目录运行。每组使用新目录。

```sh
s=experimentos/EXP-103-selecao/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/horizonte.ax" -o "$d/h"
"$d/h"
python3 -B "$s/referencia.py"
git show 93f43b265aac88686b62a5c1f80aaa7466cb444b:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar_selecao.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar_selecao.py" "$d/run"
```

<a id="axia-ja"></a>

## EXP-103 · L1 シグネチャを使う条件

各 1,024 件の二つの列で先頭 64 件は同じです。再利用が続く場合、Axia の選択器は 68 回の完全探索を行います。再利用が止まる場合は固定方式を保ち、写像を作りません。この機能は任意です。予測の誤りは時間を増やし得ますが、ID を返す前にキャッシュで完全なキーを照合します。

[仮説](hipotese.md#axia-ja) · [結果](conclusao.md#axia-ja) · [PT](../../axia/testes/seletor.ax) · [EN](../../axia/testes/selector.ax) · [Core](../../axia/rt/selecao_l1.ax) · [Benchmark](../../axia/matematica/bancada_selecao.ax) · [Ski Rental](src/horizonte.ax)

射影による距離の変化は全行で同じ定数なので、同じシグネチャは距離差を保存します。異なる行 i までの距離を dᵢ として (d₀ − dᵤ₋₁) + 31(d₀ − dⱼ) を測ります。異なる行数 u が 2 以下なら第 2 項は省きます。絶対値は最大 32 × 32 × (2³² − 1) で i64 に収まります。スカラーは衝突し得るので、再利用には EXP-102 の完全なキーの一致が必要です。

連続する二つの 8 件窓で各窓の値が 4 種類以下なら写像を使います。各バッチの先頭 8 件を調べ、128 件以上なら末尾 8 件も調べます。停止中の短い呼び出しではサンプルを蓄積し、8 件以上のバッチで未完の窓をリセットします。使用中は 8 件以上たまるごとにヒット率を調べ、25% 未満なら内部参照行を替えて空でない 3 バッチを休みます。保持する回答は 4 件で、未来のバッチは参照しません。

同じプランの逐次呼び出しでは選択器を保持します。戻り値は探索数です。プロファイルは追加バイト数、写像の準備状態、票数、直近の非空バッチの方式（0 固定、1 シグネチャ）、探索数、残り休止回数、内部参照行の添字（異なる行が 2 以下なら無視）です。最初に 1,728 + 32k バイトを確保します。空バッチは状態を保持します。異なる行数を u とすると最初の写像構築は O(32u) です。

Linux x64 で完全なクローンのルートから実行します。系列ごとに新しいディレクトリを使います。

```sh
s=experimentos/EXP-103-selecao/src
d=$(mktemp -d)
axia/bin/linux-x64/axia build "$s/horizonte.ax" -o "$d/h"
"$d/h"
python3 -B "$s/referencia.py"
git show 93f43b265aac88686b62a5c1f80aaa7466cb444b:axia/bin/linux-x64/bancada > "$d/a"
chmod +x "$d/a"
python3 -B "$s/comparar_selecao.py" "$d/a" axia/bin/linux-x64/bancada "$d/run"
python3 -B "$s/comparar_selecao.py" "$d/run"
```

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-103 · Resultados · Linux x64

As duas séries usaram oito processos em ordem ABBABAAB, com A na 0.20 e B na 0.21. A segunda restringiu os processos a uma CPU lógica. Cada linha compara as medianas de quatro processos B dentro da 0.21. O tempo inclui plano, reserva, sondagem, montagem tardia e consulta. A ordem das duas vias alterna a cada lote. A referência bruta é calculada fora do relógio. Cada via conferiu 92.160 posições sem divergência por execução.

| Perfil / Profile | Plan µs ① | Selector µs ① | Δ ① | Plan µs ② | Selector µs ② | Δ ② | Searches |
|---|---:|---:|---:|---:|---:|---:|---:|
| pares_64 | 2091.0 | 1496.5 | -28.43% | 2205.0 | 1459.0 | -33.83% | 68 |
| ineditas_64 | 1954.0 | 1810.5 | -7.34% | 2015.0 | 2058.5 | +2.16% | 1024 |
| livre_64 | 1419.5 | 1376.5 | -3.03% | 1511.0 | 2114.5 | +39.94% | 1024 |
| fim_64 | 1827.5 | 1882.0 | +2.98% | 2709.0 | 1915.0 | -29.31% | 1024 |
| inicio_64 | 2100.5 | 1657.0 | -21.11% | 2219.5 | 1753.5 | -21.00% | 132 |
| volta_64 | 2289.5 | 1891.5 | -17.38% | 1982.0 | 1837.5 | -7.29% | 452 |
| duas_64 | 2134.0 | 2286.0 | +7.12% | 2346.0 | 1894.5 | -19.25% | 1024 |
| colisao_64 | 1844.5 | 2226.0 | +20.68% | 1833.0 | 2295.0 | +25.20% | 1024 |
| pares_1 | 2799.0 | 1620.5 | -42.10% | 2570.5 | 1550.5 | -39.68% | 19 |

O reuso estável (pares), tardio (inicio) e interrompido (volta) reduziu o tempo nas duas séries. Em fim, livre e ineditas o mapa ficou desligado. A oscilação de livre até +39,94% impede concluir que o custo seja sempre pequeno. Em duas, a terceira testemunha detectou a mudança. Em colisao, até três testemunhas coincidiram. O seletor construiu o mapa, falhou em reaproveitar, trocou uma testemunha e não voltou a ativar. O custo de montar já estava pago. Dos 79 controles comuns às versões, 18 e 19 passaram de +5% nas séries 1 e 2. Oito se repetiram. Precisam de investigação.

[EXP-103](README.md#axia-pt) · [Hipótese](hipotese.md#axia-pt)

[1 / metadados.json](resultados/run_01/metadados.json) · [1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv)

[2 / metadados.json](resultados/run_02/metadados.json) · [2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv)

<a id="axia-en"></a>

## EXP-103 · Results · Linux x64

Both series ran eight processes in ABBABAAB order, A on 0.20 and B on 0.21. Series 2 used a single logical CPU. Rows compare medians across four B processes within 0.21. Plan setup, reservation, probing, deferred construction and queries are timed. The order alternates each batch. Brute-force checks run outside the timer. All 92,160 ID positions per path matched in every run.

| Perfil / Profile | Plan µs ① | Selector µs ① | Δ ① | Plan µs ② | Selector µs ② | Δ ② | Searches |
|---|---:|---:|---:|---:|---:|---:|---:|
| pares_64 | 2091.0 | 1496.5 | -28.43% | 2205.0 | 1459.0 | -33.83% | 68 |
| ineditas_64 | 1954.0 | 1810.5 | -7.34% | 2015.0 | 2058.5 | +2.16% | 1024 |
| livre_64 | 1419.5 | 1376.5 | -3.03% | 1511.0 | 2114.5 | +39.94% | 1024 |
| fim_64 | 1827.5 | 1882.0 | +2.98% | 2709.0 | 1915.0 | -29.31% | 1024 |
| inicio_64 | 2100.5 | 1657.0 | -21.11% | 2219.5 | 1753.5 | -21.00% | 132 |
| volta_64 | 2289.5 | 1891.5 | -17.38% | 1982.0 | 1837.5 | -7.29% | 452 |
| duas_64 | 2134.0 | 2286.0 | +7.12% | 2346.0 | 1894.5 | -19.25% | 1024 |
| colisao_64 | 1844.5 | 2226.0 | +20.68% | 1833.0 | 2295.0 | +25.20% | 1024 |
| pares_1 | 2799.0 | 1620.5 | -42.10% | 2570.5 | 1550.5 | -39.68% | 19 |

Stable (pares), late (inicio) and interrupted (volta) reuse reduced time in both series. No map was built in fim, livre or ineditas. The livre result reached +39.94%, so low overhead is not assured. In duas the third witness distinguished the queries. In colisao all three collided. After one failed batch the selector rotated a witness and stayed on the plan. Setup had already been paid. Of 79 cross-version controls, 18 and 19 exceeded +5% in the two series. Eight repeated and need investigation.

[EXP-103](README.md#axia-en) · [Hypothesis](hipotese.md#axia-en)

[1 / metadados.json](resultados/run_01/metadados.json) · [1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv)

[2 / metadados.json](resultados/run_02/metadados.json) · [2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv)

<a id="axia-zh"></a>

## EXP-103 · 结果 · Linux x64

两组均按 ABBABAAB 运行八个进程，A 为 0.20，B 为 0.21。第二组绑定一个逻辑处理器。每行比较 0.21 中四个 B 进程的中位数。计时包含方案准备、空间预留、探测、延迟构建与查询。每批交替执行顺序，暴力校验不计时。每次每种方法的 92,160 个 ID 位置全部一致。

| Perfil / Profile | Plan µs ① | Selector µs ① | Δ ① | Plan µs ② | Selector µs ② | Δ ② | Searches |
|---|---:|---:|---:|---:|---:|---:|---:|
| pares_64 | 2091.0 | 1496.5 | -28.43% | 2205.0 | 1459.0 | -33.83% | 68 |
| ineditas_64 | 1954.0 | 1810.5 | -7.34% | 2015.0 | 2058.5 | +2.16% | 1024 |
| livre_64 | 1419.5 | 1376.5 | -3.03% | 1511.0 | 2114.5 | +39.94% | 1024 |
| fim_64 | 1827.5 | 1882.0 | +2.98% | 2709.0 | 1915.0 | -29.31% | 1024 |
| inicio_64 | 2100.5 | 1657.0 | -21.11% | 2219.5 | 1753.5 | -21.00% | 132 |
| volta_64 | 2289.5 | 1891.5 | -17.38% | 1982.0 | 1837.5 | -7.29% | 452 |
| duas_64 | 2134.0 | 2286.0 | +7.12% | 2346.0 | 1894.5 | -19.25% | 1024 |
| colisao_64 | 1844.5 | 2226.0 | +20.68% | 1833.0 | 2295.0 | +25.20% | 1024 |
| pares_1 | 2799.0 | 1620.5 | -42.10% | 2570.5 | 1550.5 | -39.68% | 19 |

持续、延迟和中断后恢复复用在两组均节省时间。fim、livre 和 ineditas 未建映射，livre 的耗时增幅一度达到 39.94%。duas 的第三个参考行区分了查询。colisao 中三个参考行均碰撞，失败一批后轮换参考行并保持固定方案，已付的准备成本无法收回。79 项跨版本对照中两组分别有 18 和 19 项超过 +5%，其中 8 项重复出现，仍需调查。

[EXP-103](README.md#axia-zh) · [假设](hipotese.md#axia-zh)

[1 / metadados.json](resultados/run_01/metadados.json) · [1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv)

[2 / metadados.json](resultados/run_02/metadados.json) · [2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv)

<a id="axia-ja"></a>

## EXP-103 · 結果 · Linux x64

各系列は A が 0.20、B が 0.21 の順序 ABBABAAB で計 8 プロセスです。第 2 系列は一つの論理 CPU に固定しました。表は 0.21 内の B 4 プロセスの中央値です。準備、領域確保、計測、遅延構築、検索を含み、順番はバッチごとに交替します。全探索による検証は計時外で、各方式の 92,160 件の ID が毎回一致しました。

| Perfil / Profile | Plan µs ① | Selector µs ① | Δ ① | Plan µs ② | Selector µs ② | Δ ② | Searches |
|---|---:|---:|---:|---:|---:|---:|---:|
| pares_64 | 2091.0 | 1496.5 | -28.43% | 2205.0 | 1459.0 | -33.83% | 68 |
| ineditas_64 | 1954.0 | 1810.5 | -7.34% | 2015.0 | 2058.5 | +2.16% | 1024 |
| livre_64 | 1419.5 | 1376.5 | -3.03% | 1511.0 | 2114.5 | +39.94% | 1024 |
| fim_64 | 1827.5 | 1882.0 | +2.98% | 2709.0 | 1915.0 | -29.31% | 1024 |
| inicio_64 | 2100.5 | 1657.0 | -21.11% | 2219.5 | 1753.5 | -21.00% | 132 |
| volta_64 | 2289.5 | 1891.5 | -17.38% | 1982.0 | 1837.5 | -7.29% | 452 |
| duas_64 | 2134.0 | 2286.0 | +7.12% | 2346.0 | 1894.5 | -19.25% | 1024 |
| colisao_64 | 1844.5 | 2226.0 | +20.68% | 1833.0 | 2295.0 | +25.20% | 1024 |
| pares_1 | 2799.0 | 1620.5 | -42.10% | 2570.5 | 1550.5 | -39.68% | 19 |

継続、遅延、中断後の再利用はいずれも両系列で短縮しました。fim、livre、ineditas では写像を作らず、livre は最大 +39.94% でした。duas では 3 行目の参照で区別できました。colisao では 3 行とも衝突し、1 バッチ失敗後に参照行を替えて固定方式に戻りました。構築費は既に発生しています。版間の 79 対照で +5% を超えたものは 18 件と 19 件で、重複した 8 件は調査対象です。

[EXP-103](README.md#axia-ja) · [仮説](hipotese.md#axia-ja)

[1 / metadados.json](resultados/run_01/metadados.json) · [1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv)

[2 / metadados.json](resultados/run_02/metadados.json) · [2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv)

<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

## EXP-104 · Resultados

[EXP-104](README.md#axia-pt) · [0.21](https://github.com/Samuklvm/Axia/tree/b8711dad7c2e8ced6287d0a316c7a757db100ac8) · [AB](src/sonda.py)

A = 0.21 e B = 0.22. Cada série alternou oito processos ABBABAAB. A segunda foi fixada em uma CPU lógica. As séries se sobrepuseram parcialmente na mesma máquina. Cada tempo do seletor é a mediana de quatro processos com preparo. Δ = 100 × (B/A − 1). Os nove perfis mantiveram a ordem dos IDs. Em colisao, a via de assinaturas deixou de ser ativada e o seletor gastou menos tempo nas duas séries. Em pares com reuso contínuo, o seletor perdeu tempo frente à versão anterior.

| Linux x64 | A₁ µs | B₁ µs | Δ₁ | A₂ µs | B₂ µs | Δ₂ |
|---|---:|---:|---:|---:|---:|---:|
| plano_repetida | 219.0 | 241.0 | +10.05% | 227.0 | 251.0 | +10.57% |
| sonda_pares_64_seletor | 1694.5 | 1733.0 | +2.27% | 1651.0 | 1728.5 | +4.69% |
| sonda_ineditas_64_seletor | 2164.0 | 2160.0 | -0.18% | 1989.5 | 2052.5 | +3.17% |
| sonda_livre_64_seletor | 1745.5 | 1737.0 | -0.49% | 1605.0 | 1602.0 | -0.19% |
| sonda_fim_64_seletor | 2103.0 | 2164.5 | +2.92% | 2235.5 | 2059.0 | -7.90% |
| sonda_inicio_64_seletor | 1713.5 | 1769.0 | +3.24% | 1674.0 | 1710.0 | +2.15% |
| sonda_volta_64_seletor | 2100.5 | 2191.0 | +4.31% | 2120.0 | 2058.5 | -2.90% |
| sonda_duas_64_seletor | 2150.0 | 2104.0 | -2.14% | 2297.5 | 2155.0 | -6.20% |
| sonda_colisao_64_seletor | 2602.0 | 2083.0 | -19.95% | 2648.5 | 2255.5 | -14.84% |
| sonda_pares_1_plano | 2780.0 | 2929.0 | +5.36% | 2849.0 | 3132.0 | +9.93% |
| sonda_pares_1_seletor | 1778.0 | 1894.0 | +6.52% | 1898.0 | 1921.5 | +1.24% |

Dos 97 controles, 12 e 7 passaram de +5%. As duas linhas de plano na tabela ultrapassaram a marca nas duas séries. Ainda exigem investigação. O teste não mede energia nem garante melhora em outro hardware.

[1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv) · [1 / metadados.json](resultados/run_01/metadados.json)

[2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv) · [2 / metadados.json](resultados/run_02/metadados.json)

<a id="axia-en"></a>

## EXP-104 · Results

[EXP-104](README.md#axia-en) · [0.21](https://github.com/Samuklvm/Axia/tree/b8711dad7c2e8ced6287d0a316c7a757db100ac8) · [AB](src/sonda.py)

A = 0.21 and B = 0.22. Each series used eight ABBABAAB processes. The second was pinned to one logical CPU. Series partially overlapped on the same host. Selector times are medians of four processes including setup. Δ = 100 × (B/A − 1). ID order was preserved across nine profiles. In colisao the signature path stayed off and time fell in both series. With steady reuse in pares, the selector was slower than before.

| Linux x64 | A₁ µs | B₁ µs | Δ₁ | A₂ µs | B₂ µs | Δ₂ |
|---|---:|---:|---:|---:|---:|---:|
| plano_repetida | 219.0 | 241.0 | +10.05% | 227.0 | 251.0 | +10.57% |
| sonda_pares_64_seletor | 1694.5 | 1733.0 | +2.27% | 1651.0 | 1728.5 | +4.69% |
| sonda_ineditas_64_seletor | 2164.0 | 2160.0 | -0.18% | 1989.5 | 2052.5 | +3.17% |
| sonda_livre_64_seletor | 1745.5 | 1737.0 | -0.49% | 1605.0 | 1602.0 | -0.19% |
| sonda_fim_64_seletor | 2103.0 | 2164.5 | +2.92% | 2235.5 | 2059.0 | -7.90% |
| sonda_inicio_64_seletor | 1713.5 | 1769.0 | +3.24% | 1674.0 | 1710.0 | +2.15% |
| sonda_volta_64_seletor | 2100.5 | 2191.0 | +4.31% | 2120.0 | 2058.5 | -2.90% |
| sonda_duas_64_seletor | 2150.0 | 2104.0 | -2.14% | 2297.5 | 2155.0 | -6.20% |
| sonda_colisao_64_seletor | 2602.0 | 2083.0 | -19.95% | 2648.5 | 2255.5 | -14.84% |
| sonda_pares_1_plano | 2780.0 | 2929.0 | +5.36% | 2849.0 | 3132.0 | +9.93% |
| sonda_pares_1_seletor | 1778.0 | 1894.0 | +6.52% | 1898.0 | 1921.5 | +1.24% |

Of 97 controls, 12 and 7 exceeded +5%. Both plan rows above crossed this line twice and warrant investigation. The test does not measure energy or guarantee gains on other hardware.

[1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv) · [1 / metadados.json](resultados/run_01/metadados.json)

[2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv) · [2 / metadados.json](resultados/run_02/metadados.json)

<a id="axia-zh"></a>

## EXP-104 · 结果

[EXP-104](README.md#axia-zh) · [0.21](https://github.com/Samuklvm/Axia/tree/b8711dad7c2e8ced6287d0a316c7a757db100ac8) · [AB](src/sonda.py)

A 为 0.21，B 为 0.22。每组按 ABBABAAB 交替运行八个进程。第二组绑定一个逻辑 CPU。两组在同一机器上部分同时运行。选择器耗时取四个进程的中位数，包含准备。Δ = 100 × (B/A − 1)。九个场景的 ID 顺序保持一致。colisao 未启用签名，两组耗时均下降。持续复用的 pares 场景比旧版慢。

| Linux x64 | A₁ µs | B₁ µs | Δ₁ | A₂ µs | B₂ µs | Δ₂ |
|---|---:|---:|---:|---:|---:|---:|
| plano_repetida | 219.0 | 241.0 | +10.05% | 227.0 | 251.0 | +10.57% |
| sonda_pares_64_seletor | 1694.5 | 1733.0 | +2.27% | 1651.0 | 1728.5 | +4.69% |
| sonda_ineditas_64_seletor | 2164.0 | 2160.0 | -0.18% | 1989.5 | 2052.5 | +3.17% |
| sonda_livre_64_seletor | 1745.5 | 1737.0 | -0.49% | 1605.0 | 1602.0 | -0.19% |
| sonda_fim_64_seletor | 2103.0 | 2164.5 | +2.92% | 2235.5 | 2059.0 | -7.90% |
| sonda_inicio_64_seletor | 1713.5 | 1769.0 | +3.24% | 1674.0 | 1710.0 | +2.15% |
| sonda_volta_64_seletor | 2100.5 | 2191.0 | +4.31% | 2120.0 | 2058.5 | -2.90% |
| sonda_duas_64_seletor | 2150.0 | 2104.0 | -2.14% | 2297.5 | 2155.0 | -6.20% |
| sonda_colisao_64_seletor | 2602.0 | 2083.0 | -19.95% | 2648.5 | 2255.5 | -14.84% |
| sonda_pares_1_plano | 2780.0 | 2929.0 | +5.36% | 2849.0 | 3132.0 | +9.93% |
| sonda_pares_1_seletor | 1778.0 | 1894.0 | +6.52% | 1898.0 | 1921.5 | +1.24% |

97 项对照中分别有 12 项和 7 项超过 +5%。表中两项固定方案在两组中都超过此值，需要进一步调查。测试未测量能耗，其他硬件上的收益仍需验证。

[1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv) · [1 / metadados.json](resultados/run_01/metadados.json)

[2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv) · [2 / metadados.json](resultados/run_02/metadados.json)

<a id="axia-ja"></a>

## EXP-104 · 結果

[EXP-104](README.md#axia-ja) · [0.21](https://github.com/Samuklvm/Axia/tree/b8711dad7c2e8ced6287d0a316c7a757db100ac8) · [AB](src/sonda.py)

A は 0.21、B は 0.22 です。各系列は ABBABAAB の順に 8 プロセスを実行し、2 回目は論理 CPU を一つに固定しました。同じマシンで一部の時間帯が重なっています。選択器の時間は準備を含む 4 プロセスの中央値です。Δ = 100 × (B/A − 1)。9 条件で ID 順は一致しました。colisao はシグネチャを使わず、両系列で時間が短縮しました。再利用が続く pares は旧版より遅くなりました。

| Linux x64 | A₁ µs | B₁ µs | Δ₁ | A₂ µs | B₂ µs | Δ₂ |
|---|---:|---:|---:|---:|---:|---:|
| plano_repetida | 219.0 | 241.0 | +10.05% | 227.0 | 251.0 | +10.57% |
| sonda_pares_64_seletor | 1694.5 | 1733.0 | +2.27% | 1651.0 | 1728.5 | +4.69% |
| sonda_ineditas_64_seletor | 2164.0 | 2160.0 | -0.18% | 1989.5 | 2052.5 | +3.17% |
| sonda_livre_64_seletor | 1745.5 | 1737.0 | -0.49% | 1605.0 | 1602.0 | -0.19% |
| sonda_fim_64_seletor | 2103.0 | 2164.5 | +2.92% | 2235.5 | 2059.0 | -7.90% |
| sonda_inicio_64_seletor | 1713.5 | 1769.0 | +3.24% | 1674.0 | 1710.0 | +2.15% |
| sonda_volta_64_seletor | 2100.5 | 2191.0 | +4.31% | 2120.0 | 2058.5 | -2.90% |
| sonda_duas_64_seletor | 2150.0 | 2104.0 | -2.14% | 2297.5 | 2155.0 | -6.20% |
| sonda_colisao_64_seletor | 2602.0 | 2083.0 | -19.95% | 2648.5 | 2255.5 | -14.84% |
| sonda_pares_1_plano | 2780.0 | 2929.0 | +5.36% | 2849.0 | 3132.0 | +9.93% |
| sonda_pares_1_seletor | 1778.0 | 1894.0 | +6.52% | 1898.0 | 1921.5 | +1.24% |

97 項目のうち +5% を超えたのは 12 件と 7 件です。表の固定プラン 2 件は両系列で超えており、追加調査が必要です。消費電力や他のハードウェアでの改善は未確認です。

[1 / amostras.csv](resultados/run_01/amostras.csv) · [1 / selecao.csv](resultados/run_01/selecao.csv) · [1 / controles.csv](resultados/run_01/controles.csv) · [1 / metadados.json](resultados/run_01/metadados.json)

[2 / amostras.csv](resultados/run_02/amostras.csv) · [2 / selecao.csv](resultados/run_02/selecao.csv) · [2 / controles.csv](resultados/run_02/controles.csv) · [2 / metadados.json](resultados/run_02/metadados.json)

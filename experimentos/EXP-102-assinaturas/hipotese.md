<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

# EXP-102 · Hipótese antes do piloto

Em índices de 32 dimensões com pares de colunas binárias que separam as mesmas linhas, a soma das distâncias à primeira ponta deve conservar todas as distâncias entre linhas e a classificação de qualquer consulta após projeção. Testar também sinais invertidos, amplitudes diferentes, colunas constantes, três valores, divergência só na última linha, duplicatas, empates e extremos i32.

A bancada compara o plano, as regiões com proteção da 0.18, o automático da 0.19 e as assinaturas da 0.20, dentro da mesma versão. A preparação específica e o plano entram no total. O índice comum e a referência ficam de fora. Em 1.024 consultas internas distintas com quatro assinaturas, exigir quatro buscas por via de assinaturas tanto isoladas quanto em lotes de 64, nenhum ID incorreto e tempo menor que o do plano na mediana dos quatro processos B do protocolo ABBABAAB. Medir também o custo quando cada chave é inédita e quando não há pares para combinar. Manter a API opcional e registrar alertas acima de 5% nos controles entre versões.

<a id="axia-en"></a>

## EXP-102 · Hypothesis before the pilot

For binary columns inducing identical row partitions, grouping distances to the first endpoint should preserve row distances and every ranking. Test opposite signs, width changes, constants, late splits, third values, duplicates, ties and i32 limits. For 1,024 distinct interior queries with four keys, require four searches and no incorrect IDs at batch sizes 1 and 64. Median total time across the four B processes in ABBABAAB must beat the fixed plan, including setup. Measure the no-reuse and no-group controls. Flag historical increases above 5%.

<a id="axia-zh"></a>

## EXP-102 · 试运行前的假设

若二值列对行的划分完全相同，则合并到首端点的距离应保留行间距离及所有排名。测试方向相反、跨度不同、常量列、最后一行分裂、第三种取值、重复行、并列及 i32 极值。1,024 个不同的内部查询只有四个签名时，批量为 1 和 64 都须只搜索四次，所有 ID 正确。ABBABAAB 中四次 B 的含准备时间中位数应低于固定计划。同时测量无复用和无分组两种情况，记录历史测试中超过 5% 的增幅。

<a id="axia-ja"></a>

## EXP-102 · 試行前の仮説

行の分割が等しい二値列では、先頭側からの距離を合計しても行間距離と順位が保たれると予測します。向きや幅、定数列、最終行での分離、第三の値、重複、同順位、i32 の両端を検証します。4 種類のキーを持つ 1,024 件の異なる内部クエリを 1 件と 64 件ずつ処理し、各 4 回の探索で全 ID の一致を要求します。ABBABAAB の B 4 回の準備込み中央値で固定プランを上回ることが目標です。再利用なしとグループなしも測定し、従来比 5% 超の増加を記録します。

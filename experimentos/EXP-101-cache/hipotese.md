<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

# EXP-101 · Quando vale a pena abrir o cache de regiões?

Hipótese registrada antes do piloto. Uma sondagem determinística das seis primeiras e das seis últimas consultas consegue evitar a preparação completa em lotes interiores e detectar o retorno de projeções repetidas. Exigir quatro repetições entre consultas diferentes, em lotes de pelo menos doze. Usar uma caixa interior de até oito vetores só para rejeitar candidatos. Antes de usar uma resposta é obrigatório construir a caixa completa.

## Critério por plataforma

Usar a mediana dos quatro processos B na ordem ABBABAAB, com A no commit `92496637f6a93745c7357724a2ea442cbb5bc50c`. Comparar dentro de B, incluindo preparo de plano, reserva, sondagens e execução. O índice já existe. Metas simultâneas por plataforma, sem alterar os limites depois da coleta

- Total de interior até 110% do fixo, sem construir a caixa completa.
- Totais de retorno e parcial até 70% do fixo, com retorno ao caminho direto após a mudança de fase.
- Menos buscas que o LRU em cinco e nenhum erro de ID em qualquer um dos sete casos.

Registrar também os controles antigos entre A e B, alertando para aumentos acima de 5%. Uma diferença de tempo isolada não estabelece causa. Procurar contraexemplos com bordas enganosas, repetições literais e extremos ausentes da amostra. Nenhum resultado permite inferir um limite competitivo geral.

## Extensão depois do piloto local

O piloto de sete perfis ativou a via regional em 8 lotes de retorno, 9 parciais e nenhum interior. Esses perfis não medem o caso em que a sonda acerta a projeção mas a fila não retém as chaves. Acrescentar antes da série principal um controle de seis regiões em rodízio. Se menos de 1/8 das consultas acertarem, passar até três lotes não vazios pelo plano direto. Uma pontuação maior que a do fracasso pode antecipar a volta. Conferir a sequência de decisões, inclusive a volta após o intervalo. As metas de tempo e o limiar de quatro repetições permanecem os mesmos.

<a id="axia-en"></a>

## [EXP-101](conclusao.md#axia-en)

When at least 4 nonliteral repeats appear among the first and last 6 queries, complete the bounds of all indexed rows and probe again. The initial 8 representatives can only rule out candidates. Only full bounds authorize reuse. A hit rate below 1/8 suspends the four-entry cache for up to 3 nonempty batches. A stronger signal may end the pause early. Test return and partial return at up to 70% of fixed time, interior at up to 110%, fewer searches than LRU on five regions, and exact IDs throughout.

<a id="axia-zh"></a>

## [EXP-101](conclusao.md#axia-zh)

检查前后各 6 个查询，若至少有 4 次投影重复且原查询不同，则补全所有行的边界再检验。最初的 8 个代表向量仅用于排除候选。只有完整边界才能授权复用。命中率低于 1/8 时，四槽缓存最多暂停 3 个非空批次，更强的信号可提前恢复。目标为返回及部分返回不超过固定耗时的 70%，内部查询不超过 110%，五区域搜索少于 LRU，所有 ID 一致。

<a id="axia-ja"></a>

## [EXP-101](conclusao.md#axia-ja)

先頭と末尾各 6 件で元のクエリが異なる射影の反復が 4 回以上あれば、全行の境界を計算して再検査します。最初の代表 8 件は候補の除外にだけ使い、完全な境界で再利用を認めます。ヒット率が 1/8 未満なら最大 3 個の空でないバッチで 4 枠のキャッシュを停止し、より強い信号で早期再開します。目標は復帰と部分復帰が固定時間の 70% 以内、内部は 110% 以内、5 領域で LRU より少ない探索、全 ID 一致です。

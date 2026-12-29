<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

# EXP-101 · Resultados

[Protocolo e reprodução](README.md) · [Metas](hipotese.md)

## Primeira coleta local no Linux x64

Medianas de quatro processos da 0.19, intercalados com quatro da 0.18. Cada tempo cobre o plano, o preparo específico e 24 lotes. A variação compara duas escolhas disponíveis na 0.19. Não mede a aceleração de toda a linguagem.

| Perfil | Plano µs | LRU µs | Retorno protegido µs | Automático µs | Automático vs. plano | Buscas automáticas | Lotes regionais |
|---|---:|---:|---:|---:|---:|---:|---:|
| Retorno | 8.150,5 | 2.493 | 2.557,5 | 2.358,5 | −71,06% | 1.025 | 8 |
| Parcial | 8.889,5 | 2.518 | 2.444,5 | 2.327 | −73,82% | 1.002 | 9 |
| Interior | 2.566,5 | 3.167 | 3.449,5 | 2.688,5 | +4,75% | 1.536 | 0 |
| Quatro | 2.147 | 1.159 | 1.194 | 1.420 | −33,86% | 4 | 24 |
| Cinco | 2.054,5 | 3.068 | 1.507 | 1.814,5 | −11,68% | 388 | 24 |
| Franja | 2.175,5 | 1.128 | 1.241,5 | 1.251 | −42,50% | 4 | 24 |
| Dupla | 2.214,5 | 1.092 | 1.078 | 1.168,5 | −47,23% | 7 | 24 |

O critério local passou na mediana. Em interior, as quatro medições automáticas foram 2.704, 4.721, 2.673 e 2.591 µs. Os controles fixos correspondentes foram 2.234, 4.742, 2.514 e 2.619 µs. A primeira rodada sozinha ultrapassou a margem de 10%. Nenhuma construiu a caixa completa. Nos quatro últimos perfis, a proteção sempre ligada foi mais rápida que a escolha automática.

## O que a decisão não garante

No rodízio de seis regiões, todas as doze consultas de cada lote acionado exigem busca. A via regional é acionada nos lotes 1 e 5. Os três intermediários evitam o custo de atualizar a fila, mas as buscas continuam necessárias. Na sequência, onze pontos permitem retomar o cache sem esperar a pausa inteira.

Com 129 linhas e 64 consultas, a fase 3 do teste independente tem 52 consultas externas no meio. As pontas distintas deixam o plano direto ativo. Na fase 5, o mesmo tamanho de lote apresenta o engano inverso e inicia uma pausa. As 374.912 posições dos 1.080 lotes do ensaio coincidiram com a ordenação por distância e ID. A bancada principal confere outros 107.520 IDs por via em cada processo B.

## Controles entre versões

Quatro dos 35 controles aumentaram acima de 5% na primeira coleta local. Foram `blocos_intercalada` (+5,19%), `plano_intercalada` (+19,97%), `plano_colapso` (+11,38%) e `ciclo_alternada` (+6,63%). O lote de 64 consultas variou −2,80%, a colisão do filtro −3,23% e o preparo de vetores distintos −2,97%. Há variação entre processos e o plano pode mudar por medição. Esses resultados isolados não determinam a causa dos aumentos.

## Quando o preparo se paga

Para cada processo B da coleta local, subtraí o tempo do plano do automático e acumulei a diferença lote a lote. A diferença inicia em `cache_inicio`, porque o preparo do plano é comum. Em seguida entram os tempos das linhas `cache_us` menos os da coluna fixa de `regiao_us`. A tabela indica o primeiro lote a partir do qual o tempo acumulado automático fica estritamente abaixo do fixo até o fim. Um traço indica que o ciclo acabou sem economia acumulada.

| Perfil | B2 | B3 | B5 | B8 |
|---|---:|---:|---:|---:|
| Retorno | 7 | 7 | 7 | 6 |
| Parcial | 1 | 1 | 7 | 7 |
| Interior | — | 3 | — | 13 |
| Quatro | 6 | 6 | — | 6 |
| Cinco | 11 | 13 | 10 | 24 |
| Franja | 6 | 6 | 5 | 5 |
| Dupla | 5 | 6 | 9 | 6 |

Em retorno, o primeiro lote com reutilização é o sétimo. A mediana da diferença acumulada passou de +53,5 µs ao fim do sexto para −424,5 µs ao fim do sétimo. Diferenças anteriores à primeira ativação, assim como as vitórias em interior, podem refletir ruído na cronometragem. A preparação regional protegida de interior custou 256,5 µs na mediana. A automática reservou seu estado em 4,5 µs e nenhum dos quatro processos precisou completar a caixa. Nos casos com ativação, a construção integral ainda entra no lote correspondente.

## Repetição com o mesmo programa

Para isolar a troca de compilador, as duas versões compilaram a mesma fonte dos controles da 0.18. O programa chamou somente lotes, blocos, filtros, planos e fluxos sobre as bases da função `comparar_cortex`. A execução foi limitada ao mesmo processador lógico no Linux x64, repetindo ABBABAAB quatro vezes. Esses 32 processos adicionais cobrem 29 dos 35 controles. Não cobrem o preparo inicial do índice, a busca individual das duas bases nem a grade.

| Controle | Primeira coleta | Repetição com fonte comum |
|---|---:|---:|
| Blocos intercalados | +5,19% | −1,43% |
| Plano intercalado | +19,97% | −1,69% |
| Plano em colapso | +11,38% | +2,82% |
| Ciclo alternado | +6,63% | +2,74% |
| Plano com repetição | −8,15% | +12,98% |
| Ciclo agrupado | +2,64% | +5,18% |

Nenhum dos quatro primeiros alertas passou de 5% de novo. Outros dois passaram nessa repetição. O lote de 64 consultas variou −5,88%, o filtro com colisão ficou em 45 µs nas duas versões e o plano Q16 variou +3,54%. As comparações auxiliares têm duração e contexto de execução diferentes. Um aumento que não se repete continua merecendo acompanhamento em outras máquinas.

## Segunda coleta e tentativa de saída antecipada

O teste do comparador empacotado com os executáveis Linux repetiu os oito processos. Retorno e parcial marcaram −71,59% e −74,31%. Interior chegou a +13,01%, acima da meta de 10%. O mesmo binário passou na primeira coleta e falhou nesse critério na segunda.

Testei também uma variante que compara primeiro uma coordenada projetada das doze consultas. Se os doze valores são distintos, a pontuação é zero. No primeiro empate volta a comparar as projeções completas. A comparação exploratória usou 32 processos por variante, em um único processador lógico. Para isolar o trecho de busca, retirou a referência bruta entre lotes, manteve a igualdade das quatro saídas e verificou os contadores em todos os relatórios.

Em interior, a mediana por processo da variação contra o plano passou de +4,00% para +2,50%. Em cinco, a economia caiu de 21,04% para 16,08%. Em franja, de 41,06% para 36,67%. A variante ficou fora dos executáveis distribuídos. O controle mede o efeito conjunto da alteração do caminho e da disposição do binário. Não isola o custo de uma única instrução.

## Primeiras execuções nas quatro plataformas

As duas execuções do [primeiro commit](https://github.com/Samuklvm/Axia/commit/f29700db5891f2b3d77df09bd008f0150b5c6aa1) usaram os mesmos oito binários da revisão final. Os valores comparam o automático ao plano fixo dentro de B. O último campo lista os controles que ficaram mais de 5% acima da versão A. As linhas levam aos registros de cada máquina.

| Plataforma e execução | Retorno | Parcial | Interior | Cinco | Controles acima de +5% |
|---|---:|---:|---:|---:|---|
| [Windows x64 · branch](https://github.com/Samuklvm/Axia/actions/runs/52375737787/job/162003140629) | −64,27% | −65,52% | +4,65% | −17,55% | `busca_exemplo` +5,89%, `blocos_q16` +10,11% |
| [Linux x64 · branch](https://github.com/Samuklvm/Axia/actions/runs/52375737787/job/162003141011) | −69,61% | −71,15% | +3,82% | −28,31% | `plano_curta` +5,60% |
| [Windows ARM64 · branch](https://github.com/Samuklvm/Axia/actions/runs/52375737787/job/162003141017) | −51,01% | −52,11% | +4,02% | −21,19% | `filtro_colisao` +5,19% |
| [Linux ARM64 · branch](https://github.com/Samuklvm/Axia/actions/runs/52375737787/job/162003141103) | −50,58% | −51,83% | +3,98% | −20,40% | Nenhum |
| [Windows x64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52375747774/job/162003177954) | −64,83% | −66,10% | +2,56% | −18,06% | `blocos_q16` +5,84% |
| [Linux x64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52375747774/job/162003177615) | −70,03% | −70,41% | +2,74% | −29,83% | `ciclo_persistente` +5,12% |
| [Windows ARM64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52375747774/job/162003177702) | −51,01% | −52,20% | +3,85% | −21,48% | Nenhum |
| [Linux ARM64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52375747774/job/162003177764) | −45,92% | −46,64% | +3,29% | −22,50% | `filtro_q16` +7,04%, `filtro_distintas` +9,50%, `filtro_ruido` +7,04%, `filtro_varios` +10,39% |

Os oito conjuntos cumpriram as metas por plataforma. O custo em interior ficou entre +2,56% e +4,65%. O resultado local de +13,01% mostra que a meta não é garantida. A decisão usa repetições e acertos, sem conhecer antecipadamente os tempos do processador.

## Integração na 0.19

Nas quatro plataformas, a seleção reduziu o tempo de retorno de 50,62% a 70,74% frente ao plano fixo. No interior sem reaproveitamento, custou de 1,22% a 4,30% a mais. Foram verificadas 107.520 posições por via. O ensaio local adicional de +13,01% ultrapassou a meta de 10%. Abaixo de 12 consultas a sonda fica inativa. O [teste de partições](src/particoes.ax) encontrou 4.096 buscas em lotes de 1, 7 ou 11, 1.700 em lotes de 64 e 1.428 em lotes de 31. A ordem dos IDs permaneceu igual.

| OS | retorno | parcial | interior | cinco |
|---|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160459) | −64,38% | −66,04% | +3,61% | −18,26% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160659) | −70,74% | −71,21% | +1,22% | −31,80% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160488) | −51,10% | −51,84% | +4,30% | −21,42% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160535) | −50,62% | −51,64% | +4,12% | −20,28% |

<a id="axia-en"></a>

## EXP-101 · Automatic L1 cache

On the four platforms, automatic selection cut return time by 50.62% to 70.74% against the fixed plan, with 1.22% to 4.30% overhead without reuse. All 107,520 positions per path matched. One local repeat reached +13.01%, above the 10% target. The [partition test](src/particoes.ax) needed 4,096 searches at sizes 1, 7 and 11, 1,700 at 64 and 1,428 at 31. Rankings stayed identical.

| OS | retorno | parcial | interior | cinco |
|---|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160459) | −64,38% | −66,04% | +3,61% | −18,26% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160659) | −70,74% | −71,21% | +1,22% | −31,80% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160488) | −51,10% | −51,84% | +4,30% | −21,42% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160535) | −50,62% | −51,64% | +4,12% | −20,28% |

<a id="axia-zh"></a>

## EXP-101 · 自动 L1 缓存

四个平台的返回阶段相对固定计划耗时下降 50.62% 至 70.74%，无复用时增加 1.22% 至 4.30%。每种方式的 107,520 个位置均一致。本地一次重复测试增加 13.01%，超过 10% 目标。[分批测试](src/particoes.ax) 中，每批 1、7 或 11 个查询都需 4,096 次搜索，每批 64 个需 1,700 次，每批 31 个需 1,428 次。排序保持一致。

| OS | retorno | parcial | interior | cinco |
|---|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160459) | −64,38% | −66,04% | +3,61% | −18,26% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160659) | −70,74% | −71,21% | +1,22% | −31,80% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160488) | −51,10% | −51,84% | +4,30% | −21,42% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160535) | −50,62% | −51,64% | +4,12% | −20,28% |

<a id="axia-ja"></a>

## EXP-101 · 自動 L1 キャッシュ

4 環境で復帰時の時間は固定プラン比 50.62% から 70.74% 短縮し、再利用なしでは 1.22% から 4.30% 増加しました。各方式で 107,520 件が一致しました。ローカル再試行では +13.01% となり、目標の 10% を超えました。[分割テスト](src/particoes.ax) で 1、7、11 件ずつの場合は 4,096 回、64 件で 1,700 回、31 件で 1,428 回の探索でした。順位は同じです。

| OS | retorno | parcial | interior | cinco |
|---|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160459) | −64,38% | −66,04% | +3,61% | −18,26% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160659) | −70,74% | −71,21% | +1,22% | −31,80% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160488) | −51,10% | −51,84% | +4,30% | −21,42% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52442326489/job/162228160535) | −50,62% | −51,64% | +4,12% | −20,28% |

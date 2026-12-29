<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

# EXP-099 · Custo da retomada

[Método e limites](README.md) · [Hipótese](hipotese.md) · [Execução nas quatro plataformas](https://github.com/Samuklvm/Axia/actions/runs/52294263058)

O tempo do lote de reconfirmação caiu mais de 50% nas quatro máquinas desta execução, tanto na volta normal quanto depois da consulta enganosa. A meta de 40% em x64 foi atingida. O plano fixo ainda venceu o ciclo de retorno nas quatro máquinas. A redução de trabalho se concentra em um lote dos 24.

## O que mudou entre as versões

Cada máquina alternou quatro processos da 0.16 e quatro da 0.17. São medianas por versão em µs. As duas colunas de variação do lote 16 comparam o fluxo da 0.17 com o da 0.16. A última coluna também compara versões, somando os 24 lotes de retorno com os preparos.

| Máquina | Retorno 16 na 0.16 | Retorno 16 na 0.17 | Variação | Engano 16 | Retorno completo |
|---|---:|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52294263058/job/161725097241) | 445,5 | 180,5 | −59,48% | −58,06% | −9,55% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52294263058/job/161725097163) | 429,5 | 188 | −56,23% | −55,95% | −3,95% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52294263058/job/161725097524) | 528,5 | 235 | −55,53% | −52,97% | −8,83% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52294263058/job/161725097153) | 475,5 | 232 | −51,21% | −52,74% | −3,79% |

Em Windows x64, o retorno completo passou de 8.124,5 para 7.348,5 µs. O plano fixo da própria 0.17 levou 7.232 µs. No engano, o lote ficou mais barato, mas o ciclo subiu de 7.637,5 para 7.748,5 µs. Em cada máquina houve quatro aprovações curtas no retorno, quatro no engano e nenhuma na volta parcial.

## Fluxo e plano fixo da 0.17

Cada fator é a mediana do tempo fixo dividida pela mediana do tempo do fluxo. Acima de 1 o fluxo venceu. A comparação é interna à 0.17.

| Máquina | Q16 | Agrupada | Intercalada | Retorno | Pulso | Alternada | Engano | Persistente | Parcial |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Windows x64 | 1,279 | 3,794 | 2,740 | 0,984 | 0,985 | 1,001 | 0,980 | 1,001 | 0,950 |
| Linux x64 | 1,352 | 3,955 | 3,008 | 0,992 | 1,016 | 1,009 | 0,983 | 1,004 | 0,960 |
| Windows ARM64 | 1,090 | 3,138 | 1,987 | 0,981 | 0,993 | 1,004 | 0,984 | 0,995 | 0,960 |
| Linux ARM64 | 1,075 | 3,102 | 2,010 | 0,982 | 0,996 | 0,998 | 0,983 | 1,004 | 0,953 |

No caso persistente, começar no padrão depois de dois lotes evitou insistir em uma estratégia inadequada. O fator ficou perto de 1. A contagem de recuos e o tempo total são métricas diferentes.

## Repetições locais e alerta no pulso

Três sessões em Linux x64 com afinidade na CPU lógica 4 somaram 12 processos por versão. No retorno, o lote 16 caiu de 425,5 para 177 µs (−58,40%) e o ciclo foi de 8.816 para 8.808,5 µs (−0,09%). No engano, o lote caiu de 403,5 para 173 µs (−57,13%) e o ciclo de 8.739,5 para 8.401,5 µs (−3,87%). Em Q16, agrupada e intercalada, o fluxo venceu o plano fixo nas 12 execuções locais de cada caso.

Nenhum dos 23 controles anteriores ao fluxo piorou mais de 10% na agregação dessas três sessões. Houve picos em sessões isoladas, principalmente no preparo. Entre os sete ciclos de fluxo, o pulso piorou 20,36%, de 3.575,5 para 4.303,5 µs. Um lote próximo chegou a 2.149 µs na 0.17. A comparação curta não foi acionada no pulso. As amostras completas foram mantidas.

Para isolar o caso, compilei o mesmo gerador e a função `medir_fluxo` da 0.16 com os dois compiladores. Executei apenas o pulso, sem formatação do fator, em seis sequências A B B A B A A B com afinidade na CPU lógica 5. A mediana dos 24 processos de cada versão passou de 3.190 para 3.282,5 µs (+2,90%). Na integração, o pulso variou de −1,94% a +3,08%. A causa da oscilação maior no conjunto local permanece aberta. Os tempos são diagnósticos e não estimam desempenho em outra máquina.

## Exatidão e número de chamadas

A conferência independente comparou 1.104 sondagens em 21 bases e 754.320 IDs em 255 fluxos. O teste de consultas ocultas verificou todos os 527 alvos de 2 a 32 grupos e usou 5.952 chamadas de distância na solução especializada. A validação exaustiva também testou as distâncias de todas as linhas.

| Grupos | Linhas | Linhas excluídas pela sondagem geral | Pior caso do solucionador especializado | Chamadas somadas para todos os alvos |
|---:|---:|---:|---:|---:|
| 2 | 64 | 32 | 1 | 2 |
| 4 | 128 | 96 | 3 | 9 |
| 8 | 256 | 224 | 7 | 35 |
| 16 | 512 | 480 | 15 | 135 |
| 32 | 1.024 | 992 | 31 | 527 |

A sondagem genérica lê os m centros e conta os descartes. O solucionador especializado explora a promessa de um único eixo positivo e atinge o limite de m − 1 chamadas no pior caso. A [demonstração](README.md#quantas-consultas-são-necessárias) depende dessa família e da interface de acesso por distâncias. Os dois testes medem operações diferentes. Não há fator de aceleração inferido da contagem.

## Extensão a dois eixos positivos na 0.19

A Axia identificou os 5.456 pares para m de 2 até 32, usando 92.225 perguntas no total. Conferiu ainda a ordem de 54.560 IDs contra a busca exaustiva, fora desse custo. Com m = 32, os 496 pares exigiram 10.880 perguntas e o máximo foi 31. A primeira resposta positiva deixa 31 possibilidades para o parceiro. Uma resposta negativa ao primeiro grupo deixa 465 pares. A [prova e a regra de parada](README.md#dois-eixos-ocultos) dependem do acesso exclusivo por distâncias e da quantidade de eixos positivos conhecida.

<a id="axia-en"></a>

## [EXP-099](src/dois_eixos.ax) · 0.19

After two batches signal a return, four short timing pairs can confirm the switch. The two-positive-axis extension enumerated 5,456 pairs for 2 to 32 groups. It used 92,225 distance queries and checked 54,560 IDs by exhaustive search. With m ≥ 3, leaving one positive and one negative in the last two groups requires m − 1 queries in the worst case. Compile and run the linked Axia program with the 0.19 Core or later.

<a id="axia-zh"></a>

## [EXP-099](src/dois_eixos.ax) · 0.19

连续两批出现恢复信号后，可用四组短计时确认切换。双正轴测试枚举 2 至 32 组中的 5,456 对，使用 92,225 次距离查询，穷举核对 54,560 个 ID。m ≥ 3 时，若最后两组一正一负，最坏情形需要 m − 1 次查询。使用 0.19 或更新版本编译并运行所链接的 Axia 程序。

<a id="axia-ja"></a>

## [EXP-099](src/dois_eixos.ax) · 0.19

復帰の兆候が 2 バッチ続くと短い計測 4 対で切替を確認できます。正の軸が二つの拡張では 2 から 32 グループの 5,456 組を列挙し、距離を 92,225 回問い合わせ、全探索と 54,560 ID を照合しました。m ≥ 3 で最後の二つに正と負が一つずつ残ると、最悪時に m − 1 回が必要です。リンク先を Core 0.19 以降でコンパイルして実行してください。

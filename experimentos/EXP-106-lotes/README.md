<a id="axia-pt"></a>

# EXP-106 · Recuperar consultas expulsas do lote L1

A tabela da 0.22 escolhe a primeira vaga com as coordenadas 0, 7 e 31. Quando só outra coordenada varia, quatro vagas precisam atender a todas as consultas. Este experimento mede quantas buscas completas uma segunda tabela pode poupar com a mesma área de trabalho.

## Regra e garantias

Cada entrada guarda a posição de uma consulta, acrescida de um. Zero indica vaga livre. A biblioteca limita cada alocação a 2³⁰ bytes. A lista de ponteiros de oito bytes admite no máximo 2²⁷ consultas, portanto um índice de 32 bits basta. Os 512 bytes antes usados por 64 inteiros de 64 bits passam a conter duas tabelas de 64 inteiros de 32 bits.

A primeira mantém as quatro tentativas e a política de substituição da 0.22. Na segunda expulsão do lote, a Axia escolhe a primeira coordenada que difere entre a nova consulta e a expulsa. A diferença absoluta dos dois valores define a escala, de 1 a 2³² − 1. A vaga de reserva para o valor v é `piso((v + 2³¹) / escala) mod 64`. A Axia lê a vaga da consulta antes de gravar a expulsa, inclusive se ambas apontam à mesma vaga. O reuso sempre exige igualdade integral dos 32 valores.

Mesmo quando a reserva acerta, a tabela principal recebe a consulta que receberia na 0.22. Por indução, antes de cada consulta as duas versões têm a mesma tabela principal. Todo acerto antigo continua sendo acerto. A reserva só pode diminuir o número de buscas dentro dessa rotina. O tempo pode aumentar devido à escolha da coordenada, ao cálculo das vagas e a até uma comparação adicional por expulsão. A tabela dura uma única chamada e não aumenta os `k+80` inteiros da área de trabalho.

## Comparação funcional

O [programa em Axia](src/expulsoes.ax) testa 68 lotes de 64 consultas com k = 5. Cada lote é executado pelo índice e pelo plano fixo, reutilizando a área. O programa compara 21.760 IDs de cada via à referência escalar, incluindo duplicatas e empates. As contagens abaixo foram verificadas por lote no Windows x64. [Critérios](hipotese.md) · [Resultados e limites](conclusao.md)

| Perfil | Lotes | Buscas na 0.22 | Buscas com reserva |
|---|---:|---:|---:|
| Ciclo de 16, varia um eixo fora da chave | 29 | 55 | 17 |
| Ciclo de 16, passo −64 a partir do máximo de i32 | 32 | 55 | 17 |
| Ciclo de 16, varia um dos três eixos da chave com passo 1 | 3 | 16 | 16 |
| Uma consulta distinta | 1 | 1 | 1 |
| Quatro distintas em conflito | 1 | 4 | 4 |
| Todas inéditas | 1 | 64 | 64 |
| Escala enganosa entre os extremos de i32 | 1 | 64 | 64 |

Nos ciclos com conflito, a tabela principal conserva a segunda, a terceira e a quarta consultas. As outras treze disputam a primeira vaga. A 0.22 precisa de 16 + 3 × 13 buscas. A reserva perde só a primeira expulsão, anterior à escolha da escala, e precisa de 16 + 1 buscas. A redução observada foi de 69,09% nas buscas desses perfis. O último controle força quase todos os valores para a mesma vaga da reserva e elimina o ganho. O teste não mede tempo ou energia.

## Reprodução no Windows x64

Na raiz do repositório, aponte `$base` para o compilador da [0.22](https://github.com/Samuklvm/Axia/tree/6ea7e251a3c2ae1e42610abe4d1698a2b686e865/axia/bin/windows-x64). Compile o mesmo programa com os dois compiladores. Só a execução de referência recebe `--base`.

```powershell
$fonte = 'experimentos/EXP-106-lotes/src/expulsoes.ax'
& $base build $fonte -o "$env:TEMP/exp106-base.exe"
& "$env:TEMP/exp106-base.exe" --base
& $base build axia/axia.ax -o "$env:TEMP/exp106-axia.exe"
& "$env:TEMP/exp106-axia.exe" build $fonte -o "$env:TEMP/exp106-novo.exe"
& "$env:TEMP/exp106-novo.exe"
```

As duas execuções devem terminar com `AXIA-OK 68 4352 21760`.

<a id="axia-en"></a>

## Recovering evicted queries

The primary and secondary tables together fit in the 512 bytes previously used by one table. It reduced full searches from 55 to 17 in 61 batches of 64 queries. The seven controls kept their original search counts, including a poor choice of scale. Every hit still requires all 32 coordinates to match. [Results and limits](conclusao.md)

<a id="axia-zh"></a>

## 复用被替换的查询

两个表合计仍占 512 字节。在 61 批测试中，每批 64 个查询，完整搜索次数从 55 次降至 17 次。其余七个对照批次的搜索次数不变，其中包括缩放不合适的情况。每次命中仍须核对全部 32 个坐标。[结果与局限](conclusao.md)

<a id="axia-ja"></a>

## 追い出されたクエリの再利用

二つの表は合計 512 バイトに収まります。64 件ずつの 61 バッチで、全検索の回数が 55 回から 17 回に減りました。尺度の選択に失敗した例を含め、残りの 7 バッチでは変わりませんでした。再利用の際は 32 座標すべての一致を確認します。[結果と制約](conclusao.md)

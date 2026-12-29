<p align="center">
  <a href="#axia-pt"><img alt="Português" src="https://img.shields.io/badge/Portugu%C3%AAs-D97757?style=for-the-badge"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-262624?style=for-the-badge"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-262624?style=for-the-badge"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-262624?style=for-the-badge"></a>
</p>

<a id="axia-pt"></a>

# EXP-099 · Confirmar a retomada sem repetir uma busca inteira

[Critérios prévios](hipotese.md) · [Resultados](conclusao.md) · [API e exemplo](../../axia/matematica/README.md#retomada-da-busca-por-blocos)

O [EXP-098](../EXP-098-fluxo/README.md) mostrou que a volta a uma estratégia conhecida ainda custava caro. A 0.17 mantém a seleção por evidência e reduz dois trabalhos repetidos. O [diretório](../../axia/rt/blocos_l1.ax) estima o conjunto que resta examinar sem ordenar vizinhos. O [fluxo](../../axia/rt/fluxo_l1.ax) distribui as oito perguntas da amostra entre quatro pares quando há condições para uma confirmação curta.

## Contagem de descartes

Para um bloco de centro c e raio r, todas as distâncias da consulta q estão entre d(q,c) − r e d(q,c) + r. O menor dos limites superiores entre blocos com pelo menos k linhas é um teto para a distância do k-ésimo vizinho. Somente um limite inferior **estritamente maior** que esse teto permite descartar um bloco. O empate preserva todos os candidatos. Na cauda, a soma usa o tamanho real do último bloco.

A sondagem conta os IDs que essa regra elimina. Não calcula os IDs dos vizinhos. O ranking final continua usando as distâncias originais. Com m blocos ativos, a contagem calcula m distâncias a centros e faz no máximo outra passagem pelos m limites. A construção anterior do índice e dos raios tem custo próprio. Quando não há corte na primeira consulta, a última sozinha não consegue excluir n linhas. Sem outro auxiliar disponível, o fluxo pode dispensar a coleta da amostra nessa tentativa de retomada.

## Confirmação

A retomada provisória por blocos exige que a primeira consulta elimine pelo menos 75% das linhas. A via curta exige ainda dois apoios consecutivos da mesma estratégia provisória, com pelo menos 16 buscas efetivas em cada lote, oito consultas distintas na amostra e nenhum recuo. A guarda dos três insucessos consecutivos continua ativa. Um apoio parcial pode levar à prova completa.

No segundo lote, o Core divide a amostra em quatro duplas. Cada dupla é executada nas duas vias. A ordem dos pares é AB, BA, BA, AB. A é o padrão e B é a alternativa. O Core exige pelo menos três vitórias estritas de B e mediana de B de no máximo 75% da de A. O total da prova curta é 16 buscas. Se a prova falhar, inclusive por resolução do relógio, a medição normal repete a amostra completa quatro vezes em cada via. Nesse caso podem ocorrer até 80 buscas de teste. A medição normal mantém a margem de 10% e as três vitórias. A via curta nunca promove uma escolha inicial ou um filtro de bytes.

O estado ocupa 544 + 16k bytes, além dos auxiliares preparados para o fluxo. São 48 bytes adicionais por fluxo sobre a 0.16. A construção fica na arena do Core. A busca verifica o cursor do alocador e reutiliza a área interna. Consultar os perfis e chamar a função avulsa de contagem tem custo de alocação separado. O fluxo continua sequencial.

## Medições e controles

A [bancada](../../axia/matematica/bancada_fluxo.ax) preserva os sete perfis, o rodízio de seis ordens e os tempos do EXP-098. A soma do fluxo inclui os dois preparos e todas as sondagens e decisões. A soma fixa inclui o preparo do plano. A criação do índice comum, as perguntas, a conferência e o registro dos perfis ficam fora das três medições.

- **Persistente** repete a entrada distante de `mudanca` do EXP-097 em 32 lotes. Quando o plano inicial usa blocos, o fluxo deve suspendê-los após dois lotes com 61 recuos cada. O terceiro já inicia no padrão.
- **Parcial** segue a sequência de retorno. No lote 15, há 40 perguntas próximas e 24 distantes. Se o fluxo usa blocos, três perguntas distantes sem descartes deixam 21 recuos. A prova curta fica impedida no lote seguinte.

A soma é de 224 lotes com 64 consultas e k igual a 10. Cada método confere 143.360 IDs. O [verificador](src/retomada.py) reproduz as decisões a partir do modo inicial, das fases conhecidas e dos tempos publicados. Ele confere os 17 campos anteriores, os seis novos e os totais. Os [controles sintéticos](src/controles.py) incluem margem exata, resultado fraco, relógio inválido e 25 alterações de registros que precisam ser rejeitadas. A [referência geométrica](src/contagem.py) usa o cálculo por conjuntos do EXP-095.

## Quantas consultas são necessárias?

O [programa adicional](src/consultas.ax) estuda uma família restrita em que o solucionador só recebe distâncias a linhas escolhidas. Este ensaio lógico é separado do cronômetro da bancada. Há m grupos, com m entre 2 e 32. A linha i do grupo g tem valor 1.000 + i no eixo g e zero nos demais, com i de 0 a 31. A consulta oculta tem uma coordenada +1.000 entre os m primeiros eixos e −1.000 nas outras 31. É preciso devolver os dez IDs mais próximos em ordem.

Se o grupo consultado for o eixo positivo, a distância é 31.000 + i. Caso contrário é 33.000 + i. Perguntar por qualquer linha de um grupo só informa se esse é o grupo correto. Após respostas negativas em até m − 2 grupos distintos, ainda existem dois alvos compatíveis com toda a sequência e suas respostas corretas são diferentes. Logo, todo algoritmo determinístico que sempre acerta precisa de pelo menos m − 1 chamadas no pior caso. Testar um representante por grupo e deduzir o último por eliminação atinge esse limite. Os IDs são os dez primeiros do grupo encontrado.

O teste passa a consulta como argumento opaco por convenção. Apenas a rotina de distância lê suas coordenadas durante a solução. A conferência exaustiva, o diretório e a preparação têm contagens separadas. O modelo com acesso direto às coordenadas permite descobrir o eixo positivo sem perguntar distâncias. O resultado não estabelece limite para bases arbitrárias.

## Reprodução em Linux x64

Use a [bancada anterior](https://github.com/Samuklvm/Axia/tree/3936f0decec28abc7bf2168f7da941dc341b8ce6/axia/bin) e destinos novos. Execute a partir da raiz.

```sh
s=experimentos/EXP-099-retomada/src
ax=axia/bin/linux-x64/axia
"$ax" build "$s/consultas.ax" -o /tmp/axia-consultas
/tmp/axia-consultas
python3 -B "$s/controles.py"
python3 -B "$s/contagem.py" "$ax"
python3 -B experimentos/EXP-098-fluxo/src/referencia.py "$ax"
python3 -B "$s/comparar.py" ../referencia-016/axia/bin/linux-x64/bancada axia/bin/linux-x64/bancada medicao
python3 -B "$s/comparar.py" medicao
python3 -B "$s/retomada.py" medicao/*_B.txt
```

O [comparador](src/comparar.py) valida hashes, intercala processos na ordem A B B A B A A B e salva as amostras e os metadados. A é a 0.16 e B a 0.17. Os testes são discretos, inteiros e sem treinamento por gradiente. Python participa da auditoria externa. A bancada em Axia funciona sozinha.

## Compatibilidade dos relatórios

O [comparador](src/comparar.py) da 0.16 com a 0.17 compartilha a [coleta dos controles](src/medicao_fluxo.py) com o EXP-100. Cada experimento conserva seu par de binários, os perfis de cada versão e o formato de saída. Para reler uma execução histórica, passe o diretório que contém os oito TXT e o arquivo de metadados ao comparador correspondente.

## Dois eixos ocultos

O [ensaio adicional da 0.19](src/dois_eixos.ax) permite exatamente dois grupos positivos entre m, com 2 ≤ m ≤ 32. A base e as consultas continuam com 32 coordenadas. Para a linha i de um grupo positivo, a distância é 31.000 + i. Para um negativo é 33.000 + i. Uma consulta ao representante revela unicamente se o grupo é positivo.

Com p positivos já identificados e u grupos ainda sem resposta, restam todas as combinações de 2 − p entre u. Se ainda falta identificar um positivo e um negativo, há ao menos duas respostas possíveis, com listas diferentes dos dez vizinhos. O solucionador para ao identificar ambos os positivos ou todos os m − 2 negativos. Os IDs dos dois grupos empatam a cada deslocamento e saem do menor grupo para o maior.

Para m ≥ 3, um adversário pode deixar entre os dois últimos grupos um positivo e um negativo. Basta responder um positivo e m − 3 negativos nas primeiras m − 2 perguntas a grupos distintos. Perguntar novamente pelo mesmo grupo não distingue mais pares. O pior caso exige m − 1 perguntas, e o procedimento atinge esse limite. Para m = 2, nenhuma pergunta é necessária.

Para somar os custos na ordem fixa, considere os pares uniformemente. O procedimento economiza o trecho final de sinais iguais. Os dois positivos dividem os m − 2 negativos em três lacunas com o mesmo tamanho médio. A lacuna final tem média (m − 2)/3. Invertendo os sinais, a última lacuna de positivos tem média 2/(m − 1). Em cada sequência só uma das duas lacunas finais é não vazia. Subtraindo as duas médias de m e multiplicando pela quantidade de pares, a soma é m(m² − 4)/3. O programa confere a expressão em cada tamanho contra a contagem direta.

<a id="axia-en"></a>

## [EXP-099](src/dois_eixos.ax) · 0.19

After two batches signal a return, four short timing pairs can confirm the switch. The two-positive-axis extension enumerated 5,456 pairs for 2 to 32 groups. It used 92,225 distance queries and checked 54,560 IDs by exhaustive search. With m ≥ 3, leaving one positive and one negative in the last two groups requires m − 1 queries in the worst case. Compile and run the linked Axia program with the 0.19 Core or later.

<a id="axia-zh"></a>

## [EXP-099](src/dois_eixos.ax) · 0.19

连续两批出现恢复信号后，可用四组短计时确认切换。双正轴测试枚举 2 至 32 组中的 5,456 对，使用 92,225 次距离查询，穷举核对 54,560 个 ID。m ≥ 3 时，若最后两组一正一负，最坏情形需要 m − 1 次查询。使用 0.19 或更新版本编译并运行所链接的 Axia 程序。

<a id="axia-ja"></a>

## [EXP-099](src/dois_eixos.ax) · 0.19

復帰の兆候が 2 バッチ続くと短い計測 4 対で切替を確認できます。正の軸が二つの拡張では 2 から 32 グループの 5,456 組を列挙し、距離を 92,225 回問い合わせ、全探索と 54,560 ID を照合しました。m ≥ 3 で最後の二つに正と負が一つずつ残ると、最悪時に m − 1 回が必要です。リンク先を Core 0.19 以降でコンパイルして実行してください。

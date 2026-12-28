# EXP-100 · Quando guardar classificações compensa

[Método](README.md) · [Critérios e revisão do piloto](hipotese.md)

O cache com retorno protegido atingiu a meta de economizar pelo menos 30% frente ao plano fixo nos dois cenários de retomada em x64. A maior parte do ganho veio da reutilização das respostas. A política LRU foi ligeiramente mais rápida que a protegida nos dois cenários em x64. A escolha de quem sai do cache fez diferença no rodízio de cinco regiões.

Em Linux x64, a referência independente conferiu 221.352 IDs em 438 lotes sobre 14 bases. Foram incluídos índices com uma única linha, duplicatas, empates, colunas constantes, limites de i32 e k igual ao tamanho do índice. A bancada acrescentou sete ciclos com 168 lotes e 107.520 IDs por método.

## Tempos nas quatro plataformas

Na [execução de referência](https://github.com/Samuklvm/Axia/actions/runs/52364856720), cada máquina alternou quatro processos da 0.17 e quatro da 0.18 na ordem A B B A B A A B. Os sete perfis de regiões comparam três estratégias **da mesma 0.18**. Os tempos em µs são medianas de quatro ciclos de 24 lotes. Incluem o plano e a preparação do cache, quando usado. O índice comum já estava pronto. Valores negativos indicam menos tempo.

### Retorno

| Máquina | Plano fixo | LRU | Retorno protegido | Protegido vs. fixo |
|---|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802686) | 7.388,5 | 2.652,5 | 2.720,5 | −63,18% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802748) | 10.622 | 4.228 | 4.264,5 | −59,85% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802535) | 5.550,5 | 3.250,5 | 3.288 | −40,76% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802716) | 7.349,5 | 3.997,5 | 3.984,5 | −45,79% |

### Volta parcial

| Máquina | Plano fixo | LRU | Retorno protegido | Protegido vs. fixo |
|---|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802686) | 7.437,5 | 2.665,5 | 2.731 | −63,28% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802748) | 10.966,5 | 4.203 | 4.268 | −61,08% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802535) | 5.707 | 3.253,5 | 3.274 | −42,63% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802716) | 7.499,5 | 3.927 | 3.954 | −47,28% |

### Demais perfis

A tabela mostra a variação de tempo do retorno protegido em relação ao plano fixo. Em “Interior parcial”, 31 das 32 coordenadas da consulta ficam fora da caixa. A última pode assumir quatro valores dentro dela.

| Máquina | Sem acertos | Quatro | Cinco | Interior parcial | Alternância |
|---|---:|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802686) | +28,06% | −44,03% | −22,48% | −47,61% | −48,42% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802748) | +25,99% | −53,57% | −30,77% | −46,72% | −55,22% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802535) | +32,12% | −49,90% | −26,01% | −42,73% | −49,67% |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802716) | +31,64% | −51,14% | −25,38% | −45,44% | −52,31% |

### Controles da 0.17 para a 0.18

Cada máquina também comparou 35 controles comuns, incluindo os nove ciclos do fluxo anterior. O limiar de investigação foi aumento superior a 10% na mediana. Os tempos são diagnósticos de uma execução em máquinas compartilhadas.

| Máquina | Controle | 0.17 | 0.18 | Variação |
|---|---:|---:|---:|---:|
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802748) | `filtro_ruido` | 155 | 172,5 | +11,29% |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802748) | `plano_q16` | 5.025,5 | 5.680 | +13,02% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802535) | `busca_distintas` | 162 | 178,5 | +10,19% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802535) | `filtro_distintas` | 98 | 108,5 | +10,71% |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52364856720/job/161965802535) | `filtro_ruido` | 98,5 | 108,5 | +10,15% |

### Repetições em Linux x64

Repetimos a comparação completa duas vezes após a primeira medição local. A primeira e a última séries usaram afinidade na CPU lógica 1. A intermediária usou o conjunto de CPUs disponível. A tabela compara o tempo da política protegida com o plano fixo na própria 0.18.

| Perfil | Inicial | Réplica livre | Réplica CPU 1 |
|---|---:|---:|---:|
| Retorno | −61,95% | −73,75% | −74,75% |
| Volta parcial | −67,85% | −65,74% | −73,23% |
| Sem acertos | +26,36% | +24,77% | +34,20% |
| Quatro regiões | −49,06% | −43,21% | −46,27% |
| Cinco regiões | −29,70% | −21,70% | −28,52% |
| Uma coordenada interior | −52,52% | −43,02% | −43,00% |
| Alternância | −49,74% | −42,82% | −48,92% |

Nos 35 controles entre versões houve 16, 11 e 5 aumentos acima de 10%, respectivamente. Nenhum controle ultrapassou esse limiar nas três séries. O lote 16 da volta parcial passou de +65,78% na primeira série para +1,23% e −23,37% nas repetições. O filtro com ruído merece mais atenção. Subiu 24,10%, 8,99% e 11,96% localmente e ultrapassou o limiar em dois dos quatro sistemas da CI. A comparação do mesmo subconjunto de código da 0.17 recompilado com ambos os compiladores, em oito processos de cada versão, marcou +5,68% nesse filtro. A variação entre sessões impede atribuir uma causa única.

### Repetições da integração

As duas verificações seguintes da mesma bancada ocorreram no [envio da revisão](https://github.com/Samuklvm/Axia/actions/runs/52365850902) e no [PR](https://github.com/Samuklvm/Axia/actions/runs/52365867159). Os cinco alertas anteriores ficaram abaixo de 10% em ambas. O filtro com ruído em Linux x64 marcou +7,26% e +6,91%. Surgiram outros dois alertas no PR em Windows x64. O preparo com linhas distintas subiu 15,66% e o lote 16 do retorno subiu 11,14%. Na outra repetição esses controles marcaram 0,00% e −2,39%. Nenhum dos 140 pares de controle e plataforma passou de +10% em duas das três execuções. A variação abaixo desse limiar ainda pode ter impacto dependendo do uso.

## Faltas em quatro vagas

| Padrão de acesso | LRU | Política de retorno com proteção | Ótimo com acesso ao futuro |
|---|---:|---:|---:|
| 00123401 | 7 | 6 | 5 |
| 00123404 | 6 | 7 | 5 |
| Ciclo 01234, 24 pedidos | 24 | 10 | 9 |
| Ciclo 01234, 1.536 pedidos | 1.536 | 388 | 387 |
| 01234 seguido de 0 e 4 alternados, 1.536 pedidos | 6 | 7 | 5 |

Quando o quinto símbolo entra após 00123, as duas políticas descartam o 0. No pedido seguinte pelo 0, LRU descarta o 1. A variante descarta o 4. O último pedido decide qual delas ganha. Em 3.845 padrões de oito pedidos com até cinco chaves, a variante final reduziu as faltas em 21, aumentou em 22 e empatou em 3.802. Cada política igualou o ótimo em 3.629 padrões. Cada padrão de igualdade conta uma vez, sem ponderação por frequência de produção.

## Como a alternância mudou o algoritmo

O piloto sem proteção ganhou em 21 sequências, perdeu em 21 e empatou em 3.803. Mas, depois de 01234, alternar 0 e 4 fazia a variante expulsar exatamente a chave que voltaria em seguida. O piloto fez 1.536 buscas em 1.536 pedidos. A revisão passou a exigir quatro chaves distintas desde o último desvio de LRU, contando o pedido que provocou aquele desvio. No mesmo teste, o total caiu para sete, uma busca acima de LRU. No rodízio de cinco, o total continuou em 388. A projeção preservou os IDs nas duas versões.

## Um limite para as faltas da regra protegida

Considere quatro vagas, cache inicialmente vazio, pedidos unitários, inserção apenas da chave solicitada na falta e nenhuma antecipação. Em qualquer trecho com até quatro chaves distintas ocorre no máximo um desvio da regra LRU. De fato, depois de um desvio, as quatro primeiras chaves distintas desde aquele pedido passam a ocupar as quatro vagas, pois só há LRU nesse intervalo. Para desviar de novo é preciso uma falta que peça uma quinta chave.

Em um trecho assim, LRU conserva as chaves já pedidas no trecho enquanto houver alguma entrada anterior ao trecho que ainda não foi consultada. O único desvio possível pode retirar uma dessas chaves já pedidas. Ao voltar, ela causa no máximo uma falta adicional. Até o fim do trecho, as chaves pedidas voltam a ter prioridade sobre as externas pela recência. Portanto o custo é de até cinco faltas por trecho.

Divida a sequência nos intervalos que começam em cada falta do ótimo com conhecimento do futuro e terminam antes da falta seguinte. Cada intervalo contém no máximo as quatro chaves que ficaram no cache do ótimo. Logo a estratégia protegida tem no máximo cinco vezes o número ótimo de faltas neste modelo. Esse argumento limita as faltas. O tempo também depende do preparo do índice e da classificação de cada pergunta.

## Por que o fator cinco é exato

Há uma família com seis chaves em que a política protegida perde todos os pedidos. Comece pedindo 0, 1, 2 e 3. Denote a fila do mais antigo para o mais recente por **[0, b, c, d]**. Sobram as chaves x e w. Inicialmente x = 4 e w = 5. Depois da primeira rodada, w será sempre a última chave expulsa. A proteção já permite um desvio ao começar cada rodada.

| Pedido | Sai | Fila após o pedido | Motivo |
|---|---|---|---|
| x | 0 | b, c, d, x | x é diferente de w |
| 0 | x | b, c, d, 0 | A chave expulsa voltou e o desvio é permitido |
| x | b | c, d, 0, x | Proteção ativa |
| b | c | d, 0, x, b | Proteção ativa |
| c | d | 0, x, b, c | Proteção ativa até completar quatro chaves distintas |

Para repetir, substitua simultaneamente (b, c, d, x, w) por (x, b, c, w, d). A fila e a proteção voltam às condições iniciais com os nomes trocados. Assim, em r rodadas depois dos quatro pedidos iniciais, a política faz **4 + 5r** buscas.

Uma política com conhecimento do futuro expulsa d ao carregar x e atende os outros quatro pedidos sem falta. Ela encerra a rodada com o conjunto necessário para repetir. Isso dá **4 + r** faltas. Para ver que esse custo é mínimo, separe os cinco primeiros pedidos, todos distintos. Depois agrupe os quatro últimos pedidos de cada rodada com o primeiro da seguinte. Cada grupo contém cinco chaves distintas (0, x, b, c, w) e força ao menos uma falta em quatro vagas. Os grupos são disjuntos. Os quatro pedidos restantes no fim não reduzem o total.

Logo a razão de faltas é (4 + 5r)/(4 + r), que tende a 5. Nenhum fator menor, mesmo com uma constante aditiva fixa, vale para essa política em todas as entradas. A conclusão fica restrita à política de retorno da versão 0.18 e ao modelo de quatro vagas sem antecipação. Outras políticas podem se sair melhor.

| Rodadas | Pedidos | LRU | Retorno protegido | Ótimo |
|---:|---:|---:|---:|---:|
| 1 | 9 | 8 | 9 | 5 |
| 32 | 164 | 132 | 164 | 36 |
| 1.024 | 5.124 | 4.100 | 5.124 | 1.028 |

O [teste em Axia](src/limite.ax) verificou todas as respostas e os custos acumulados das duas políticas após cada lote. O [verificador independente](src/paginacao.py) calculou o ótimo nos onze pontos de controle. O caso com seis chaves explica por que o modo permanece opcional mesmo com a vantagem no rodízio de cinco.

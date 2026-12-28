# EXP-097 · O custo de escolher como buscar

**O plano escolheu o filtro na carga Q16, os blocos consecutivos na agrupada e as colunas na intercalada.** Nos dois ambientes x64 testados, a redução superou os 10% previstos para Q16 e grupos separados, já contando o preparo. Quando a distribuição mudou ou os códigos perderam utilidade, a seleção ficou ligeiramente mais cara que o padrão.

## Como ler os tempos

A [bancada em Axia](../../axia/matematica/bancada_plano.ax) separa consultas de calibração e avaliação. Em Q16, o plano recebe os vetores de consulta 64 a 127 e é avaliado nos de 0 a 63. Em grupos, os deslocamentos de treinamento e avaliação são distintos. A base é a mesma para os dois métodos. A medição inclui o preparo do plano e exclui a construção do índice comum.

Depois do aquecimento, seis rodadas alternam a ordem dos métodos e preparam um plano novo a cada vez. Para um horizonte H, a projeção por rodada soma o tempo de preparo a H vezes o tempo de um lote. Uma sétima rodada prepara outro plano e executa o ciclo real. Ela alterna a ordem dos métodos e soma os tempos de todas as chamadas, com o preparo pago uma única vez. O mesmo lote de avaliação é repetido. A tabela de respostas é limpa em cada chamada. A conferência de cada ID fica fora dos cronômetros.

## Três comparações locais no Linux x64

Uma thread por processo, CPU lógica 2. Cada comparação alterna quatro processos da 0.14 com quatro da 0.15 na ordem A B B A B A A B. Na 0.15 são 72 projeções e 12 ciclos reais por caso. As razões dividem as medianas e comparam a busca padrão e o plano dentro da mesma versão. Todos os tempos estão em µs. Cada lote pede dez vizinhos para 64 consultas.

| Caso | H | Preparo | Fator projetado | Ciclo padrão | Ciclo com preparo | Fator real |
|---|---:|---:|---:|---:|---:|---:|
| Q16 | 32 | 251,5 | 1,899× | 4.508,5 | 2.290 | 1,969× |
| Agrupada | 32 | 383 | 7,996× | 18.081 | 2.183,5 | 8,281× |
| Intercalada | 32 | 336 | 5,738× | 13.609 | 2.381 | 5,716× |
| Curta | 1 | 1 | 0,978× | 128 | 128,5 | 0,996× |
| Repetida | 32 | 3 | 0,990× | 184 | 188 | 0,979× |
| Códigos colapsados | 32 | 159,5 | 0,970× | 7.491,5 | 7.578,5 | 0,989× |
| Distribuição alterada | 32 | 400 | 0,975× | 22.668 | 22.977 | 0,987× |

O preparo consumiu 18.216 bytes na base Q16, 3.304 nas duas bases de grupos, 120 na curta, 632 na repetida e 17.896 no colapso. A alternativa rejeitada no colapso ainda teve custo. O caso curto evitou preparar as alternativas. A diferença de 0,5 µs entre medianas é pequena frente à resolução do relógio.

## Quatro ambientes de integração

Na [execução 52197660458](https://github.com/Samuklvm/Axia/actions/runs/52197660458), cada linha agrega quatro processos da 0.15 por máquina. Os fatores de ciclo incluem o preparo. Os tempos da terceira e da quarta colunas estão em µs para 32 lotes Q16.

| Ambiente | Q16 projetado | Q16 padrão | Q16 com plano | Q16 real | Agrupada real | Intercalada real |
|---|---:|---:|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52197660458/job/161411840465) | 1,596× | 8.246 | 4.898 | 1,684× | 6,411× | 5,043× |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52197660458/job/161411840506) | 1,568× | 6.262 | 4.046 | 1,548× | 6,056× | 4,569× |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52197660458/job/161411840453) | 1,220× | 5.186,5 | 4.182,5 | 1,240× | 4,111× | 2,408× |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52197660458/job/161411840534) | 1,212× | 5.131,5 | 4.189 | 1,225× | 4,166× | 2,228× |

No Windows x64, os fatores reais da curta, repetida, colapso e mudança foram 1,032×, 0,993×, 0,987× e 0,981×. Esses resultados dependem do computador, da amostra e de quantos lotes reaproveitam o plano.

## Mudança de distribuição e limites

O [teste cruzado](src/troca.ax) preserva um índice de 2.048 vetores e compara dois planos com o mesmo k e horizonte. No ensaio local, a amostra próxima escolheu blocos e a distante preservou o padrão. Ao receber consultas distantes, o primeiro plano voltou ao padrão por 61 buscas depois de três sem cortes. Ao receber novas consultas próximas, voltou a usar blocos sem recuos. A ordem dos vizinhos coincidiu nas 1.920 posições de cada plano. O tempo pode alterar a escolha em outras execuções.

Na bancada, o ciclo de mudança redirecionou 1.952 das 2.048 buscas quando os blocos foram escolhidos. O mecanismo limita as tentativas improdutivas dentro do lote. A primeira sondagem, a calibração e o início de cada lote ainda têm custo. Uma distribuição nova e duradoura requer preparar outro plano. O sistema não aprende entre processos.

Nos 16 controles históricos do comparador, a maior alta nas medianas locais agregadas foi 1,53% no lote de 64 consultas. As grades 64 × 1 e 64 × 48 mantiveram 26 e 28 µs. O preparo do índice antigo variou muito entre processos nas duas versões. Os resultados não garantem ausência de regressões em outros conjuntos. Ainda faltam sequências com lotes diferentes a cada chamada e testes com dimensões além de 32.

[Regra de seleção e reprodução](README.md) · [Critérios e piloto](hipotese.md)

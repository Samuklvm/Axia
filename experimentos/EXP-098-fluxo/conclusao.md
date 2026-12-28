# EXP-098 · Quando reaprender compensou

[Método e reprodução](README.md) · [Hipótese](hipotese.md) · [Execução nas quatro plataformas](https://github.com/Samuklvm/Axia/actions/runs/52291581238)

A mudança que mais compensou foi sair de um histórico repetitivo para consultas próximas de grupos bem definidos. A Axia passou da busca padrão para blocos após dois lotes. O retorno a um perfil conhecido teve outro resultado. Mesmo lembrando a escolha anterior, o fluxo pagou o custo de confirmá-la e perdeu para o plano fixo nas quatro máquinas de integração.

O alvo de reduzir o tempo de Q16 e da base agrupada em pelo menos 10% foi atingido nas duas máquinas x64 desta execução. Em Windows ARM64 a Q16 ficou 13,6% mais lenta. A direção do resultado depende da carga e da máquina.

## Integração em Windows e Linux

Cada fator divide a mediana do ciclo fixo pela mediana do ciclo adaptativo. Valores acima de 1 favorecem o fluxo. Cada máquina executou quatro processos da 0.16, com 24 lotes diferentes por caso em cada processo. O tempo inclui o preparo dos planos e toda a adaptação. A comparação entre os métodos usa o mesmo binário. Os controles históricos comparam também as versões 0.15 e 0.16.

| Ambiente | Q16 | Agrupada | Intercalada | Retorno | Pulso | Alternada | Engano |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52291581238/job/161716182382) | 1,341× | 3,584× | 2,607× | 0,963× | 1,013× | 0,981× | 0,927× |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52291581238/job/161716182336) | 1,342× | 3,932× | 2,986× | 0,952× | 1,002× | 0,995× | 0,945× |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52291581238/job/161716182488) | 0,880× | 2,961× | 2,083× | 0,938× | 0,999× | 0,991× | 0,939× |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52291581238/job/161716182437) | 1,075× | 2,947× | 1,927× | 0,944× | 0,993× | 0,990× | 0,938× |

Em Q16, o ciclo caiu de 6.553 para 4.885,5 µs no Windows x64 e de 4.982,5 para 3.714 µs no Linux x64. No Windows ARM64, subiu de 3.506,5 para 3.984,5 µs. Dois dos quatro processos terminaram no filtro e dois no padrão. A mediana de três comparações por ciclo mostra que o reteste não foi gratuito. No Linux ARM64, caiu de 4.160,5 para 3.870 µs.

## Três sessões locais em Linux x64

Cada sessão intercalou oito processos com afinidade para a CPU lógica 2. A tabela agrega os 12 processos da 0.16. Cada coluna de tempo é a mediana das somas por ciclo, em µs. A última coluna compara os dois tempos dentro de cada processo. Variações de carga da máquina podem deslocar as medianas.

| Caso | Índice | Fixo | Fluxo | Fixo / fluxo | Vitórias do fluxo |
|---|---:|---:|---:|---:|---:|
| Q16 | 5.836,5 | 5.786,5 | 4.334 | 1,335× | 12/12 |
| Agrupada | 17.002,5 | 16.732 | 4.448,5 | 3,761× | 12/12 |
| Intercalada | 13.794,5 | 12.999,5 | 4.292 | 3,029× | 12/12 |
| Retorno | 18.675 | 8.569 | 8.863 | 0,967× | 1/12 |
| Pulso | 20.099,5 | 3.783 | 3.972 | 0,952× | 5/12 |
| Alternada | 19.754,5 | 20.562 | 19.773 | 1,040× | 7/12 |
| Engano | 19.077,5 | 8.746 | 9.441 | 0,926× | 2/12 |

O fluxo pediu 17.632 bytes adicionais na Q16, 2.720 nas bases agrupada e intercalada e na alternada, e 656 ao reutilizar o diretório do plano nos três demais cenários. A medição do perfil fica fora do tempo de busca. A bancada confere 107.520 IDs por método. Em outro teste, os 754.320 IDs dos 255 fluxos coincidiram com a ordenação externa.

### O que acontece durante uma mudança

Na sequência de retorno com blocos ativos, os lotes 7 e 8 tiveram 61 buscas redirecionadas cada. O lote 9 começou no padrão. No lote 15, a primeira consulta voltou a eliminar 2.016 das 2.048 linhas. O fluxo pôde usar blocos de forma provisória nos lotes 15 e 16. A comparação no fim do lote 16 confirmou os blocos para o 17. O plano original seguiu intacto.

No cenário de engano, a primeira consulta do lote 11 também eliminou 2.016 linhas. As três seguintes não eliminaram nenhuma. As 60 restantes passaram ao padrão. O fluxo manteve a lembrança para o retorno real. O pulso isolado manteve o modo ativo. A alternância não chegou a dois votos seguidos.

## Controles e ressalvas

Uma versão preliminar passou de 27 para 31 µs no controle de grade 64 × 1. Alinhar os laços de seleção e bordas não resolveu. O gerador x64 agora executa quatro pares de diferenças por volta, em ordem decrescente, com cauda explícita. Na nova série a mediana passou de 28 para 29 µs frente à 0.15. Na integração, passou de 36 para 34 µs no Linux x64 e de 48 para 49 µs no Windows x64. Os dois controles ARM64 ficaram iguais. A alteração não demonstra ganho universal nas grades.

Houve dispersão importante nos controles locais. As medianas agregadas aumentaram 44,25% e 160% nos preparos do exemplo e das linhas distintas. Os demais aumentos acima de 10% foram nos blocos agrupados (+17,16%) e nos ciclos antigos Q16 (+14,82%), intercalado (+17,71%) e de colapso (+10,28%). Nenhum desses seis aumentos superou 10% em todas as três sessões. As duas primeiras sessões coincidiram em parte com outras tarefas de validação. Não isolamos a causa.

A [prova isolada de preparo](../EXP-094-poda/src/preparo.py) foi repetida com os compiladores 0.15 e 0.16 em três novas sessões de oito processos. No exemplo, a variação foi −1,01%, +0,81% e −3,77%. Na base distinta foi −0,68%, +0,42% e −5,95%. Os preparos na integração variaram de −4,88% a +2,44%. Na execução vinculada, apenas o Windows ARM64 teve controles acima do alerta de 10%, na busca de exemplo (+12,16%), no filtro com vários extremos (+14,29%) e no plano em colapso (+22,01%). O alerta indica onde repetir as medições. Os testes de correção são obrigatórios independentemente do tempo.

A próxima questão é estimar quanto da comparação ainda vale pagar quando o perfil já é conhecido. Também falta detectar uma estratégia que continua descartando candidatos mas passa a gastar mais tempo que o padrão. Os testes atuais usam distribuições sintéticas e critérios de relevância fixos.

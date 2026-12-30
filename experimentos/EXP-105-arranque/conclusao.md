# EXP-105 · Menos buscas no primeiro lote

O seletor passou de 68 para **4 buscas completas** no perfil de reuso contínuo, economia de 94,12%. O tempo total nesse perfil caiu entre **35,46% e 43,22%** nos quatro sistemas. A [hipótese de 50%](hipotese.md) passou para contagem de buscas e falhou para tempo nos dois sistemas x64. Mesmo com apenas quatro buscas, ainda é preciso preparar o plano, projetar as consultas e comparar as chaves.

## Controle funcional no Windows x64

Mesmos dados em ambas as versões, com o plano padrão sem calibração. O [controle](../../axia/matematica/controle_selecao.ax) verificou a ordem de todos os IDs contra a busca no índice e registrou a via de cada lote. A soma ponderada serve de controle adicional. Zero na trilha indica o plano e um indica as assinaturas.

| Perfil | Buscas na 0.22 | Buscas na 0.23 |
|---|---:|---:|
| Quatro assinaturas em lotes de 64 | 68 | 4 |
| Reuso só no primeiro lote | 1.024 | 964 |
| Reuso a partir do segundo lote | 132 | 68 |
| Reuso interrompido e retomado | 452 | 324 |
| Quatro assinaturas em chamadas individuais | 19 | 19 |
| Inéditas, livres, duas testemunhas e colisão, cada perfil | 1.024 | 1.024 |

Cada versão conferiu 92.160 IDs em 1.152 lotes. Um [segundo teste](src/diferencial.py) usou inteiros Python nas distâncias e verificou 1.160 projeções, 60 perfis e 100.700 IDs em dez bases, incluindo empates e extremos de i32. Não houve divergência. Os ensaios medem casos finitos.

[0.22](resultados/run_01/core-022.txt) · [0.23](resultados/run_01/core-023.txt) · [Referência externa 0.22](resultados/run_01/oraculo-022.txt) · [Referência externa 0.23](resultados/run_01/oraculo-023.txt) · [Metadados](resultados/run_01/metadados.json)

## Comparação de tempo no GitHub

A [execução de referência](https://github.com/Samuklvm/Axia/actions/runs/52675465400) alternou oito processos por máquina. Em cada versão, a bancada conferiu a ordem dos IDs com a busca escalar. Os tempos em µs são medianas de quatro processos em cada versão, com o preparo do plano e do seletor. O índice comum já estava pronto. A variação é 100 × (0.23 / 0.22 − 1). A comparação é sempre entre versões da mesma via.

| Plataforma | Pares 64 · 0.22 | Pares 64 · 0.23 | Δ pares 64 | Δ individuais | Δ reuso só no início | Aumentos > 5% |
|---|---:|---:|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52675465400/job/163016595651) | 1.565 | 922,5 | −41,05% | −32,15% | +2,94% | 4/97 |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52675465400/job/163016595638) | 1.193 | 770 | −35,46% | −23,51% | +2,46% | 1/97 |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52675465400/job/163016595731) | 2.428,5 | 1.379 | −43,22% | −38,53% | −2,46% | 1/97 |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52675465400/job/163016596130) | 2.446,5 | 1.408,5 | −42,43% | −34,47% | +9,81% | 13/97 |

Os [388 controles](resultados/run_02/controles.csv) incluem todos os aumentos. O maior foi +11,24% no filtro com vários grupos no Windows ARM64. Em Linux ARM64, o próprio plano fixo do caso de reuso curto subiu 6,59%. Uma execução compartilhada não isola a causa. Os [metadados](resultados/run_02/metadados.json) identificam os relatórios originais.

## Limites

No [contraexemplo de 96 consultas](../../axia/testes/arranque.ax), a primeira e a última janela passam na sondagem, mas os 80 valores intermediários são inéditos. O seletor executa 82 buscas e recua por três lotes. Uma assinatura completa continua obrigatória para devolver IDs. A [certificação de pares](pares.md) pode percorrer quase toda a matriz antes de recuar para a construção geral. A memória extra do seletor para k = 10 permanece em 2.048 bytes. O teste não mede energia nem comportamento da cache física.

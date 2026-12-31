# EXP-108 · Preparação do filtro L1

A meta de reduzir pelo menos 25% do tempo de preparo em três dos cinco perfis x64 foi atingida no Linux e falhou no Windows, onde apenas um perfil alcançou a marca. A segunda meta, reduzir o tempo do seletor isolado em 50% nas duas máquinas x64 frente à 0.22, também falhou. Os ganhos foram de 37,42% e 40,71%. A queda de 50,41% no Windows ARM64 é um resultado isolado. As três rodadas permanecem disponíveis para comparação.

## Preparo frente à 0.23 na terceira rodada

| Plataforma | Q16 | Distintas | Ruído | Colisão | Vários |
|---|---:|---:|---:|---:|---:|
| linux-arm64 | -27,57% | -26,76% | -28,38% | -14,95% | -5,47% |
| linux-x64 | -29,66% | -26,19% | -30,46% | -18,42% | +0,00% |
| windows-arm64 | -25,90% | -21,47% | -24,52% | -9,59% | -1,17% |
| windows-x64 | -24,74% | -21,59% | -30,77% | -6,73% | -0,93% |

O [comparador](src/comparar.py) reúne as seis amostras da primeira tentativa de cada processo, quatro processos por versão em ABBABAAB. O [teste diferencial](src/referencia_filtro.py) conferiu 14 bases, 336 perfis, 2.077 cortes e 4.792 IDs por via. O teste do EXP-096 continuou cobrindo 17 bases, 648 perfis e 7.896 IDs.

## Seletor em lotes de 64

O controle isolado usa a 0.22 como referência. Inclui o preparo do plano e do seletor, com quatro processos por versão. A última coluna vem da bancada completa contra a 0.23, com aquecimento e referência diferentes. Os percentuais não devem ser somados.

| Plataforma | Seletor isolado | Plano fixo | Preparo do plano | Bancada frente à 0.23 |
|---|---:|---:|---:|---:|
| linux-arm64 | -49,97% | -9,05% | -24,90% | -11,51% |
| linux-x64 | -37,42% | +5,33% | -15,11% | -5,92% |
| windows-arm64 | -50,41% | -4,71% | -24,11% | -9,83% |
| windows-x64 | -40,71% | +3,51% | -8,46% | -5,10% |

## Outros controles

Na rodada 1, 4 dos 388 controles comuns subiram mais de 5%. O maior aumento foi de +19,36% em `plano_colapso` no windows-x64.

Na rodada 2, 26 dos 388 controles comuns subiram mais de 5%. O maior aumento foi de +13,40% em `sonda_pares_64_plano` no windows-x64.

Na rodada 3, 29 dos 388 controles comuns subiram mais de 5%. O maior aumento foi de +18,52% em `preparo_distintas` no windows-x64.

Esses controles são observações exploratórias. O conjunto inclui perfis sem relação direta com o preparo do filtro. A melhora de uma etapa não estabelece melhora do programa inteiro.

## Dados para conferência

* Rodada 1 · [medianas em µs](resultados/run_01/controles.csv) · [ambiente e revisões](resultados/run_01/metadados.json) · [execução e amostras no GitHub](https://github.com/Samuklvm/Axia/actions/runs/52758700601)
* Rodada 2 · [medianas em µs](resultados/run_02/controles.csv) · [ambiente e revisões](resultados/run_02/metadados.json) · [execução e amostras no GitHub](https://github.com/Samuklvm/Axia/actions/runs/52760077916)
* Rodada 3 · [medianas em µs](resultados/run_03/controles.csv) · [ambiente e revisões](resultados/run_03/metadados.json) · [execução e amostras no GitHub](https://github.com/Samuklvm/Axia/actions/runs/52894787964)

As tabelas mostram 100 × (mediana nova / mediana de referência − 1). Valores negativos indicam menos tempo. As rodadas usam máquinas hospedadas, com variação de carga e resolução de microssegundos. Diferenças pequenas, em especial quando o controle leva 1 ou 2 µs, exigem repetição. Não se comparou o tempo absoluto de máquinas diferentes.

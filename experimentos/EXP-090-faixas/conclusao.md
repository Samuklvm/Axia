# EXP-090 · Resultados das faixas horizontais

## Linux x64

No ambiente virtualizado, a mediana de quatro lotes de 1.024 faixas 64 × 1 caiu de **73 para 47 µs** com seleção automática, uma redução de **35,6%**. O modo automático da 0.8.1 superou a soma direta da mesma versão nas 40 rodadas. A mediana do plano X forçado caiu de 69 para 43 µs. Isso localiza a maior parte da diferença observada na aplicação do plano. A regra de seleção ficou intacta.

| Retângulo | Lotes | Direto 0.8.0 | Direto 0.8.1 | Auto 0.8.0 | Auto 0.8.1 | Vitórias do auto sobre o direto na 0.8.1 |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 1 | 16 | 112 | 108 | 132,5 | 107 | 21/40 |
| 64 × 1 | 4 | 80 | 79 | 73 | 47 | 40/40 |
| 1 × 48 | 4 | 724,5 | 686 | 85 | 83 | 40/40 |
| 64 × 48 | 1 | 575 | 517,5 | 33 | 29 | 40/40 |

Tempos em µs por conjunto de lotes. Cada mediana reúne as dez rodadas de quatro processos. As medianas por processo no automático horizontal ficaram entre 70,5 e 79,5 µs em A e entre 46 e 51 µs em B. As outras formas tomam caminhos diferentes. Houve variação mesmo no controle direto e, para pontos, a versão B quase empatou com ele. Os números dessas formas não demonstram uma aceleração causada pelo novo laço.

[320 registros brutos](resultados/run_01/grades.csv) · [Metadados](resultados/run_01/metadados.json)

## Windows x64

O mesmo [executor do GitHub](https://github.com/Samuklvm/Axia/actions/runs/52043651247/job/160918012205) executou A e B em ordem alternada. Na faixa horizontal, a mediana automática caiu de **114 para 66 µs**, uma redução de **42,1%**. A mediana do plano X forçado passou de 108 para 59 µs. O automático superou a soma direta em 2 de 40 rodadas na 0.8.0 e em **40 de 40** na 0.8.1. A vantagem sobre o direto na própria 0.8.1 foi de 1,70×.

| Retângulo | Lotes | Direto 0.8.0 | Direto 0.8.1 | Auto 0.8.0 | Auto 0.8.1 | Vitórias do auto sobre o direto na 0.8.1 |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 1 | 16 | 153 | 156 | 154 | 154,5 | 20/40 |
| 64 × 1 | 4 | 111 | 112 | 114 | 66 | 40/40 |
| 1 × 48 | 4 | 993 | 990,5 | 120 | 120 | 40/40 |
| 64 × 48 | 1 | 817 | 822 | 45 | 42 | 40/40 |

As medianas por processo para as faixas horizontais foram de 114 a 115,5 µs em A e de 65 a 67 µs em B. Os pontos demoraram 0,5 µs a mais na mediana automática, com variação entre processos maior que essa diferença. A faixa vertical permaneceu em 120 µs. Os resultados de um executor não preveem os tempos de outra máquina.

O ensaio foi coletado na [candidata](https://github.com/Samuklvm/Axia/commit/a2370ab8cbc62066eb18d12a75f0f24166021ba8) em uma etapa separada. Nessa execução inicial, os testes nativos tentaram criar dois programas com o mesmo nome, e o compilador recusou a sobrescrita. A CI passou a prefixar os nomes dos testes. Os binários A e B medidos permanecem identificados pelos mesmos hashes.

[320 registros brutos](resultados/run_02/grades.csv) · [Metadados](resultados/run_02/metadados.json)

## Controles e limites

Um piloto curto em Linux x64 mediu 78 µs de referência, 70 µs com o laço escrito em Axia e 53 µs com a emissão nativa. A primeira alternativa não atingiu a meta de 15%. Esses tempos exploratórios ficaram fora da comparação das bancadas completas. A avaliação final usa o mesmo fonte de grades nas duas versões.

A conferência local incluiu planos forçados e automáticos, entradas inválidas, reconstrução dos compiladores pela ponte Stage0, os controles de L1 e a paridade do subconjunto compartilhado. O ensaio não identifica a causa de toda variação entre a 0.7 e a 0.8.0. Não há leitura de temperatura ou energia.

[Critérios](hipotese.md) · [Reprodução](README.md)

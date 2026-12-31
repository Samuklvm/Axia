# EXP-107 · Ordenação completa por distância e ID

A meta de reduzir pelo menos 50% do tempo de consulta em 4.096 linhas permutadas foi atingida nos dois sistemas x64. A queda foi de 94,69% no Linux e 92,82% no Windows. A regressão em ordem crescente e quase ordenada ficou abaixo de 20% nesses casos. Nos dois ambientes ARM64, 256 linhas permutadas voltaram à mediana da referência. A mudança pode custar mais em outras entradas. O perfil em escada com 4.096 linhas ficou 14,47% mais lento no Windows x64.

## 4.096 linhas na terceira rodada

| Plataforma | Crescente | Inversa | Permutada | Empates | Quase ordenada | Escada |
|---|---:|---:|---:|---:|---:|---:|
| linux-arm64 | +0,00% | -98,56% | -83,65% | -88,23% | +2,78% | +4,35% |
| linux-x64 | +0,00% | -99,07% | -94,69% | -96,34% | +0,00% | -4,92% |
| windows-arm64 | +0,00% | -98,82% | -90,05% | -92,15% | +0,00% | -4,00% |
| windows-x64 | +2,44% | -98,94% | -92,82% | -94,85% | -12,77% | +14,47% |

## Como a escolha mudou

Na primeira rodada, distribuir os bytes de todas as listas quase ordenadas fez o tempo de 4.096 linhas passar de 25 para 210,5 µs no Windows x64 e de 17,5 para 395 µs no Linux ARM64. A segunda rodada usou nove distâncias para detectar uma entrada favorável à inserção SIMD em i27. A regressão no Windows x64 caiu para 2,44%. As listas curtas permutadas em ARM64 ainda levaram o dobro do tempo ou mais. A terceira rodada preservou o SIMD em i27 com menos de 768 linhas em ARM64. Isso abriu mão do atalho para listas curtas em ordem inversa nessa arquitetura.

## 256 linhas na terceira rodada

| Plataforma | Crescente | Inversa | Permutada | Empates | Quase ordenada | Escada |
|---|---:|---:|---:|---:|---:|---:|
| linux-arm64 | +33,33% | +2,38% | +0,00% | +0,00% | -33,33% | +0,00% |
| linux-x64 | +50,00% | -82,86% | -36,36% | -33,33% | +50,00% | +0,00% |
| windows-arm64 | +0,00% | +0,00% | +0,00% | +0,00% | +0,00% | +0,00% |
| windows-x64 | +25,00% | -77,50% | +13,64% | +28,57% | +0,00% | +60,00% |

## Transição na terceira rodada

| Plataforma | Permutada 512 | Permutada 768 | Empates 512 | Empates 768 |
|---|---:|---:|---:|---:|
| linux-arm64 | +0,00% | -34,74% | +0,00% | -34,04% |
| linux-x64 | -65,79% | -78,44% | -67,57% | -80,37% |
| windows-arm64 | +0,00% | -58,33% | +0,00% | -52,11% |
| windows-x64 | -53,75% | -72,22% | -56,41% | -72,73% |

## Correção e limites

O [verificador independente](src/referencia.py) comparou 409.186 IDs em 25 bases para k igual a 7, n−1 e n. Outras 65.538 posições cobrem os dois lados de 16.384 linhas em ordem crescente e inversa. A referência compara pares (distância, ID) com inteiros Python. Os dois planos, o índice restaurado, as chamadas repetidas e o perfil de poda entram nas verificações.

A [implementação](../../axia/rt/indice_l1.ax) guarda a distância em até 37 bits e o ID em 24 bits, dos quais no máximo 20 são necessários. A distribuição estável percorre até cinco bytes da distância, começando com os IDs crescentes. A consulta reutiliza as tabelas do índice e os dois vetores da busca. Consultas ao mesmo índice continuam sequenciais. A amostra pode ser enganada pela escada. Se escolher inserção, todas as inversões ainda precisam ser resolvidas. Acima de 16.384 linhas a ordem completa usa o caminho por bytes. Não há conclusão sobre o limite inferior dos algoritmos baseados em comparações.

O [ensaio](src/medir.ax) exclui preparação e validação do intervalo. A cada processo descarta a primeira consulta e calcula a mediana de três. A mediana final usa quatro processos por versão, alternados em ABBABAAB. A referência é a 0.23.

## Dados para conferência

* Rodada 1 · [medianas em µs](resultados/run_01/controles.csv) · [ambiente e revisões](resultados/run_01/metadados.json) · [execução e amostras no GitHub](https://github.com/Samuklvm/Axia/actions/runs/52758700601)
* Rodada 2 · [medianas em µs](resultados/run_02/controles.csv) · [ambiente e revisões](resultados/run_02/metadados.json) · [execução e amostras no GitHub](https://github.com/Samuklvm/Axia/actions/runs/52760077916)
* Rodada 3 · [medianas em µs](resultados/run_03/controles.csv) · [ambiente e revisões](resultados/run_03/metadados.json) · [execução e amostras no GitHub](https://github.com/Samuklvm/Axia/actions/runs/52894787964)

As tabelas mostram 100 × (mediana nova / mediana de referência − 1). Valores negativos indicam menos tempo. As rodadas usam máquinas hospedadas, com variação de carga e resolução de microssegundos. Diferenças pequenas, em especial quando o controle leva 1 ou 2 µs, exigem repetição. Não se comparou o tempo absoluto de máquinas diferentes.

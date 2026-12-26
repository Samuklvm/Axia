# EXP-087 · Resultados locais em Linux x64

Na grade de 128 × 96, os 1.024 blocos de 64 × 48 levaram **3.529 µs pelo caminho direto e 92 µs pela seleção automática**. A razão de 38,36× superou a meta de 2× da [hipótese](hipotese.md). Para pontos isolados, os dois tempos ficaram a meio microssegundo um do outro. Os resultados se aplicam a esta carga em uma máquina virtual, com uma thread.

## Medianas de dez rodadas em microssegundos

| Região | Lotes por rodada | Direto | X | Y | XY | Automático | Direto / automático |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 × 1 | 16 | 96,5 | 765,5 | 802,5 | 1.393 | 97 | 0,995× |
| 64 × 1 | 4 | 329 | 192 | 770,5 | 352 | 215 | 1,53× |
| 1 × 48 | 4 | 751 | 971 | 205,5 | 349 | 226 | 3,32× |
| 64 × 48 | 1 | 3.529 | 247,5 | 186,5 | 88,5 | 92 | 38,36× |

Cada lote contém 1.024 operações. Compare métodos dentro da mesma linha, pois a quantidade de lotes muda entre linhas. Os dados começam em 1 até 12.288. Os cinco métodos acumulam as mesmas operações a cada rodada. A validação, a escolha automática quando usada, as transformações e a reconstrução entram no tempo. A preparação das entradas, o cálculo da referência independente, a verificação das células e a gravação do relatório ficam de fora.

## Escritas previstas por lote

| Região | Direto | X | Y | XY | Escolha |
|---|---:|---:|---:|---:|---|
| 1 × 1 | 964 | 26.304 | 26.237 | 52.522 | Direto |
| 64 × 1 | 61.696 | 26.297 | 147.008 | 52.508 | X |
| 1 × 48 | 46.272 | 116.544 | 26.229 | 52.506 | Y |
| 64 × 48 | 2.961.408 | 116.208 | 146.496 | 52.492 | XY |

O gerador inclui 60 incrementos nulos por lote. Nos blocos, o plano XY faz até quatro escritas por operação útil e ainda precisa percorrer a grade para converter e reconstruir. O método mede o custo de entregar todos os valores finais. Uma consulta intermediária que precise da grade atual exigiria fechar o lote.

## O que o piloto mudou

O [piloto](resultados/run_01/grades.csv) mediu 178,5 µs para pontos no plano direto e 237 µs no automático. Calcular os quatro custos adicionou trabalho sem possibilidade de reduzir o número de escritas. A [segunda execução](resultados/run_02/grades.csv) já usa o caminho de pontos identificado na validação em ambos os modos. Para as outras formas, a seleção ainda tem custo. Quem conhece o lote pode medir os planos fixos com `retangulos_via_em`.

As verificações de cada execução cobriram 2.703.360 valores sem divergência. Os 512 lotes mistos exerceram todos os planos e coincidiram com a contagem independente. Na comparação de compatibilidade, os compiladores 0.5 e 0.6 produziram bytes iguais para os mesmos 42 programas anteriores em cada um dos quatro destinos. As funções novas pertencem ao Core autônomo.

Os tempos variam com o processador, a carga, as dimensões e as regiões. Não foram medidos energia, tráfego físico de memória, desempenho de um jogo ou do Mako. Em uma carga real com leituras intercaladas, o próximo teste é variar quantas atualizações se acumulam antes de cada leitura.

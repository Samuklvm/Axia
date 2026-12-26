# Medições do Axia Core 0.1.0

Linux x86-64 em VM com AMD EPYC 9V45, afinidade na CPU lógica 0. As medições comparam duas formas de compilar o **mesmo código Axia**. A referência usa o Stage2 da árvore v0.7.5 para gerar C e o GCC 14.2.0 com `-O3` para gerar um executável. O Core emite x86-64 diretamente.

## Execução

Cada tempo inclui o início do processo e a captura da saída padrão. As saídas foram iguais nas 31 rodadas de cada par. A razão é a mediana anterior dividida pela mediana do Core, calculada antes do arredondamento.

| Programa | Trabalho | Anterior em ms | Core em ms | Razão | Saída conferida |
|---|---|---:|---:|---:|---|
| [carga.ax](exemplos/carga.ax) | 2 milhões de passos com resto inteiro | 31,657 | 7,471 | 4,24× | 377848 |
| [sequencia.ax](exemplos/sequencia.ax) | Fibonacci recursivo de 32 | 174,646 | 9,723 | 17,96× | 2178309 |
| [listas.ax](exemplos/listas.ax) | Inserir e somar 300 mil inteiros | 17,625 | 3,328 | 5,30× | 44999850000 |
| [texto.ax](exemplos/texto.ax) | Substituir 65.536 ocorrências em 819.200 bytes | 2,588 | 2,104 | 1,23× | 884736 e o prefixo esperado |

A VM pode introduzir variação. O intervalo entre o primeiro e o terceiro quartil no teste de texto foi de 2,411 a 3,477 ms na referência e de 2,044 a 2,307 ms no Core. Esses resultados descrevem programas pequenos de console em uma máquina. Eles não estimam ganhos no Mako, em modelos de IA, em GPUs ou no Windows.

## Compilação

Para produzir o executável de `carga.ax`, a mediana de 11 rodadas foi de **179,905 ms** na referência e **1,405 ms** no Core. Essa medição inclui a abertura dos compiladores, a emissão e a remoção dos arquivos de saída. O caminho anterior inclui a segunda invocação do GCC. A diferença mede o custo do processo completo de compilação.

O Core recompilou seu próprio código em **10,457 ms** de mediana em 31 execuções. Os 31 executáveis foram idênticos à semente. O teste de recompilação exclui a comparação e a remoção da saída do intervalo medido.

## Protocolo

Foram usados três aquecimentos por caso e um relógio monotônico de alta resolução. As medições seguintes alternaram qual versão rodava primeiro. Os programas e o Core foram executados com `PATH` vazio. Os [tempos de cada amostra](medidas.csv) estão em milissegundos, na ordem de coleta de cada teste. Na linha de autocompilação só há tempo do Core.

Para repetir a comparação no repositório completo com o Stage2 já construído, use uma pasta de saída nova e troque o nome do exemplo a cada série. As ferramentas de compatibilidade abaixo são necessárias apenas para obter a referência histórica.

```sh
set -e
dir=$(mktemp -d)
fonte=axia/exemplos/carga.ax
axia_native/build/axia_stage2 compile "$fonte" -o "$dir/antes.c"
gcc -O3 -Iaxia_native/runtime "$dir/antes.c" -o "$dir/antes" -lm
env -i PATH= axia/bin/linux-x64/axia build "$fonte" -o "$dir/agora"
env -i PATH= "$dir/antes" > "$dir/saida1"
env -i PATH= "$dir/agora" > "$dir/saida2"
cmp "$dir/saida1" "$dir/saida2"
```

## O que mudou

- Inteiros e valores reais usam diretamente palavras de 64 bits. Os parâmetros imutáveis são lidos na pilha do chamador.
- Operações com constantes usam instruções imediatas quando a precedência permite. Uma faixa no laço `para` não materializa uma lista inteira.
- O emissor compartilha literais iguais e inclui apenas as rotinas de execução alcançadas.
- A substituição de texto evita concatenações sucessivas e reserva o resultado uma vez. A busca de padrões curtos usa leituras de 32 bits limitadas ao texto.

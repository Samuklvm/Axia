# EXP-115 · Origem compacta dos tokens

A hipótese é preservar os caminhos e as linhas de cada token com um único inteiro por token e um ponteiro por leitura de arquivo. A versão 0.25 guarda um inteiro e um ponteiro por token, mesmo quando milhares de tokens pertencem ao mesmo arquivo.

Sejam `T` o total de tokens, incluindo o marcador de fim de arquivo, e `F` o número de chamadas a `lex`. Os dois totais incluem a biblioteca embutida. A previsão é reduzir a carga lógica da origem de `16T` para `8(T + F)` bytes. Isso poupa `8(T − F)` bytes para uma mesma entrada. O cálculo abrange os elementos usados nas duas colunas de origem. Os textos, os cabeçalhos, a capacidade ociosa, as demais tabelas e a memória residente do processo ficam fora da conta.

## Critérios

Os critérios foram consolidados após o piloto Windows x64 e antes da replicação nativa nos demais destinos.

* Reconstruir o compilador em uma cópia temporária da árvore atual e exigir identidade byte a byte com o executável fornecido antes de inserir a sonda.
* Observar exatamente uma origem inteira por token e um caminho por leitura de arquivo. Para o programa de cinco fontes e a biblioteca embutida, exigir redução de pelo menos 49% na carga lógica. A fração prevista é `(T − F) / (2T)`, sempre inferior a 50% para `T > 0` e `F > 0`.
* Conferir as 92 origens do programa, incluindo a linha zero do marcador final da fonte principal, por uma enumeração independente em Python. O exemplo inclui um módulo vazio, caminhos aninhados, importações repetidas, uma marca UTF-8 no início e quebras de linha CRLF.
* Exigir que três chamadas de `embutir_ax` para arquivos de mesmo nome em três pastas diferentes produzam `raiz pacote subpasta`.
* Conferir exatamente oito diagnósticos e o limite de 256 módulos. Entre os casos estão uma linha 65.537, um literal multilinha, um índice de arquivo acima de 255 e a tentativa de importar o 257º módulo.

## Reprodução

Na raiz do repositório, execute o [verificador](src/verificar.py) com o compilador da árvore atual. O programa usa a biblioteca padrão do Python e precisa de um diretório temporário com permissão para executar os arquivos gerados.

```sh
python -B experimentos/EXP-115-origem/src/verificar.py CAMINHO_AXIA
```

Use `--core PASTA` para uma cópia dos fontes fora de `axia/`. A opção `--anterior AXIA_025` repete a execução e os diagnósticos com a referência. Acrescente `--comparar-binarios` para comparar as imagens do exemplo nos quatro destinos quando as rotinas usadas pelo programa mantiverem a mesma emissão.

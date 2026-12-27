# EXP-094 · Resultados da 0.12.0-dev

[Protocolo](README.md) · [Metas](hipotese.md) · [Primeira execução nativa](https://github.com/Samuklvm/Axia/actions/runs/52155497788) · [Revisão com prefixos em blocos](https://github.com/Samuklvm/Axia/actions/runs/52155889925)

Nos quatro executores nativos da revisão final, a mediana do lote de 64 consultas diferentes caiu de 54,34% a 70,44% em relação à 0.11. O tempo de busca individual preparada em 64 chamadas caiu de 22,46% a 68,02% nas duas bases. O tempo de preparo do índice ficou fora dessas medições. O custo de validar e copiar os resultados do lote está incluído.

## Trabalho evitado

| Base | Perguntas | k | Distâncias iniciadas | Cortes após 16 | Diferenças calculadas | Diferenças evitadas |
|---|---:|---:|---:|---:|---:|---:|
| Exemplo, por grupos | 64 | 10 | 24.576 | 4.290 | 717.792 | 68.640 (8,73%) |
| Linhas distintas | 64 | 10 | 32.768 | 5.799 | 955.792 | 92.784 (8,85%) |
| Todos os vizinhos | 1 | 512 | 512 | 0 | 16.384 | 0 |

O primeiro caso usa as mesmas perguntas do lote cronometrado de 64 consultas distintas. A referência da fração omitida é a quantidade de diferenças que seriam calculadas depois de considerar os grupos de vetores iguais. O terceiro caso exige todos os IDs. O corte é responsável pela economia de diferenças acima. A rotina também soma em pistas de 32 bits quando cabe e integra o cálculo com a inserção ordenada. Não atribuímos todo o ganho de tempo ao corte.

## Leitura das tabelas

Cada célula de tempo mostra a mediana em microssegundos da 0.11 → 0.12 e a variação relativa. Uma variação negativa indica menos tempo. Cada linha contém oito processos alternados em um único ambiente. Por versão, são 24 medições de cada perfil de busca ou lote e 40 de cada forma da grade automática. Mantivemos todas as primeiras tentativas. A coluna de inconclusivas conta, antes de agregar, os alertas finais dos dois métodos nos dois perfis de lote, em oito processos. Os CSV incluem as repetições dos lotes.

Os lotes têm 64 perguntas e a mesma base de 512 linhas com 384 vetores distintos. O perfil de oito perguntas diferentes repete cada uma oito vezes. As colunas de busca individual usam a carga original do modelo sobre a base de exemplo e a de 512 vetores distintos. Os três ensaios locais de cada revisão usaram Linux x64 com afinidade à CPU lógica 0. Não combinamos resultados entre plataformas.

## Revisão final

[Versão medida](https://github.com/Samuklvm/Axia/commit/7f390906a71a44007cb2b6a5326c3d8c53a151dc)

| Ensaio | Lote, 64 distintas | Lote, 8 distintas | Busca, exemplo | Busca, distintas | Inconclusivas |
|---|---:|---:|---:|---:|---:|
| [Local 1](resultados/run_08/) | 299 → 139 (−53,51%) | 37,5 → 21 (−44,00%) | 433 → 242,5 (−44,00%) | 396 → 297,5 (−24,87%) | 14/32 |
| [Local 2](resultados/run_09/) | 330 → 159,5 (−51,67%) | 45 → 23 (−48,89%) | 381,5 → 265,5 (−30,41%) | 465,5 → 327 (−29,75%) | 6/32 |
| [Local 3](resultados/run_10/) | 347 → 177 (−48,99%) | 44,5 → 26 (−41,57%) | 440 → 243,5 (−44,66%) | 446 → 300 (−32,74%) | 6/32 |
| [Linux x64](resultados/run_11/) | 332 → 126,5 (−61,90%) | 44 → 20 (−54,55%) | 361 → 177 (−50,97%) | 349 → 228,5 (−34,53%) | 1/32 |
| [Windows x64](resultados/run_12/) | 242 → 110,5 (−54,34%) | 32 → 17 (−46,88%) | 255 → 154,5 (−39,41%) | 260,5 → 202 (−22,46%) | 0/32 |
| [Linux ARM64](resultados/run_13/) | 513,5 → 153 (−70,20%) | 71 → 27 (−61,97%) | 552 → 179,5 (−67,48%) | 499 → 212 (−57,52%) | 0/32 |
| [Windows ARM64](resultados/run_14/) | 526 → 155,5 (−70,44%) | 72 → 27 (−62,50%) | 542,5 → 173,5 (−68,02%) | 495,5 → 206 (−58,43%) | 0/32 |

| Ensaio | Preparo, exemplo | Preparo, distintas | Grade 64 × 1 | Grade 64 × 48 |
|---|---:|---:|---:|---:|
| [Local 1](resultados/run_08/) | 172,5 → 202,5 (+17,39%) | 90 → 192,5 (+113,89%) | 32 → 30,5 (−4,69%) | 32 → 32 (+0,00%) |
| [Local 2](resultados/run_09/) | 189,5 → 209,5 (+10,55%) | 264,5 → 285,5 (+7,94%) | 50 → 41 (−18,00%) | 33 → 44 (+33,33%) |
| [Local 3](resultados/run_10/) | 118,5 → 194 (+63,71%) | 258,5 → 277 (+7,16%) | 43,5 → 29,5 (−32,18%) | 43,5 → 32 (−26,44%) |
| [Linux x64](resultados/run_11/) | 51 → 50 (−1,96%) | 56 → 57 (+1,79%) | 43 → 41 (−4,65%) | 43 → 42 (−2,33%) |
| [Windows x64](resultados/run_12/) | 41,5 → 39 (−6,02%) | 44 → 37 (−15,91%) | 28 → 28 (+0,00%) | 28 → 29 (+3,57%) |
| [Linux ARM64](resultados/run_13/) | 76 → 77,5 (+1,97%) | 67 → 67,5 (+0,75%) | 56 → 56 (+0,00%) | 67 → 67 (+0,00%) |
| [Windows ARM64](resultados/run_14/) | 66,5 → 65 (−2,26%) | 52 → 53 (+1,92%) | 55 → 55 (+0,00%) | 66 → 66 (+0,00%) |

As medições locais de preparo variaram substancialmente. Na primeira rodada local desta revisão o preparo da base distinta foi de 90 para 192,5 µs. Nas três rodadas locais reunidas as medianas foram 175,5 → 202,5 (+15,38%) no exemplo e 242 → 258,5 (+6,82%) na base distinta. Houve 26 séries de lote inconclusivas em 96. Esses dados locais não sustentam uma previsão de custo de preparo para outros computadores. Nenhuma mediana dos controles nos quatro executores nativos ultrapassou o limite de 10% de piora na revisão final.

## Controle complementar do preparo local

Para investigar a oscilação do preparo depois das medições principais, isolamos a construção em um [programa separado](src/preparo.ax). São três comparações A B B A B A A B em Linux x64, com afinidade à CPU lógica 0. Cada processo aquece um bloco por base, depois mede 16 blocos de 16 construções consecutivas e confere o tamanho acumulado. Os processos usam os compiladores da 0.11 e da revisão final da 0.12. Cada base tem 192 blocos medidos por versão. A mediana do tempo por bloco dividida por 16 foi de 41,19 para 41,13 µs no exemplo e de 42,53 para 42,09 µs na base de linhas distintas.

O aumento do tempo de preparo observado na bancada completa não se repetiu nas medianas do controle separado. Esse controle muda o padrão de alocações e a ordem das operações. Não permite identificar a causa da diferença. Os dois resultados são mantidos. A grade 64 × 48 também oscilou nos ensaios locais da revisão final, com variação de +33,33% no segundo e −26,44% no terceiro. Nas três rodadas locais reunidas foi de 33,5 para 34 µs.

[Dados do preparo](resultados/preparo/) · [Comparador](src/preparo.py)

```sh
taskset -c 0 python3 -B experimentos/EXP-094-poda/src/preparo.py /tmp/axia-11 axia/bin/linux-x64/axia /tmp/controle.csv
```

## Primeira revisão e motivo da correção

A [primeira revisão](https://github.com/Samuklvm/Axia/commit/298fbc373d1b3385430d021d96ab5ea3c70e451d) passou nos testes de correção. A grade 64 × 1 era mais lenta nos três ensaios locais e no Linux x64 da CI, onde passou de 26 para 32 µs. A segunda revisão recompõe os prefixos horizontais contíguos de quatro em quatro em x64. Repetimos os ensaios contra a 0.11. Os executores podem mudar entre rodadas, portanto compare as versões dentro de cada linha.

| Ensaio | Lote, 64 distintas | Lote, 8 distintas | Busca, exemplo | Busca, distintas | Inconclusivas |
|---|---:|---:|---:|---:|---:|
| [Local 1](resultados/run_01/) | 285 → 155 (−45,61%) | 37,5 → 22 (−41,33%) | 358 → 278,5 (−22,21%) | 402,5 → 345,5 (−14,16%) | 13/32 |
| [Local 2](resultados/run_02/) | 278,5 → 142,5 (−48,83%) | 36 → 20,5 (−43,06%) | 384 → 247 (−35,68%) | 374 → 335 (−10,43%) | 10/32 |
| [Local 3](resultados/run_03/) | 287 → 141 (−50,87%) | 37 → 21 (−43,24%) | 362 → 245,5 (−32,18%) | 395,5 → 275,5 (−30,34%) | 13/32 |
| [Linux x64](resultados/run_04/) | 219 → 101 (−53,88%) | 30 → 16 (−46,67%) | 230,5 → 134,5 (−41,65%) | 231,5 → 177 (−23,54%) | 0/32 |
| [Windows x64](resultados/run_05/) | 387 → 270,5 (−30,10%) | 51 → 27 (−47,06%) | 446,5 → 286,5 (−35,83%) | 473 → 346 (−26,85%) | 0/32 |
| [Linux ARM64](resultados/run_06/) | 521 → 153 (−70,63%) | 72 → 27 (−62,50%) | 547 → 178 (−67,46%) | 498 → 209,5 (−57,93%) | 0/32 |
| [Windows ARM64](resultados/run_07/) | 511,5 → 155 (−69,70%) | 70 → 27,5 (−60,71%) | 546 → 176 (−67,77%) | 495,5 → 207 (−58,22%) | 0/32 |

| Ensaio | Preparo, exemplo | Preparo, distintas | Grade 64 × 1 | Grade 64 × 48 |
|---|---:|---:|---:|---:|
| [Local 1](resultados/run_01/) | 207 → 203,5 (−1,69%) | 249,5 → 239 (−4,21%) | 31 → 37,5 (+20,97%) | 31 → 34 (+9,68%) |
| [Local 2](resultados/run_02/) | 206 → 54 (−73,79%) | 255 → 242 (−5,10%) | 31 → 37 (+19,35%) | 34,5 → 35 (+1,45%) |
| [Local 3](resultados/run_03/) | 206 → 197 (−4,37%) | 258,5 → 240 (−7,16%) | 32,5 → 39 (+20,00%) | 32,5 → 37 (+13,85%) |
| [Linux x64](resultados/run_04/) | 39 → 40,5 (+3,85%) | 43 → 43,5 (+1,16%) | 26 → 32 (+23,08%) | 26 → 27 (+3,85%) |
| [Windows x64](resultados/run_05/) | 48,5 → 50 (+3,09%) | 48 → 49 (+2,08%) | 48 → 47 (−2,08%) | 44 → 43 (−2,27%) |
| [Linux ARM64](resultados/run_06/) | 73 → 76,5 (+4,79%) | 65,5 → 66 (+0,76%) | 56 → 56 (+0,00%) | 67 → 67 (+0,00%) |
| [Windows ARM64](resultados/run_07/) | 66,5 → 65 (−2,26%) | 53 → 53,5 (+0,94%) | 55 → 55 (+0,00%) | 67 → 66 (−1,49%) |

## Conferência independente

O [verificador](src/poda.py) compara 576 perfis e 7.312 IDs com aritmética inteira em Python. Usa os dois planos, bases com e sem duplicatas, fronteiras de 15 e 16 linhas e da faixa de 27 bits, extremos de i32 e consultas internas e externas ao domínio rápido. A [referência do modelo](src/referencia_modelo.py) reproduz a contagem a partir dos vetores NumPy, calculando todas as distâncias completas antes de avaliar a possibilidade de corte. A conferência do lote anterior continua verificando 4.008 IDs.

Execute `python -B experimentos/EXP-094-poda/src/resumir.py` na raiz para recalcular as tabelas. O leitor confere os hashes de cada revisão, ordem dos processos, contagem de rodadas, controles numéricos, decisões de repetição e perfis. O ensaio não mede energia, temperatura, tráfego de memória física ou desempenho global de outra aplicação.

# EXP-093 · Resultados da 0.11.0-dev

[Protocolo e limites](README.md) · [Critérios iniciais](hipotese.md) · [Execução nativa](https://github.com/Samuklvm/Axia/actions/runs/52153061548) · [Fontes medidos](https://github.com/Samuklvm/Axia/commit/3b0cb46c0692dca3180ab3f576fd68dae0b8d8b8)

São três ensaios locais em Linux x64 e quatro em executores nativos separados da CI. Cada linha usa oito processos. Tempos em microssegundos, com a variação do tempo mediano entre parênteses. Valores negativos indicam menos tempo. Os percentuais são calculados antes de arredondar. As medições de plataformas diferentes permanecem separadas.

## Preparo e consulta entre versões

Da 0.10 para a 0.11, com 24 medições por versão e base. A base de exemplo contém 384 vetores distintos em 512 linhas. A base de controle tem 512 vetores distintos. A busca preparada mede as mesmas 64 consultas, sem o preparo.

| Série | Preparo, exemplo | Preparo, controle | Busca, exemplo | Busca, controle |
|---|---:|---:|---:|---:|
| [Local 1](resultados/run_01/) | 240,5 → 53 (−77,96%) | 332,5 → 248,5 (−25,26%) | 425,5 → 422 (−0,82%) | 533,5 → 401 (−24,84%) |
| [Local 2](resultados/run_02/) | 253 → 201,5 (−20,36%) | 289,5 → 256,5 (−11,40%) | 404,5 → 357,5 (−11,62%) | 428 → 370 (−13,55%) |
| [Local 3](resultados/run_03/) | 158 → 53 (−66,46%) | 285,5 → 240,5 (−15,76%) | 377 → 336,5 (−10,74%) | 426,5 → 368,5 (−13,60%) |
| [Linux x64](resultados/run_04/) | 90 → 41 (−54,44%) | 98,5 → 43 (−56,35%) | 362,5 → 347 (−4,28%) | 385,5 → 362,5 (−5,97%) |
| [Windows x64](resultados/run_05/) | 71 → 35 (−50,70%) | 80,5 → 32 (−60,25%) | 296,5 → 247,5 (−16,53%) | 315,5 → 261,5 (−17,12%) |
| [Linux ARM64](resultados/run_06/) | 185 → 76 (−58,92%) | 193,5 → 66 (−65,89%) | 591 → 550 (−6,94%) | 549 → 501,5 (−8,65%) |
| [Windows ARM64](resultados/run_07/) | 176,5 → 66 (−62,61%) | 179,5 → 54 (−69,92%) | 583 → 546 (−6,35%) | 544,5 → 492,5 (−9,55%) |

## Chamadas individuais e lote dentro da 0.11

Cada linha compara 64 chamadas individuais e um lote equivalente sobre o mesmo índice, com 24 medições por caminho e perfil. No perfil repetido, houve 8 buscas e 56 cópias de resultados após a confirmação de igualdade. No outro, as 64 buscas foram executadas. A última coluna conta séries de tempo inconclusivas entre quatro processos, dois perfis e dois métodos. As medianas incluem todas as primeiras tentativas.

| Série | 64 distintas | 8 distintas em 64 | Inconclusivas |
|---|---:|---:|---:|
| [Local 1](resultados/run_01/) | 326,5 → 295,5 (−9,49%) | 319,5 → 38 (−88,11%) | 10/16 |
| [Local 2](resultados/run_02/) | 325 → 282 (−13,23%) | 304,5 → 37 (−87,85%) | 6/16 |
| [Local 3](resultados/run_03/) | 333,5 → 286 (−14,24%) | 312 → 37 (−88,14%) | 0/16 |
| [Linux x64](resultados/run_04/) | 319 → 317,5 (−0,47%) | 286 → 40 (−86,01%) | 0/16 |
| [Windows x64](resultados/run_05/) | 235 → 235,5 (+0,21%) | 223 → 31 (−86,10%) | 0/16 |
| [Linux ARM64](resultados/run_06/) | 517 → 514 (−0,58%) | 475,5 → 71 (−85,07%) | 0/16 |
| [Windows ARM64](resultados/run_07/) | 513,5 → 514 (+0,10%) | 471 → 71 (−84,93%) | 0/16 |

## Controles de grade entre versões

Tempos do plano automático da 0.10 para a 0.11, com 40 medições por versão e forma.

| Série | 64 × 1 | 64 × 48 |
|---|---:|---:|
| [Local 1](resultados/run_01/) | 32 → 32 (+0,00%) | 35 → 31 (−11,43%) |
| [Local 2](resultados/run_02/) | 31 → 31 (+0,00%) | 32 → 32,5 (+1,56%) |
| [Local 3](resultados/run_03/) | 30 → 31 (+3,33%) | 30 → 31,5 (+5,00%) |
| [Linux x64](resultados/run_04/) | 38 → 40 (+5,26%) | 32,5 → 33 (+1,54%) |
| [Windows x64](resultados/run_05/) | 28 → 28 (+0,00%) | 29 → 28 (−3,45%) |
| [Linux ARM64](resultados/run_06/) | 56 → 56 (+0,00%) | 67 → 67 (+0,00%) |
| [Windows ARM64](resultados/run_07/) | 55 → 55 (+0,00%) | 67 → 66 (−1,49%) |

## Interpretação

Nos três ensaios locais reunidos, a mediana de preparo caiu de 243,5 para 55,5 µs no exemplo e de 296,5 para 247,5 µs no controle. A variação foi alta, em especial no preparo do exemplo. O segundo ensaio local isolado ficou abaixo da meta de redução de 15% na base de controle, com 11,40%. O primeiro, o terceiro e o executor Linux x64 da CI atingiram a meta nas duas bases. As séries do lote tiveram 16 alertas inconclusivos entre 48 diagnósticos locais. Não descartamos essas amostras.

A queda mais consistente no custo do lote aparece quando as consultas se repetem. Em Windows x64, o perfil sem repetição levou 0,5 µs a mais na mediana. Não há evidência de ganho universal nesse caso. Nenhuma comparação de busca preparada, grade acompanhada ou lote sem repetição ultrapassou o limite de 10% de piora. Os percentuais valem para a operação cronometrada, com uma thread e os dados deste ensaio.

## Verificação

O teste independente compara 4.008 IDs com uma ordenação estável em Python. As verificações do modelo repetem a comparação das 16.384 coordenadas e de 1.920 IDs em três sementes. Há casos para os dois planos, colisões, listas compartilhadas, limites de i32, troca de lote e reconstrução do índice. Nos testes locais com emulação de cada arquitetura, 2.048 distâncias, 2.048 compactações e 4.096 verificações de faixa coincidiram com a referência.

Para conferir os arquivos, execute `python -B experimentos/EXP-093-lotes/src/resumir.py` a partir da raiz. O script confere as versões e seus hashes de referência, a sequência de processos e rodadas, os controles e as decisões de repetição dos lotes. As medições de cada executor ficam nas pastas ligadas nas tabelas.

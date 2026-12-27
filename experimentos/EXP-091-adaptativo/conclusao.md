# EXP-091 · Resultados

O Core 0.9.0-dev reduziu o tempo mediano de 64 buscas L1 com índice pronto em **78,16% a 87,67%** em relação à 0.8.1-dev. A meta de 20% nas duas bases em Linux x64 foi superada. A mesma comparação foi repetida em Windows x64, Linux ARM64 e Windows ARM64. O resultado se limita à busca deste experimento.

## Busca com índice pronto

Cada linha compara 24 medições por versão em um mesmo executor, com 512 vetores de 32 coordenadas e k = 10. A base de exemplo tem 384 vetores distintos. A outra tem 512. Os tempos estão em µs por lote. A última coluna usa a mediana da soma de construção e busca em cada rodada. A calibração opcional foi medida à parte.

| Plataforma | Base | 0.8.1 | 0.9.0 | Redução | Construir e consultar, 0.8.1 → 0.9.0 |
|---|---|---:|---:|---:|---:|
| Linux x64 | exemplo | 1.965 | 414,5 | **78,91%** | 2.116 → 518 |
| Linux x64 | distintas | 2.444 | 517,5 | **78,83%** | 2.745,5 → 795,5 |
| Windows x64 | exemplo | 1.545,5 | 337,5 | **78,16%** | 1.616,5 → 410,5 |
| Windows x64 | distintas | 2.001 | 370,5 | **81,48%** | 2.077 → 455,5 |
| Linux ARM64 | exemplo | 4.516 | 700,5 | **84,49%** | 4.705 → 887 |
| Linux ARM64 | distintas | 5.863,5 | 723 | **87,67%** | 6.059,5 → 921,5 |
| Windows ARM64 | exemplo | 4.524 | 704,5 | **84,43%** | 4.704,5 → 886 |
| Windows ARM64 | distintas | 5.866 | 724 | **87,66%** | 6.049 → 903 |

## Busca direta e construção

Em Windows x64, a busca direta levou 5,36% a mais no exemplo e 4,49% a mais na base sem repetições. Também houve variação na construção. Mesmo incluindo esse custo, a versão nova completou o lote indexado em menos tempo nas oito combinações. A comparação de execuções em máquinas compartilhadas não isola a causa das variações menores.

| Plataforma | Base | Direta, 0.8.1 → 0.9.0 (µs) | Construção, 0.8.1 → 0.9.0 (µs) |
|---|---|---:|---:|
| Linux x64 | exemplo | 4.248 → 3.897,5 | 140 → 97 |
| Linux x64 | distintas | 4.188,5 → 4.115,5 | 271,5 → 261,5 |
| Windows x64 | exemplo | 3.395,5 → 3.577,5 | 69 → 73 |
| Windows x64 | distintas | 3.408 → 3.561 | 78 → 81,5 |
| Linux ARM64 | exemplo | 10.419,5 → 10.451,5 | 186 → 186 |
| Linux ARM64 | distintas | 10.417 → 10.445,5 | 193,5 → 194 |
| Windows ARM64 | exemplo | 10.406,5 → 10.426 | 178 → 181 |
| Windows ARM64 | distintas | 10.419,5 → 10.427,5 | 183,5 → 179 |

## Vale a pena calibrar?

A escolha inicial usou grupos no exemplo e linhas na base sem repetições. Em 31 das 32 calibrações, o plano permaneceu igual. A única troca ocorreu em Linux x64 na base sem repetições. Cada linha abaixo resume quatro processos da 0.9.0-dev.

| Plataforma | Base | Calibração (µs) | Busca após calibrar (µs) | Trocas |
|---|---|---:|---:|---:|
| Linux x64 | exemplo | 551 | 494 | 0/4 |
| Linux x64 | distintas | 637,5 | 553 | 1/4 |
| Windows x64 | exemplo | 427,5 | 360 | 0/4 |
| Windows x64 | distintas | 469 | 397 | 0/4 |
| Linux ARM64 | exemplo | 938 | 698 | 0/4 |
| Linux ARM64 | distintas | 932,5 | 722 | 0/4 |
| Windows ARM64 | exemplo | 924,5 | 696 | 0/4 |
| Windows ARM64 | distintas | 927,5 | 717,5 | 0/4 |

Para um único lote de 64 consultas, a própria calibração custou mais que a mediana da busca com o plano inicial em todos os casos. A melhoria entre versões reúne instruções vetoriais, corte de candidatos e escolha inicial. Não se demonstrou ganho adicional ao calibrar. Para lotes curtos, use a escolha inicial.

## Grades de controle

Medianas de 40 rodadas por versão e forma, em µs, com plano automático. Nenhum dos controles 64 × 1 e 64 × 48 ultrapassou o limite de 10% de piora definido antes do ensaio.

| Plataforma | 1 × 1 | 64 × 1 | 1 × 48 | 64 × 48 |
|---|---:|---:|---:|---:|
| Linux x64 | 109 → 111 | 50 → 45 | 83,5 → 83,5 | 29,5 → 29 |
| Windows x64 | 98 → 97 | 45 → 42 | 77 → 77 | 27 → 26 |
| Linux ARM64 | 292 → 290 | 94 → 94,5 | 190 → 189 | 67 → 67 |
| Windows ARM64 | 293,5 → 290 | 94 → 94 | 190 → 190 | 67 → 67 |

## Dados por plataforma

A referência e a candidata foram alternadas na ordem ABBA BAAB. Os metadados identificam os executáveis por SHA-256. A execução local ficou em uma CPU lógica. Os outros três ensaios usaram executores nativos do GitHub Actions. Compare versões na mesma linha.

- Linux x64 local · [Buscas](resultados/run_01/buscas.csv) · [Planos](resultados/run_01/planos.csv) · [Grades](resultados/run_01/grades.csv) · [Metadados](resultados/run_01/metadados.json)
- [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52114596907/job/161145181249) · [Buscas](resultados/run_02/buscas.csv) · [Planos](resultados/run_02/planos.csv) · [Grades](resultados/run_02/grades.csv) · [Metadados](resultados/run_02/metadados.json)
- [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52114808518/job/161145842334) · [Buscas](resultados/run_03/buscas.csv) · [Planos](resultados/run_03/planos.csv) · [Grades](resultados/run_03/grades.csv) · [Metadados](resultados/run_03/metadados.json)
- [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52114808518/job/161145842194) · [Buscas](resultados/run_04/buscas.csv) · [Planos](resultados/run_04/planos.csv) · [Grades](resultados/run_04/grades.csv) · [Metadados](resultados/run_04/metadados.json)

## Correção e limites

- A referência NumPy confirmou 16.384 coordenadas de cada matriz e 1.920 IDs em três sementes. Os tamanhos do índice permaneceram em 57.368 e 73.752 bytes. Os planos forçados e calibrados também foram verificados contra a busca direta, incluindo empates e extremos.
- A inversa restaurou os 65.536 pares de oito bits com sinal. O cálculo recursivo independente confirmou 777 coeficientes e os valores originais, inclusive em comprimentos ímpares. A transformação preserva a quantidade de inteiros.
- O leitor foi testado com 15 entradas controladas. Um contador parado produziu zero janelas válidas. O ambiente não forneceu um contador de energia físico. Os arquivos de medição deixam energia nula. Nenhum ganho energético ou térmico foi inferido.

[Hipóteses](hipotese.md) · [Reprodução](README.md)

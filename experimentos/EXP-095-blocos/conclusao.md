# EXP-095 · O efeito da ordem dos dados

O filtro excluiu **4.032 de 4.096 blocos** nas duas cargas sintéticas com grupos separados. Em cada lote de 64 consultas, as 131.072 linhas candidatas passaram a 2.048 na classificação, com mais 4.096 distâncias aos centros. O exemplo Q16 ficou no modo padrão. Os três casos preservaram todos os IDs na ordem da busca exaustiva.

## Por que há dois modos

No piloto, os blocos consecutivos reduziram a mediana local de 574,5 para 54,5 µs na base agrupada. Ao intercalar as mesmas linhas, o diretório não encontrou separação e a busca passou de 430,5 para 418,5 µs sem descartar blocos. Essa diferença pequena não demonstra vantagem. A segunda revisão testa a disposição por colunas quando os blocos consecutivos não permitem cortes. Os [critérios](hipotese.md) separam as duas etapas.

## Comparação dentro da 0.13

São três ensaios locais em Linux x64 com afinidade à CPU lógica 2, uma thread por processo. Cada ensaio contém quatro processos da candidata e quatro da 0.12. Usamos 64 consultas distintas por lote, k igual a 10, aquecimento e seis rodadas alternadas por método e processo. A tabela agrega 72 tempos por método da primeira tentativa, sem retirar picos. O preparo do índice de origem é comum aos dois caminhos e fica fora dos tempos. O preparo adicional é pago uma vez por diretório.

| Base | Modo | Preparo extra | Lote padrão | Com diretório | Razão | Bytes extras |
|---|---|---:|---:|---:|---:|---:|
| 2.048 linhas agrupadas | Consecutivos | 14 µs | 566,5 µs | 57,5 µs | 9,85× | 2.064 |
| Mesmas linhas intercaladas | Colunas | 41 µs | 432 µs | 63 µs | 6,86× | 2.064 |
| 512 linhas Q16 | Padrão | 8 µs | 127,5 µs | 128 µs | 1,00× | 528 |

O tempo com diretório inclui calcular distâncias aos centros, selecionar candidatos, ordenar e converter IDs. As exclusões são contadas fora do cronômetro. A porcentagem de 98,44% corresponde às linhas afastadas da classificação. Um centro consultado ainda custa uma distância mesmo se seu bloco sair. Não medimos faltas de cache, tráfego físico de DRAM, potência ou energia.

| Ensaio | Agrupada, padrão → blocos (µs) | Intercalada, padrão → blocos (µs) | Q16, padrão → diretório (µs) |
|---|---:|---:|---:|
| 1 | 561,5 → 55 | 430 → 63 | 130 → 133,5 |
| 2 | 580,5 → 58 | 430,5 → 63 | 105 → 105,5 |
| 3 | 561,5 → 57,5 | 449 → 63,5 | 128 → 128 |

A direção do efeito se repetiu nos três ensaios estruturados. Houve séries individuais inconclusivas em 12 processos, respectivamente 5, 6 e 4 para as consultas com diretório e 11, 8 e 9 para o preparo. Os tempos de preparo são especialmente incertos. O controle Q16 não mostrou ganho que justificasse o diretório. Os resultados dependem da separação geométrica e da disposição dos vetores. Uma base sem essa estrutura pode custar mais com o filtro.

## Controles entre versões

Medianas em µs da 0.12 → 0.13, com o índice padrão e sem ativar blocos. Cada linha compara processos na mesma máquina. A maior piora dessas medianas foi de 7,41% na grade 64 × 48 no terceiro ensaio. O preparo oscilou amplamente. Os testes de exatidão não dão garantia universal de desempenho.

| Ensaio | Lote 64 | Lote 8 | Busca exemplo | Busca distintas | Preparo exemplo | Preparo distintas | Grade 64 × 1 | Grade 64 × 48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 127 → 127,5 | 19 → 18 | 197,5 → 183 | 279,5 → 256 | 167,5 → 44,5 | 210,5 → 205 | 26 → 25,5 | 26,5 → 28 |
| 2 | 131 → 130,5 | 20 → 20 | 182 → 173,5 | 276 → 257 | 34,5 → 34 | 212 → 191,5 | 27 → 26 | 28 → 28 |
| 3 | 129 → 129 | 20 → 20 | 195 → 194 | 264 → 245,5 | 124 → 99,5 | 200 → 193,5 | 25,5 → 27 | 27 → 29 |

A [referência independente](src/referencia.py) verificou 5.976 perfis com 242.400 IDs. A [bancada](../../axia/matematica/bancada_blocos.ax) verifica ainda 1.920 IDs por método em cada rodada. Veja [como reproduzir](README.md#como-repetir) e gerar seus próprios relatórios locais.

## Execução nativa nas quatro plataformas

Os testes da [revisão 070ad2b](https://github.com/Samuklvm/Axia/actions/runs/52190092004) rodaram em máquinas do GitHub. Cada linha agrega 24 rodadas por caminho na primeira tentativa dos quatro processos da 0.13. Os tempos em µs incluem as distâncias aos centros. A construção do diretório aparece separadamente, na mesma ordem das bases.

| Executor | Agrupada, padrão → blocos | Intercalada, padrão → blocos | Q16, padrão → diretório | Preparos extras |
|---|---:|---:|---:|---:|
| [Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52190092004/job/161387512232) | 467 → 54 (8,65×) | 351 → 62 (5,66×) | 105,5 → 108 | 12 / 34,5 / 7 |
| [Linux x64](https://github.com/Samuklvm/Axia/actions/runs/52190092004/job/161387512066) | 471,5 → 54 (8,73×) | 348,5 → 62 (5,62×) | 105 → 106 | 13 / 35 / 8 |
| [Windows ARM64](https://github.com/Samuklvm/Axia/actions/runs/52190092004/job/161387512129) | 610,5 → 127 (4,81×) | 385 → 147 (2,62×) | 151 → 151 | 25 / 76 / 15 |
| [Linux ARM64](https://github.com/Samuklvm/Axia/actions/runs/52190092004/job/161387512272) | 415 → 107,5 (3,86×) | 331 → 114,5 (2,89×) | 92,5 → 93 | 19 / 61 / 12 |

As duas cargas estruturadas passaram das metas de 90% de exclusão e 20% de redução do tempo de busca nos quatro executores. O ganho é específico a essas cargas. Com uma consulta avulsa, o preparo pode superar a economia. No exemplo Q16, mantenha o índice convencional.

### Oscilações nos controles

Em um [ensaio de Windows x64](https://github.com/Samuklvm/Axia/actions/runs/52190082717/job/161387481984), a mediana da grade horizontal 64 × 1 passou de 36 para 40 µs (+11,11%). Na execução independente do PR com os mesmos executáveis passou de 27 para 26 µs. O maior aumento entre os oito controles por plataforma na execução do PR foi de 6,46% na busca de linhas distintas em Linux x64. Os executores podem variar entre sessões.

Um teste local adicional do comparador em outra CPU lógica mostrou preparo do exemplo de 33,5 para 156,5 µs e busca de linhas distintas de 229,5 para 258,5 µs. Os três ensaios principais não repetiram essas altas. Repetimos o [controle isolado de preparo](../EXP-094-poda/src/preparo.py) três vezes nessa CPU lógica, com 192 blocos de 16 construções por versão e base. A mediana por construção passou de 31,13 para 31,06 µs no exemplo e de 33,63 para 33,69 µs na base distinta.

Os compiladores 0.12 e 0.13 produziram executáveis idênticos byte a byte nos quatro alvos para os programas isolados de incidência, faixas, planos, conferência de faixas, preparo, poda e córtex. Isso delimita a investigação. O programa completo da bancada mudou e a causa das oscilações não foi identificada.

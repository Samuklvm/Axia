# EXP-092 · Resultados de estabilidade e desempenho

Nas quatro execuções nativas da CI, a mediana para quatro lotes de 1.024 faixas de 64 × 1 caiu entre **37,10% e 42,55%** no modo automático. A comparação usa o Core 0.9.0-dev como referência e a 0.10.0-dev como candidata. O ganho se aplica a esse formato de retângulo.

[Critérios](hipotese.md) · [Reprodução](README.md) · [Primeira candidata na CI](https://github.com/Samuklvm/Axia/actions/runs/52118210563) · [Candidata revista na CI](https://github.com/Samuklvm/Axia/actions/runs/52118556154)

## Revisão final

As três primeiras linhas são repetições locais em Linux x64 com afinidade na CPU lógica 0. As quatro seguintes usam executores nativos. Cada linha representa oito processos na ordem ABBA BAAB. Cada célula de tempo compara A → B em µs no mesmo executor. Os percentuais são variações do tempo, com valores negativos indicando menor duração. Cada mediana usa 40 rodadas por formato e versão ou 24 por base L1 e versão.

| Dados | Plataforma | Faixa 64 × 1 (µs) | Faixa | L1 exemplo | L1 distintas | Bloco 64 × 48 |
|---|---|---:|---:|---:|---:|---:|
| [run_04](resultados/run_04) | Linux x64 | 48 → 30,5 | −36,46% | −2,28% | −18,43% | −3,23% |
| [run_05](resultados/run_05) | Linux x64 | 48 → 31 | −35,42% | −13,65% | −17,25% | −3,12% |
| [run_06](resultados/run_06) | Linux x64 | 47,5 → 30,5 | −35,79% | −8,29% | −9,17% | +0,00% |
| [run_11](resultados/run_11) | Linux x64 | 62 → 39 | −37,10% | −14,73% | −21,26% | +0,00% |
| [run_12](resultados/run_12) | Windows x64 | 94 → 54 | −42,55% | −17,89% | −22,33% | −3,51% |
| [run_13](resultados/run_13) | Linux ARM64 | 94 → 55 | −41,49% | −15,93% | −23,88% | +0,00% |
| [run_14](resultados/run_14) | Windows ARM64 | 94 → 55 | −41,49% | −16,49% | −24,31% | +0,00% |

| Ensaio | Plataforma | 64 × 1 | L1 exemplo | L1 distintas | 64 × 48 | 1 × 1 | 1 × 48 |
|---|---|---:|---:|---:|---:|---:|---:|
| run_04 | Linux x64 | 48 → 30,5 | 438,5 → 428,5 | 521 → 425 | 31 → 30 | 115 → 114,5 | 87 → 84 |
| run_05 | Linux x64 | 48 → 31 | 450,5 → 389 | 501,5 → 415 | 32 → 31 | 119 → 114 | 85,5 → 87 |
| run_06 | Linux x64 | 47,5 → 30,5 | 488,5 → 448 | 523,5 → 475,5 | 31 → 31 | 117 → 116 | 87 → 86 |
| run_11 | Linux x64 | 62 → 39 | 455 → 388 | 498,5 → 392,5 | 42 → 42 | 154 → 154,5 | 119 → 123 |
| run_12 | Windows x64 | 94 → 54 | 598 → 491 | 640,5 → 497,5 | 57 → 55 | 191,5 → 190 | 153 → 153 |
| run_13 | Linux ARM64 | 94 → 55 | 703 → 591 | 722,5 → 550 | 67 → 67 | 293 → 290 | 189 → 192 |
| run_14 | Windows ARM64 | 94 → 55 | 703,5 → 587,5 | 720 → 545 | 67 → 67 | 289 → 291 | 189 → 191,5 |

## Primeira candidata e decisão

Os [primeiros binários](https://github.com/Samuklvm/Axia/tree/9497a41adcf5df8342731c080e14c475f7659a3c/axia/bin) aceleraram o seletor horizontal. A rotina L1 ainda era a da 0.9. A busca preparada ultrapassou o limite de 10% em dois ensaios locais, em bases diferentes. A variação não se repetiu na mesma magnitude nos executores da CI. Essas observações não identificam a causa. Repetimos o protocolo e reduzimos o trabalho da distância L1 com magnitudes u32 e soma em 64 bits. Na [revisão avaliada](https://github.com/Samuklvm/Axia/tree/0c0f01ac309bae12dd01292e95a1c57148598c23/axia/bin), os quatro controles ficaram dentro do limite nas sete comparações.

| Dados | Plataforma | Faixa 64 × 1 (µs) | Faixa | L1 exemplo | L1 distintas | Bloco 64 × 48 |
|---|---|---:|---:|---:|---:|---:|
| [run_01](resultados/run_01) | Linux x64 | 46 → 31 | −32,61% | +7,49% | +15,34% | +3,33% |
| [run_02](resultados/run_02) | Linux x64 | 47 → 30,5 | −35,11% | +16,84% | +5,92% | +6,78% |
| [run_03](resultados/run_03) | Linux x64 | 47 → 29 | −38,30% | +8,70% | +6,36% | +3,33% |
| [run_07](resultados/run_07) | Linux x64 | 62 → 39 | −37,10% | −1,11% | +0,30% | +0,00% |
| [run_08](resultados/run_08) | Windows x64 | 68 → 44 | −35,29% | −3,61% | −2,43% | +2,70% |
| [run_09](resultados/run_09) | Linux ARM64 | 94 → 55 | −41,49% | −0,14% | +0,07% | +0,00% |
| [run_10](resultados/run_10) | Windows ARM64 | 94 → 55 | −41,49% | −0,79% | +0,07% | +0,00% |

## Repetições e limites

Cada linha abaixo inclui quatro processos B, com 80 grupos e 276 séries no total. A repetição de um grupo inclui os outros métodos que participaram da mesma comparação. O modo automático não repete indefinidamente. Cada série que continua inconclusiva requer nova medição para uma decisão individual.

| Ensaio | Grupos repetidos | Séries estáveis | Confirmadas | Inconclusivas |
|---|---:|---:|---:|---:|
| run_04 | 67 | 41 | 72 | 163 |
| run_05 | 61 | 62 | 89 | 125 |
| run_06 | 55 | 79 | 89 | 108 |
| run_11 | 4 | 262 | 11 | 3 |
| run_12 | 17 | 210 | 58 | 8 |
| run_13 | 0 | 276 | 0 | 0 |
| run_14 | 2 | 267 | 9 | 0 |

As medianas de comparação entre versões incluem todas as primeiras tentativas, inclusive as sinalizadas. Usar apenas as melhores tentativas favoreceria a versão que pode repetir. As novas verificações e repetições podem aumentar a duração total da bancada. O campo `tempo_execucao_segundos` inclui as duas versões. Os dados medem tempo, sem identificar atividade de outros processos nem estimar consumo de energia.

Cada pasta traz `grades.csv`, `buscas.csv`, `qualidade.csv` e `metadados.json`. A qualidade registra os tempos individuais da candidata, inclusive os da segunda tentativa. Os hashes identificam as bancadas. Os tempos das buscas consideram 64 consultas com índice pronto e sem a calibração opcional.

## Correção

O verificador independente recalculou os estados a partir das amostras e comparou a política nativa com 276 pares de séries sintéticas. As quatro plataformas executaram os modos automático e de confirmação. O controle da grade horizontal permaneceu em 75.759.104. As somas das buscas foram 907.981 e 918.603. Nos testes adicionais por emulação de instruções, foram conferidas 4.096 escolhas de plano e 2.048 distâncias em cada arquitetura. A verificação das coordenadas de entrada e dos vizinhos usa o [oráculo independente do EXP-089](../EXP-089-cortex/src/conferir.py).

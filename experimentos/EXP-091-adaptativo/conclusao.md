# EXP-091 · Resultados

## Linux x64

A mediana da busca preparada diminuiu **78,9%** no exemplo e **78,8%** na base sem repetições. As duas reduções superam a meta de 20%. A tabela reúne 24 medições por base e versão em µs por lote de 64 consultas. A coluna final usa a mediana da soma por rodada.

| Base | Core | Direta | Construir | Índice pronto | Construir e consultar |
|---|---|---:|---:|---:|---:|
| Exemplo | 0.8.1 | 4.248 | 140 | 1.965 | 2.116 |
| Exemplo | 0.9.0 | 3.897,5 | 97 | 414,5 | 518 |
| Distintas | 0.8.1 | 4.188,5 | 271,5 | 2.444 | 2.745,5 |
| Distintas | 0.9.0 | 4.115,5 | 261,5 | 517,5 | 795,5 |

A calibração opcional custou 551 µs no exemplo e 637,5 µs no controle, nas medianas de quatro processos. O plano inicial foi mantido em quatro de quatro execuções no exemplo e em três de quatro no controle. Após calibrar, a mediana de um lote isolado foi de 494 e 553 µs. Nessa carga curta, as medições favorecem começar pela regra inicial. Não se demonstrou um ganho extra com a calibração. A melhoria entre versões reúne instruções vetoriais, corte de candidatos e a estratégia inicial.

Na grade, as medianas automáticas de A e B foram 109 e 111 µs nos pontos, 50 e 45 µs nas faixas 64 × 1, 83,5 e 83,5 µs nas colunas, 29,5 e 29 µs nos blocos. Variações pequenas podem refletir a máquina compartilhada.

[Buscas](resultados/run_01/buscas.csv) · [Planos](resultados/run_01/planos.csv) · [Grades](resultados/run_01/grades.csv) · [Metadados](resultados/run_01/metadados.json)

## Correção e limites

- A referência NumPy confirmou 16.384 coordenadas de cada matriz e 1.920 IDs em três sementes. Os tamanhos do índice permaneceram em 57.368 e 73.752 bytes. Os planos forçados e calibrados também foram verificados contra a busca direta, incluindo empates e extremos.
- A inversa restaurou os 65.536 pares de oito bits com sinal. O cálculo recursivo independente confirmou 777 coeficientes e os valores originais, inclusive em comprimentos ímpares. A transformação preserva a quantidade de inteiros.
- O leitor foi testado com 15 entradas controladas. Um contador parado produziu zero janelas válidas. O ambiente não forneceu um contador de energia físico. Os arquivos de medição deixam energia nula. Nenhum ganho energético ou térmico foi inferido.

[Hipóteses](hipotese.md) · [Reprodução](README.md)

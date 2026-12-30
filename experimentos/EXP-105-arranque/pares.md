# Certificação de pares binários na construção de assinaturas L1

O [runtime](../../axia/rt/assinaturas_l1.ax) pode reconhecer 16 pares de eixos adjacentes numa base de 32 coordenadas. `AssinaturasL1` tenta esse caminho durante o preparo. `SeletorL1` só o tenta quando decide construir o mapa. As duas vias preservam o perfil público e o espaço reservado.

## Por que a chave é a mesma

Para cada par, a origem é o valor na primeira linha distinta do índice. As linhas de índices 1, 2, 4, 8 e assim por diante, menores que a quantidade de linhas distintas, dão um bit por linha. O bit vale um quando o par difere da origem. Se dois códigos diferem, há pelo menos uma linha que separa suas partições. Se os códigos coincidirem, a construção geral decide. Com até 16 linhas distintas há no máximo 15 códigos não nulos, por isso a tentativa começa com 17 linhas.

Cada par precisa de um segundo valor na amostra, diferente da origem **nos dois eixos**. Depois, a Axia verifica em **todas as linhas distintas** se o par assume exclusivamente um desses dois valores. Isso permite orientações opostas, pois cada coordenada troca de extremo nas mesmas linhas. Um terceiro valor ou uma mudança em apenas um eixo invalida a tentativa, mesmo na última linha.

Assim, cada par ocupa uma classe exatamente igual à da construção geral, na ordem da primeira coordenada. A projeção limita os dois valores da consulta aos respectivos intervalos e soma as distâncias à origem. O maior resultado é 2 × (2³² − 1) = 8.589.934.590, que cabe em i64. O marcador privado 129 distingue essa disposição de mapas com 16 pares intercalados. Os destinos positivos do mapa geral vão até 121. A fila ainda compara os 128 bytes da chave.

Os códigos e os segundos valores usam os 256 bytes da projeção temporária e da chave expulsa, ambas inválidas antes do primeiro uso. Se a tentativa falhar, o caminho geral recalcula os limites e o mapa. Nessa via, quando todas as classes binárias desaparecem, nenhuma pode ressurgir e a etapa de refinamento termina.

## Trabalho no perfil estruturado

Na [base de 1.024 linhas de EXP-102](../../axia/matematica/bancada_assinaturas.ax), os dez bits independentes e os seis cortes de paridade produzem códigos não nulos e diferentes. A tabela conta iterações dos laços de dados, deduzidas do código.

| Operação | Construção geral da 0.22 | Pares certificados |
|---|---:|---:|
| Visitas na construção | 32 × (1.023 + 1.024) = 65.504 eixos | 16 × (10 + 1.023) = 16.528 pares |
| Escritas de 64 bits na projeção por consulta | 16 para zerar + 32 para acumular | 16 somas finais |
| Leituras de acumuladores na chave por consulta | 32 | 0 |

As escritas na projeção caem **66,67%**. A visita de um par lê dois eixos de uma vez. Os totais de iterações excluem inicialização, comparações entre códigos e leituras dos valores de referência. Eles não medem tempo, tráfego de memória ou energia. Uma rejeição na última linha pode acrescentar quase uma passagem inteira ao custo do caminho geral.

## Verificação

O [teste em Axia](../../axia/testes/pares_binarios.ax) passou no Windows x64 com a semente 0.22 e com o Core recompilado. As oito bases incluem pares adjacentes, pares afastados, separação ou terceiro valor na última linha, partições iguais, colisão só na amostra, eixo constante e eixos não binários. Também há extremos de i32, projeção fora da caixa, empates e uma linha duplicada por base.

Cada execução comparou 8 × (33 + 3 × 8 + 8) = 520 consultas com a referência escalar, incluindo todos os 33 IDs de cada resposta. Os **17.160 IDs** coincidiram em ordem. O teste verifica também a geometria do perfil, as somas e o reuso na terceira chamada do seletor.

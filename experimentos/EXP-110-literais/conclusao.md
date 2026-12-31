# EXP-110 · Resultado

No protótipo Windows x64, duas gerações consecutivas do compilador
produziram os mesmos bytes. Passaram 89 literais, nove diagnósticos de
linha e mensagem, cinco rejeições, a precedência de função local e a
equivalência dos dois nomes da junção. O executável dos 89 literais
coincidiu com o da semente 0.24. O verificador passou também isolado,
usando somente o compilador novo.

## Custo calculado para 256 escapes de nova linha

| Quantidade por literal | Antes | Depois |
|---|---:|---:|
| Bytes de conteúdo copiados | 33.152 | 257 |
| Bytes solicitados à arena após alinhamento | 36.352 | 8.200 |

Seja `A(x) = 8 × ceil(x/8)`. A versão anterior cria um texto para cada
prefixo de comprimento `j` de 2 até 257. A soma de `A(j+9)` inclui o
cabeçalho de oito bytes e o terminador. A nova lista reserva 24 bytes
de cabeçalho e 988 posições ao longo das capacidades 4, 12, 28, 60,
124, 252 e 508. A saída exige `A(257+9) = 272` bytes. O total chega a
`24 + 988×8 + 272 = 8.200`. Há ainda 24 bytes compartilhados por arquivo
para uma lista vazia, fora da conta por literal.

Com `e` escapes, há até `2e+2` partes. As tabelas crescem por duplicação
mais quatro, e os trechos entre escapes são disjuntos. A soma das cópias
de ponteiros e conteúdo cresce linearmente com o tamanho do literal.
Para poucos escapes o custo da lista pode superar a economia.

Os números da tabela vêm do modelo do alocador. Os testes funcionais
verificaram os resultados e diagnósticos. O pico de RAM do processo e
o tempo de compilação permanecem sem medição.

O [teste de origem](src/origem.py) reconstitui a semente com o compilador 0.24. Uma implementação temporária da junção permite compilar o novo leitor. A segunda geração já usa a função nativa e deve reproduzir todos os bytes distribuídos.

A reconstrução a partir da 0.24, as 89 saídas, os nove diagnósticos, as cinco rejeições, os aliases e a precedência local passaram no Linux e no Windows, em x64 e ARM64. A comparação de binários do programa de literais com a 0.24 foi feita no piloto local.

[Registros e saídas por plataforma](resultados/run_01/metadados.json) · [Execução no GitHub Actions](https://github.com/Samuklvm/Axia/actions/runs/52896380323)

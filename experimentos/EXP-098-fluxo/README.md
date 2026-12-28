# EXP-098 · Quando mudar a busca L1 entre lotes

[Hipótese e pilotos](hipotese.md) · [Medições](conclusao.md) · [Exemplo em Axia](../../axia/matematica/README.md#fluxo-de-busca-l1)

A 0.15 escolhe uma estratégia para a vida do plano. Mesmo quando abandona uma via dentro de um lote, tenta a mesma via no próximo. O [fluxo da 0.16](../../axia/rt/fluxo_l1.ax) começa com essa decisão e pode revê-la usando apenas as consultas recebidas. O programa continua podendo usar o índice e o plano original. Os três preservam a ordem por distância L1 exata e, em empates, por ID.

## Decisão dentro do Core

1. O índice e o número de vizinhos são fixos. O fluxo aproveita o auxiliar do plano, se disponível. Tenta blocos para pelo menos 64 linhas e k até 32. Se não houver diretório ativo, pode preparar o filtro de bytes nas bases elegíveis. Um filtro que já veio do plano continua disponível. Com menos de 16 linhas ou k igual ao número de linhas, mantém o padrão.
2. Dentro de cada lote, três buscas seguidas sem eliminar candidatos desativam a alternativa até o fim do lote. Consultas respondidas pelo cache não contam como novas buscas. Com menos de 16 buscas efetivas, o lote interrompe as sequências de perdas, de apoios e de bons resultados.
3. Se pelo menos metade das buscas voltar ao padrão em dois lotes elegíveis consecutivos, suspender a alternativa para o lote seguinte. Após dois lotes favoráveis, o fluxo guarda o modo para eventual retomada. A escolha lembrada não inclui o histórico das perguntas.
4. Quando o padrão está ativo e existe um candidato, colher oito consultas distintas por valor entre até 64 posições distribuídas pelo lote já atendido. Testar primeiro os blocos, depois o filtro disponível. Exigir que a primeira e a oitava consultas da amostra eliminem juntas pelo menos metade das 2n linhas examináveis. Sem oito consultas distintas não há voto.
5. Para uma estratégia suspensa, há uma exceção de uso **provisório** no lote atual. Em lotes de pelo menos 16 consultas, a primeira pode autorizar o uso se eliminar pelo menos 75% das linhas. A regra das três buscas sem descartes continua valendo. Uma tentativa com menos da metade das buscas redirecionadas dá um voto. Duas tentativas malsucedidas apagam a lembrança. A sonda sozinha nunca confirma a troca.
6. Após dois votos seguidos para a mesma estratégia, medir a amostra do segundo lote em quatro pares, nas ordens AB, BA, BA e AB. A é o índice padrão. B é a alternativa. Cada tempo cobre as mesmas oito consultas. A promoção exige pelo menos três vitórias estritas e mediana de B no máximo igual a 90% da mediana de A. O novo modo vale a partir do próximo lote. Se faltar vantagem, se o tempo não avançar ou se o relógio falhar, esperar seis lotes elegíveis antes de colher novos votos.

O teste de tempo estima a vantagem futura com uma amostra curta. Ele não garante que o custo de medir será recuperado. Uma via ativa pode continuar fazendo descartes e, mesmo assim, ficar lenta. Essa situação não dispara a regra baseada em recuos. O fluxo também não compara todas as combinações de auxiliares. O estado é local e o uso do índice compartilhado é sequencial.

## Memória e tempo

O fluxo pede 496 + 16k bytes para o estado, a amostra temporária, o relógio e o trabalho da comparação. Somam-se os auxiliares preparados especificamente para o fluxo. As referências temporárias às consultas são limpas depois da decisão. O contador de bytes exclui o índice, o plano inicial, a reserva de páginas, as listas fornecidas pelo programa e a consulta ao perfil. Cada chamada de busca verifica que o cursor de alocação do Core ficou intacto.

A [bancada em Axia](../../axia/matematica/bancada_fluxo.ax) alterna as seis ordens possíveis dos três métodos. Por cenário, todos recebem os mesmos 24 lotes diferentes de 64 consultas com k igual a 10. O tempo do índice soma as buscas. O plano fixo soma o preparo inicial e suas buscas. O fluxo soma o mesmo preparo, o custo de iniciar o fluxo, as buscas, as sondagens e as comparações internas. Preparar o índice comum, gerar as entradas, conferir IDs, consultar o perfil e escrever o relatório ficam fora dos três tempos. O fator é o tempo do plano fixo dividido pelo do fluxo, ambos da 0.16.

| Caso | Histórico inicial | Consultas de avaliação |
|---|---|---|
| Q16 | Uma linha repetida | 512 vetores do modelo Q16. Cada consulta recebe um ID na primeira coordenada e perturbações nas demais. |
| Agrupada | Uma linha repetida | 64 grupos contíguos de 32 linhas, uma pergunta próxima por grupo. |
| Intercalada | Uma linha repetida | Os mesmos grupos dispostos em colunas. |
| Retorno | Consultas próximas | Lotes 7 a 14 distantes e os demais próximos. |
| Pulso | Consultas próximas | Só o lote 7 é distante. |
| Alternada | Uma linha repetida | Lotes ímpares distantes, pares próximos. |
| Engano | Consultas próximas | Como retorno, mas a primeira consulta do lote 11 é próxima. |

As fases são rótulos do relatório. O seletor só recebe os vetores. Uma fase distante alterna coordenadas positivas e negativas de módulo superior a um milhão. O preparo pode começar no padrão até nos cenários com amostra próxima, dependendo do relógio.

## Reprodução

Na raiz do repositório, use uma pasta nova e a [bancada 0.15](https://github.com/Samuklvm/Axia/tree/de5f13b166c1ace1b6b53ca3c6c6230f0a8cd89e/axia/bin) da mesma plataforma. Exemplo em Linux x64.

```sh
s=experimentos/EXP-098-fluxo/src
python3 -B "$s/referencia.py" axia/bin/linux-x64/axia
python3 -B "$s/comparar.py" ../referencia-015/axia/bin/linux-x64/bancada axia/bin/linux-x64/bancada medicao
python3 -B "$s/comparar.py" medicao
python3 -B "$s/fluxo.py" medicao/*_B.txt
```

O [comparador](src/comparar.py) verifica os hashes dos executáveis e intercala oito processos na ordem A B B A B A A B. A é a 0.15, usada nos controles anteriores. B é a 0.16. Cada processo B mede uma vez cada ciclo novo. O comparador mantém os TXT e os metadados. Os [testes contínuos](../../.github/workflows/axia-core.yml) conferem ainda dois relatórios por plataforma, com e sem confirmação.

- A bancada verifica cada resultado contra busca exaustiva, as escolhas do plano original e a restauração do índice. São 107.520 IDs por método em 168 lotes.
- A [referência independente](src/referencia.py) ordena todas as distâncias em Python em 12 bases. Compara quatro saídas por fluxo, incluindo empates, duplicatas, extremos i32 e k igual ao tamanho da base.
- O [verificador de relatórios](src/fluxo.py) reproduz os estados dos sete cenários a partir das fases conhecidas, do modo inicial e dos dados cronometrados publicados. Confere somas, fatores, transições, memória e recuos. Ele não observa o relógio original nem comprova a origem de um TXT.
- Em x64, a rotina de diferenças das grades passou a percorrer quatro pares de inteiros de trás para frente por iteração. O [trecho de referência](src/diferencas-x64.s) documenta os bytes emitidos pelo [gerador em Axia](../../axia/alvo.ax). A compilação normal usa só a Axia. Os testes de [transformadas](../../axia/testes/transformadas.ax) e [faixas](../../axia/testes/faixas.ax) verificam caudas, sobreposições e a recuperação da entrada.

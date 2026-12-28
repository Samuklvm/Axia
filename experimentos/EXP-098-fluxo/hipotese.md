# EXP-098 · Quando uma estratégia de busca deixa de servir

Na [0.15](https://github.com/Samuklvm/Axia/tree/de5f13b166c1ace1b6b53ca3c6c6230f0a8cd89e), um plano pode recuar dentro de cada lote e voltar à escolha original no lote seguinte. A hipótese é que um histórico curto de evidências permita mudar de estratégia entre lotes e depois recuperar uma estratégia útil, com memória limitada.

1. Começar com o mesmo plano para os dois métodos. Treinar apenas com os lotes já respondidos. Usar a mudança persistente no lote seguinte, sem observar consultas futuras. Avaliar lotes diferentes em cada etapa. Contar o preparo adicional e as medições no custo da via adaptativa.
2. Duas observações consecutivas devem ser necessárias para abandonar ou promover uma estratégia. Uma mudança isolada não deve desarmar um plano ativo. Evitar alternância indefinida por ruído. Medir os atrasos de detecção, as decisões, os retornos e os controles desfavoráveis.
3. Para um perfil inicial repetitivo que passa a consultas distintas, buscar redução de 10% no tempo total em bases agrupadas e Q16 em Linux e Windows x64, incluindo adaptação. Testar também colunas, mudança persistente com retorno, um pulso isolado e alternância frequente. Comparar separadamente com o índice padrão e com o plano original.
4. Exigir zero divergências entre os IDs e a referência exaustiva, plena restauração do índice, plano original intacto e nenhuma alocação durante os lotes. Auditar decisões a partir de registros externos. Repetir os controles anteriores em oito processos A B B A B A A B por sessão e investigar pioras acima de 10%. A exatidão continua obrigatória em todas as arquiteturas.

## Refinamento após o primeiro piloto

Ao retornar ao perfil inicial, o fluxo gastou dois lotes reaprendendo uma escolha que já havia funcionado. O ciclo de retorno levou 9.518 µs contra 7.656 do plano fixo. Testar a retenção de uma única estratégia que tenha servido bem a pelo menos dois lotes anteriores. Quando estiver suspensa, permitir uso provisório somente se ela eliminar ao menos três quartos das linhas na primeira consulta recebida. Incluir essa sondagem no tempo, manter a defesa dentro do lote e exigir novamente dois sinais e a comparação cronometrada para a mudança persistente. Examinar também o caso em que a primeira consulta induz a escolha errada.

O segundo piloto confirmou o uso provisório no retorno. Uma única consulta enganosa fez o mecanismo apagar a estratégia suspensa, aumentando novamente a perda. Aplicar também à memória de retomada a exigência de duas falhas e reaproveitar o resultado da primeira sondagem no teste de seletividade. Se ela descartar zero linhas, a segunda não pode sozinha eliminar n linhas, pois pelo menos k precisam sobreviver.

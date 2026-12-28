# EXP-097 · Como escolher o plano de busca L1

[Critérios prévios e piloto](hipotese.md) · [Medições e limites](conclusao.md) · [Exemplo em Axia](../../axia/matematica/README.md#plano-de-busca-l1)

O [seletor em Axia](../../axia/rt/plano_l1.ax) recebe um índice, uma amostra anterior, o número de vizinhos k e uma previsão de quantos lotes de tamanho semelhante serão executados. A escolha depende dos dados e do tempo medido na máquina. Não há serviço externo nem persistência entre processos. As buscas diretas por índice, blocos e filtro continuam disponíveis.

## Como o Core decide

1. Validar todas as consultas da amostra. Evitar a comparação cronometrada com menos de oito lotes previstos, menos de oito consultas, menos de 16 vetores ou k igual ao tamanho da base. Verificar até 64 posições uniformemente espaçadas, contando uma vez cada vetor igual por conteúdo. Se houver menos de oito distintos, manter o padrão.
2. Selecionar oito consultas distribuídas pelas u distintas. Para pelo menos 64 linhas e k até 32, preparar o diretório de blocos. Sondar a primeira e a última consulta. Se juntas excluírem pelo menos n das 2n linhas candidatas, comparar blocos com o padrão. Caso contrário, tentar o filtro em bases dentro da faixa de 27 bits. Se o filtro estiver desativado, manter o padrão. É uma seleção em duas etapas. A alternativa descartada pela sondagem pode ter sido mais rápida.
3. Comparar quatro medições de oito consultas por via na ordem A B B A B A A B. A usa o plano do índice, B usa a alternativa. O tempo interno T inclui validação, amostragem, preparo de estruturas, sondagem e comparação. O tempo externo da bancada envolve a chamada completa. Resolução insuficiente, erro de relógio ou tempo interno acima de um bilhão de µs mantém o padrão.
4. Usar as medianas dobradas a e b em µs para preservar meios microssegundos. Só adotar a alternativa se b for positivo, 10b ≤ 9a e (a − b) × u × lotes > 16T. O fator 16 combina as oito consultas de cada medição e as medianas dobradas. Os limites de u, lotes e duração mantêm os produtos em i64. A regra estima se a economia recuperaria o investimento. Uma vez pago, esse custo existe mesmo que a alternativa seja rejeitada.
5. Congelar a escolha antes da avaliação. No [executor de lotes](../../axia/rt/indice_l1.ax), três buscas consecutivas sem cortes fazem as próximas buscas do mesmo lote usarem o padrão. Um acerto na tabela de reuso não conta como busca. A contagem reinicia no próximo lote. A proteção só se aplica ao novo tipo.

O modo 0 usa o índice. Os modos 1 e 2 aplicam blocos consecutivos e colunas, respectivamente. O modo 3 usa o limite inferior com bytes. Cada via classifica com as distâncias exatas e a ordem de ID. A troca afeta somente a próxima consulta. A tabela de reuso compara todos os bytes e preserva a mesma resposta. Nenhuma medição decide quais IDs estão corretos.

## O que os bytes incluem

O cabeçalho guarda 88 bytes, incluindo uma referência ao índice, uma ao auxiliar escolhido e o último número de recuos. As duas leituras externas do relógio interno alocam 32 bytes. A amostragem acrescenta até 512 bytes de ponteiros. O espaço de classificação soma 16k + 128 bytes. As oito cronometragens acrescentam 64 bytes de tempos e 256 das leituras do relógio. Entram ainda as estruturas de blocos e de filtro efetivamente preparadas, inclusive se rejeitadas. A contagem mede os pedidos ao alocador do Core. Exclui o índice compartilhado, a reserva de páginas do sistema, o resultado de consultar o perfil e as listas de saída e trabalho fornecidas pelo programa. O espaço de preparo permanece na arena até o encerramento do processo.

## Como reproduzir

Em Linux x64, partindo da raiz, coloque uma cópia da [referência 0.14](https://github.com/Samuklvm/Axia/tree/6c17e42c93bef26417829a0063e2889707496f0e/axia/bin) em outra árvore e use uma pasta de medição nova.

```sh
s=experimentos/EXP-097-plano/src
axia/bin/linux-x64/axia build "$s/troca.ax" -o /tmp/axia-troca
/tmp/axia-troca
python3 -B "$s/referencia.py" axia/bin/linux-x64/axia
python3 -B "$s/comparar.py" ../referencia-014/axia/bin/linux-x64/bancada axia/bin/linux-x64/bancada medicao
python3 -B "$s/comparar.py" medicao
```

O [teste cruzado](src/troca.ax) varia a amostra em um índice fixo. A [referência externa](src/referencia.py) compila um programa de teste, ordena as distâncias completas em Python e confere 53.880 IDs em 255 decisões sobre 12 bases. O [verificador de relatórios](src/plano.py) recalcula a decisão a partir dos tempos publicados, os bytes esperados, os recuos, as projeções e os ciclos. A [CI](../../.github/workflows/axia-core.yml) também verifica os modos automático e de confirmação em Windows e Linux, x64 e ARM64. O Python participa da auditoria externa. A bancada funciona sozinha.

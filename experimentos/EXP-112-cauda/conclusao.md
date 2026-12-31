# EXP-112 · Recursão terminal direta

A [verificação do piloto](src/verificar.py) combinou [casos elegíveis](src/caudas.ax) e [controles](src/controles.ax). O compilador resolve e verifica a chamada antes de testar a forma do retorno. A [emissão](../../axia/alvo.ax) substitui uma chamada direta a si mesmo por uma transferência para o início da função. Os resultados cobrem Linux e Windows em x64 e ARM64.

O compilador avalia os argumentos uma única vez, na ordem da esquerda para a direita. Cada valor já está empilhado antes de se testar o tipo da assinatura. A cópia começa pelo último valor, que está no topo da pilha. O índice `j` começa em zero e os deslocamentos coincidem com os usados por `ler_slot`. Os valores novos ficam abaixo dos locais e os espaços de destino ficam acima do quadro salvo. Nenhum valor inicial é sobrescrito enquanto outra expressão ainda pode consultá-lo.

| Alvo | Argumento de destino | Fim do quadro | Transferência |
|---|---|---|---|
| x64 | `[RBP+16+8*j]` | `LEAVE` deixa o endereço de retorno na pilha | `JMP` relativo ao prólogo |
| ARM64 | `[X29+16*(j+1)]` | restaura SP, X29 e X30 | `B` relativo ao prólogo |

O prólogo recria os locais. O chamador original continua responsável por limpar os argumentos uma única vez. O emissor geral ainda coloca um epílogo após o salto incondicional. Esses bytes são inalcançáveis. A regra não exige modificar o analisador de argumentos nem reservar novas colunas de estado.

Na função `rodar`, o catálogo registra quatro parâmetros, dois locais e três posições do laço. A implementação anterior acrescentaria por chamada 32 bytes de parâmetros, 16 de retorno e quadro, mais 72 de reserva local em x64. Em ARM64 seriam 64, 16 e 80 bytes. São 120 e 160 bytes por chamada pendente. Com a mudança só há uma ativação de `rodar`, além das expressões e chamadas transitórias usadas para calcular os próximos argumentos. Esses números vêm das convenções de chamada. O teste não mediu consumo de RAM ou duração.

## Verificação e limites

Nos quatro ambientes a autocompilação produziu G2 e G3 idênticos. A execução passou por 200.003 rotações com locais, 200.001 trocas sem locais, 100.001 trocas com tipos mistos e 20.001 inversões de 16 argumentos. Também passaram o retorno de `Unit` com efeitos observáveis e a passagem de uma lista vazia tipada pelo contexto.

O verificador gera uma função com 480 parâmetros, confere a inversão dos argumentos e testa a rejeição de um local extra. São sete controles funcionais de formas que ficam fora da otimização, sete rejeições de expressões e uma rejeição de quadro excessivo. A versão de controle teve binários e mensagens de erro idênticos aos da semente nos testes comparáveis.

A inspeção das quatro imagens verifica cada deslocamento de cópia, a restauração do quadro e o destino do salto sem vínculo ao próprio prólogo. A execução nativa em cada plataforma confirmou o comportamento desses programas.

O limite de pilha permanece para recursão mútua, não terminal e chamadas feitas ao avaliar os argumentos. Alocações na arena continuam com a vida útil habitual. Funções sem caso de parada podem ficar em execução indefinida. A regra deve ser reavaliada se a linguagem permitir referências a locais na pilha, limpeza automática de escopo ou inspeção da cadeia de chamadas.

[Registros e saídas por plataforma](resultados/run_01/metadados.json) · [Execução no GitHub Actions](https://github.com/Samuklvm/Axia/actions/runs/52896380323)

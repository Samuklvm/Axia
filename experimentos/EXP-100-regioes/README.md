# EXP-100 · Reaproveitar a ordem dos vizinhos em regiões L1

[Hipótese](hipotese.md) · [Resultados](conclusao.md) · [Exemplo em Axia](../../axia/matematica/README.md#busca-l1-por-regiões) · [Implementação](../../axia/rt/regioes_l1.ax)

Duas consultas distantes podem dar os mesmos dez vizinhos na mesma ordem. O Core 0.18 oferece um cache opcional para reconhecer uma condição suficiente para isso. Coloque um `RegioesL1` sobre um plano fixo para um índice e um k. A cada falta, a Axia calcula a resposta na consulta original. Quando a chave completa coincide, copia os IDs. O [fluxo adaptativo](../EXP-099-retomada/README.md) continua disponível como via separada.

## Por que vale para todos os IDs

Na coordenada j, sejam a e b o mínimo e o máximo entre as linhas do índice. Para a consulta q, tome z = min(b, max(a, q)). Para qualquer valor x da base nessa coordenada, z está entre q e x. Logo

$$|q-x|=|q-z|+|z-x|.$$

Somando as 32 identidades, a distância de q a cada linha é a distância da projeção à linha mais uma constante independente do ID. Todas as diferenças entre distâncias ficam iguais. A ordenação estável pelo par (distância, ID) também fica igual. Coordenadas no interior do intervalo mantêm seu valor. Quando a = b, a coordenada projetada é constante. Mínimos e máximos sobre os vetores únicos são suficientes.

O Core compara os 128 bytes de cada chave de 32 inteiros com sinal. Não há identificação por hash, aproximação numérica nem transferência de distâncias. A projeção só seleciona uma entrada. Consultas com projeções diferentes podem ter a mesma ordem e ainda assim custar duas buscas.

## Duas políticas, quatro respostas

- LRU remove a resposta usada há mais tempo quando precisa de espaço.
- Na opção chamada `eco` no TXT, a Axia compara a chave de uma falta com a última chave expulsa. Se forem iguais e o cache estiver cheio, remove a mais recente. Outro desvio só é permitido depois de quatro chaves distintas, contando a que entrou no desvio anterior. Nos demais casos usa LRU. Acertos atualizam a ordem de recência sem apagar a chave expulsa.

As duas instâncias armazenam quatro respostas de k IDs e uma chave expulsa sem resposta. A chave expulsa nunca produz acerto. Cada instância custa 1.200 + 32k bytes além do plano, 1.520 para k = 10. Preparar a caixa lê os 32 componentes de cada vetor único. Servir um acerto exige projetar a consulta, conferir até quatro chaves e copiar k IDs. A saída continua na ordem das perguntas. A validação integral precede a primeira escrita do lote. O cursor de alocação é conferido no fim. As estruturas temporárias do índice são de uso sequencial.

## Como repetir

A partir da raiz, em Linux x64, com a revisão de referência disponível no histórico local, rode os comandos abaixo. Os verificadores usam a biblioteca padrão do Python. A execução normal da bancada usa apenas o próprio binário.

```sh
set -eu
d=$(mktemp -d)
src=experimentos/EXP-100-regioes/src
ax=axia/bin/linux-x64/axia
python3 -B "$src/referencia.py" "$ax"
python3 -B "$src/paginacao.py" "$ax"
git show 51c5443e794867bc38f3e5a676d87b68047766ff:axia/bin/linux-x64/bancada > "$d/anterior"
chmod +x "$d/anterior"
python3 -B "$src/comparar.py" "$d/anterior" axia/bin/linux-x64/bancada "$d/rodada"
for relatorio in "$d/rodada"/*_B.txt; do
    python3 -B "$src/regioes.py" < "$relatorio"
done
```

O [comparador](src/comparar.py) aceita só pares de binários conhecidos, alterna A B B A B A A B e grava oito relatórios e metadados locais em diretório novo. Use apenas o diretório como argumento para conferir de novo. A é a 0.17 e B é a 0.18. Os nove ciclos de fluxo são comuns às versões. Os sete ciclos seguintes comparam estratégias **dentro da 0.18**.

A CI guarda as oito execuções por plataforma nos artefatos `exp100-*`. Extraia o arquivo de uma plataforma e passe a pasta com `metadados.json` e os oito TXT a `comparar.py`. A [coleta compartilhada](../EXP-099-retomada/src/medicao_fluxo.py) também é usada pelo comparador histórico do EXP-099. Cada versão tem seus próprios controles e pares de binários aceitos.

A [bancada](../../axia/matematica/bancada_regioes.ax) usa um índice de 2.048 linhas agrupadas, 24 lotes de 64 consultas e k = 10. Os três caminhos compartilham o índice previamente construído e são cronometrados nas seis ordens. Cada total inclui a calibração do plano. Os dois caches pagam ainda a própria construção. A ordem de construção alterna entre perfis. Geração, saída e conferência exaustiva ficam fora do tempo de busca. Os casos são sintéticos, com uma thread e sem treinamento.

| Perfil | Sequência |
|---|---|
| retorno | Seis lotes próximos, oito distantes na mesma região, dez próximos |
| parcial | Igual ao retorno, com 24 perguntas distantes no fim do lote 15 |
| interior | Perguntas próximas dos 64 grupos em rodízio, sem acertos |
| quatro | Quatro regiões externas em rodízio, uma coordenada negativa por consulta |
| cinco | Cinco regiões em rodízio e quatro respostas disponíveis |
| dupla | Cinco regiões distintas e depois alternância entre a primeira e a quinta |
| franja | 31 coordenadas externas e a última com quatro valores no interior da caixa |

A [referência independente](src/referencia.py) classifica todos os IDs em Python, projeta as consultas e verifica cada contador em três lotes sucessivos por política. O [conferidor do TXT](src/regioes.py) recebe um relatório por vez pela entrada padrão, simula a fila a partir dos perfis, recalcula os totais e testa adulterações. A [enumeração em Axia](src/paginacao.ax) visita todos os padrões de igualdade com oito pedidos e até cinco chaves. O [oráculo](src/paginacao.py) calcula o mínimo de faltas mantendo o menor custo por conjunto de chaves após cada pedido. Começa vazio, carrega somente na falta, sem antecipação, e, ao lotar, considera cada expulsão possível antes de inserir. Esse ótimo mede faltas, sem estimar tempo de CPU.

## Um teste que força uma falta a cada pedido

O programa [limite.ax](src/limite.ax) usa seis vetores distintos de 32 inteiros. Cada consulta é um desses vetores e tem um único vizinho de distância zero. Isso permite verificar a resposta pelo próprio ID, sem consultar a política de substituição. O programa mantém as duas instâncias entre os lotes, confere os IDs e os contadores a cada rodada e imprime os totais em onze pontos de controle. O comando para `paginacao.py` acima já executa o teste. O verificador usa um período explícito de 25 pedidos e calcula o mínimo por programação dinâmica, de forma independente da rotação do programa Axia.

Para executar apenas o gerador, a partir da raiz do repositório, use

```sh
d=$(mktemp -d)
axia/bin/linux-x64/axia build experimentos/EXP-100-regioes/src/limite.ax -o "$d/limite"
"$d/limite"
```

A última linha deve ser `1024 4100 5124`. As colunas são rodadas, faltas LRU e faltas com retorno protegido. A [demonstração](conclusao.md#por-que-o-fator-cinco-é-exato) explica o resultado para qualquer número de rodadas.

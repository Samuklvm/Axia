# EXP-095 · Busca L1 por blocos em Axia

[Hipóteses e critérios](hipotese.md) · [Resultados e limites](conclusao.md) · [Exemplo de uso](../../axia/matematica/README.md#busca-por-blocos)

O objetivo é diminuir o trabalho da classificação exata sem quebrar a ordem original, inclusive em empates. A pergunta experimental é quanto vale examinar um resumo de cada grupo antes de visitar suas linhas. As duas cargas principais têm os mesmos valores em ordens diferentes. Uma terceira usa o exemplo do córtex.

## O que a Axia executa

O [diretório](../../axia/rt/blocos_l1.ax) leva 16 bytes mais 32 por bloco de até 32 linhas. Compartilha os vetores compactados. Para cada bloco a primeira linha é o centro e a maior distância até ele é o raio. O preparo e as consultas usam a distância vetorial do Core. Os centros também são linhas da base e seu exame tem custo.

Para a consulta q, chamamos de d a distância até o centro e de r o raio. Pela desigualdade triangular, toda distância do bloco está entre max(0, d − r) e d + r. Sobre os blocos com pelo menos k linhas, tome o menor d + r como teto T. Há pelo menos k IDs a distância no máximo T. Apenas blocos com d − r > T saem da classificação. Os demais seguem para o [núcleo de busca anterior](../../axia/rt/indice_l1.ax). A comparação estrita preserva os empates. Todas as contas dos limites cabem em i64 mesmo nos extremos de i32.

Até 64 blocos, se toda distância entre centros for no máximo a soma dos respectivos raios, nenhum limite inferior poderá superar o limite superior de outro bloco. Quando isso ocorre com blocos consecutivos, o preparo testa também colunas de uma matriz de 32 linhas completas, se possível. O modo 0 conserva o plano padrão, o 1 usa IDs consecutivos e o 2 usa colunas. Acima de 64 blocos o modo 1 dispensa esse teste quadrático. Índices menores que 64 linhas e consultas com k maior que 32 usam a busca padrão.

O mapa temporário ocupa tabelas de trabalho do próprio índice. Em colunas, a visita percorre as linhas da matriz em ordem, preservando os IDs inclusive quando sobram várias colunas. Em blocos consecutivos só a última faixa pode ser curta. A soma dos IDs ponderados pode mudar entre as duas bases, porque a numeração reflete a posição original em cada uma. O teste compara cada ID com a referência da respectiva ordem.

## Como repetir

A partir da raiz, use Linux x64 ou troque o caminho pelo da plataforma. A bancada é autônoma. Os scripts de conferência usam a biblioteca padrão do Python e os verificadores dos experimentos 092 a 094.

```sh
python3 -B experimentos/EXP-095-blocos/src/referencia.py axia/bin/linux-x64/axia
axia/bin/linux-x64/bancada --confirmar
```

Para uma comparação entre versões, em uma cópia Git com o histórico da 0.12, use um diretório novo.

```sh
d=$(mktemp -d)
git show 4f905d096de860243d853d51dfce4e940d922c80:axia/bin/linux-x64/bancada > "$d/anterior"
chmod +x "$d/anterior"
python3 -B experimentos/EXP-095-blocos/src/comparar.py "$d/anterior" axia/bin/linux-x64/bancada "$d/ensaio"
python3 -B experimentos/EXP-095-blocos/src/comparar.py "$d/ensaio"
```

O [comparador](src/comparar.py) verifica os hashes, alterna oito processos na ordem A B B A B A A B e guarda as saídas e os metadados na pasta indicada. As medianas entre processos usam a primeira tentativa completa, inclusive com picos. A bancada de cada processo preserva as duas tentativas quando há repetição. O [leitor](src/blocos.py) recalcula medianas, decisões de repetição e estados de qualidade. Para conferir os dois modos, passe o relatório normal e depois o de confirmação ao leitor.

A [referência independente](src/referencia.py) ordena todos os pares de distância e ID usando inteiros. Verifica 24 bases incluindo empates, duplicatas, resíduos de blocos, k de 1 até n nas bases de até 97 linhas, a passagem de 64 para 65 blocos e as extremidades de i32. Os [testes em Axia](../../axia/testes/blocos.ax) alternam consultas ao diretório e ao índice, conferem a restauração e reutilizam as listas. A [CI](../../.github/workflows/axia-core.yml) verifica os quatro alvos e compara os executáveis no próprio executor.

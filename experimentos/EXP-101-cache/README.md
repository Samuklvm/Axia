# EXP-101 · Decidir quando reutilizar respostas L1

[Hipótese](hipotese.md) · [Resultados](conclusao.md) · [Exemplo](../../axia/matematica/README.md#seleção-automática-do-cache-l1) · [Código do Core](../../axia/rt/cache_l1.ax)

A 0.18 permite guardar a ordem dos vizinhos de até quatro projeções. Preparar os extremos de todas as coordenadas custa uma passagem pelos vetores distintos. Fazer isso para um fluxo que nunca volta à mesma região pode sair caro. A 0.19 oferece um objeto opcional que adia essa passagem e decide em cada lote se usa a fila.

## O que a amostra permite concluir

Sejam A a caixa dos representantes e B a caixa de toda a base. Em cada eixo, o intervalo de A está contido no de B. Limitar uma coordenada primeiro a B e depois a A dá o mesmo valor que limitá-la diretamente a A. Assim, se duas consultas têm projeções diferentes em A, também serão diferentes em B. Se coincidirem em A, ainda podem divergir em B.

O Core conta repetições entre as seis primeiras e as seis últimas consultas, desconsiderando uma repetição literal em relação à ocorrência anterior da projeção. Para entender por que a contagem da caixa pequena serve de teto, agrupe as consultas pela projeção completa. Em cada grupo, elimine as repetições idênticas consecutivas. Um grupo com t ocorrências restantes contribui t − 1 pontos. Ao juntar grupos para a caixa menor, consultas de grupos diferentes são sempre distintas, então a intercalação não elimina nenhuma das t ocorrências restantes. A soma dos pontos pode aumentar. Essa propriedade diz respeito apenas às 12 consultas examinadas.

O limiar de quatro pontos é uma heurística. Quando ele é atingido com limites parciais, a Axia termina de calcular B e repete o teste. Somente B alimenta as quatro vagas, segundo a [identidade de distância do EXP-100](../EXP-100-regioes/README.md#por-que-vale-para-todos-os-ids). A fila preserva respostas durante o uso do plano direto. Uma pausa evita insistir em padrões com poucas respostas úteis. Veja [regras, campos e custo de memória](../../axia/matematica/README.md#seleção-automática-do-cache-l1).

## Como repetir

A partir da raiz do repositório, obtenha o executável A do [commit anterior](https://github.com/Samuklvm/Axia/tree/92496637f6a93745c7357724a2ea442cbb5bc50c/axia/bin). Use a mesma plataforma para A e B. No exemplo, o binário A está em `anterior/bancada`. O diretório de destino da coleta deve ser novo.

```sh
src=experimentos/EXP-101-cache/src
axia/bin/linux-x64/axia build "$src/admissao.ax" -o admissao
./admissao | python3 -B "$src/ordem.py"
python3 -B "$src/comparar_cache.py" anterior/bancada axia/bin/linux-x64/bancada coleta
python3 -B "$src/comparar_cache.py" coleta
python3 -B "$src/cache_l1.py" < coleta/02_B.txt
```

O verificador de ordem lê apenas a saída do programa pela entrada padrão. No Windows, use os binários `.exe` correspondentes e compile com `-o admissao.exe`. Para a última linha, use `Get-Content -Raw -Encoding utf8 coleta/02_B.txt | python -B experimentos/EXP-101-cache/src/cache_l1.py`. A execução nativa normal de `bancada` dispensa Python.

O comparador identifica os binários por SHA-256 e alterna oito processos na ordem ABBABAAB. Confere as regiões nas duas versões e os controles comuns. Em B cada um dos sete perfis tem 24 lotes de 64 consultas com k = 10. A ordem das quatro vias percorre todas as 24 permutações. Os tempos incluem o mesmo preparo inicial do plano mais cada reserva específica e seus lotes. O índice de 2.048 vetores e a referência bruta são externos ao cronômetro. A preparação extra do automático vem por último, uma possível vantagem de aquecimento. A primeira construção integral, quando necessária, está no tempo do lote.

Cada linha `cache` do comparador informa perfil, medianas em µs do plano, LRU, proteção de retorno e automático, buscas de LRU e do automático, lotes com cache e variação do automático contra o plano. As medianas dos tempos são calculadas antes da divisão. O verificador lê cada decisão e total, recompõe a fila e testa se adulterações em 13 campos são recusadas. A CI preserva os oito relatórios e metadados de cada plataforma.

## Casos que contrariam a amostra

- [Teste do Core](../../axia/testes/cache.ax) cobre um extremo omitido, repetição literal, empate, lote vazio, isolamento, seis regiões em quatro vagas e uma retomada antecipada.
- [Programa em Axia](src/admissao.ax) e [ordenação em Python](src/ordem.py) variam nove tamanhos de base, três escolhas de k, oito fases e cinco tamanhos de lote. A fase 3 esconde repetições no meio. A fase 5 repete projeções nas pontas e deixa o centro disperso.
- [Verificador dos relatórios](src/cache_l1.py) usa as sequências do EXP-100. Nesses sete cenários as consultas originais são distintas, de modo que basta contar chaves distintas na amostra para obter os pontos.

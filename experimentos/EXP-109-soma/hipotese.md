# EXP-109 · Soma exata de valores binary64 finitos

Para qualquer `Lista[Real]` de valores finitos que caiba no Core, a Axia
pode acumular o total exato dos valores armazenados em um espaço fixo e
arredondá-lo uma única vez para o binary64 mais próximo. Em caso de empate,
vence o valor com o último bit da mantissa igual a zero. A ordem dos termos
deve preservar tanto o total exato quanto os bits do resultado arredondado.

Um caso decisivo é `[2^53, 1, 1, -2^53]`. Ao arredondar cada adição para
binary64, cada unidade pode desaparecer e o resultado fica em zero. A soma
proposta deve devolver 2, mesmo quando as parcelas pequenas aparecem entre
as grandes.

## Critérios de verificação

Os critérios abaixo descrevem o ensaio exploratório já executado no Windows
x64 e a replicação prevista nos demais destinos.

1. Conferir o sinal e todos os 71 dígitos do total com a [referência em
   Python](src/referencia.py). A referência compara a soma em inteiros de
   precisão arbitrária com a soma racional de `Fraction.from_float`.
2. Exigir igualdade de todos os 64 bits com uma única conversão da fração
   exata para `float`. A lista vazia e todo total exato nulo devem dar +0.
3. Cobrir os 2.047 campos de expoente finitos, os dois sinais, subnormais,
   empates, transporte ao próximo expoente, permutações e cancelamento
   após totais parciais acima da faixa de binary64.
4. Preservar o total em partes se o arredondamento final exceder a faixa
   finita. Exigir erro na chamada escalar nesse caso e nas duas chamadas
   de soma se qualquer entrada for infinita ou NaN.
5. Comparar os executáveis dos exemplos em português e inglês no mesmo
   destino. Conferir que somas escalares posteriores preservam a lista de
   partes já devolvida ao programa.

## Reprodução

Na raiz do repositório, indique o compilador do destino. O gerador usa
semente 109 e processa até 256 casos por lote.

```powershell
python -B experimentos/EXP-109-soma/src/referencia.py axia/bin/windows-x64/axia.exe
```

A opção `--somente-python` confere apenas a consistência das duas
referências. Para verificar a Axia, execute o comando com o compilador.
O [teste nativo](../../axia/testes/somas.ax) exercita também o uso da
lista devolvida. A hipótese se restringe à soma dos termos já representados
em binary64. Erros cometidos ao produzir esses termos ficam fora do ensaio.

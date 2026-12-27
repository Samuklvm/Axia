# EXP-090 · Faixas horizontais

[Hipótese e metas](hipotese.md) · [Medições](conclusao.md) · [Fonte da bancada](../../axia/matematica/bancada_grade.ax)

O plano X aplica diferenças ao longo de cada linha, soma nas bordas e recupera as células com prefixos. A versão 0.8.1 mantém as transformações e troca o laço de atualização das bordas. Antes, o programa chamava uma função por linha de cada retângulo. Agora, o [emissor nativo](../../axia/alvo.ax) recebe o lote validado pelo [runtime](../../axia/rt/incidencia.ax). Cada retângulo calcula a posição inicial e a distância até sua borda direita uma vez. A cada linha, os endereços avançam uma largura de grade.

Em um intervalo horizontal `[x,a)` de uma grade de largura `w`, a diferença recebe `+delta` em `x` e, se `a < w`, recebe `−delta` em `a`. O prefixo adiciona o valor exatamente nas posições desejadas. Se `a == w`, a segunda escrita atingiria outra linha ou sairia da grade e portanto é omitida. Intervalos vazios e valores nulos são ignorados após a validação. A operação segue a aritmética i64 modular. Não há tabela auxiliar nem restrição a uma dimensão específica.

## Reproduzir

Use a bancada nativa da [0.8.0-dev](https://github.com/Samuklvm/Axia/tree/6184054f3e4a07d150f8a6432342de03b96fc397/axia/bin) como A e a [bancada atual](../../axia/bin) como B. A partir da raiz, no Linux x64, com A salva como `/tmp/bancada-080` e permissão de execução, rode o comando abaixo. No Windows x64, use os caminhos dos dois arquivos `bancada.exe` e retire `taskset -c 0`.

```sh
taskset -c 0 python -B experimentos/EXP-090-faixas/src/comparar.py /tmp/bancada-080 axia/bin/linux-x64/bancada /tmp/medicao-090
```

O [comparador](src/comparar.py) exige um diretório novo, confere o SHA-256 da referência e roda oito processos na ordem ABBA BAAB. O programa lança cada processo em sua própria pasta temporária e verifica versão, somas, planos, rodadas e medianas. O CSV guarda os 320 registros de grades, e o JSON identifica as duas bancadas. As entradas têm fórmulas fixas. Cada forma inclui aquecimento e dez rodadas com ordem rotativa e invertida dos cinco métodos. O teste nativo [faixas.ax](../../axia/testes/faixas.ax) verifica separadamente casos de borda e sobreposição, com atualização repetida.

Para um teste rápido, execute a bancada sem argumentos em uma pasta gravável. A linha `grade_resumo 64 1` do TXT compara os dois métodos daquela execução. Uma comparação entre versões exige também o controle A.

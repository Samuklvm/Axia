# EXP-082 · Índice Q16 reutilizável

As rodadas 03 e 04 comparam a busca integral da v5 com o índice preparado. Ambas usam a mesma DLL e os mesmos parâmetros. Os arquivos das rodadas 01 e 02 permanecem como registro da primeira tentativa. A API é opcional. A preparação faz uma cópia dos vetores e é cobrada separadamente.

## Hipótese

A consulta tem 32 coordenadas. Ao colocar em posições adjacentes os mesmos oito bytes de vários candidatos, a soma de diferenças absolutas já produz uma parcela por candidato. Uma instrução SSE2 avalia dois candidatos e uma AVX2 avalia quatro. A rotina reúne as parcelas em blocos de oito ou dezesseis candidatos, respectivamente. Um caminho em C cobre as demais arquiteturas.

O preparo agrupa linhas idênticas depois de comparar os 128 bytes originais. Uma colisão por si só nunca une linhas. Após 12 sondagens, a linha pode formar outro grupo. Cada representante mantém uma lista crescente dos IDs originais. Linhas repetidas ainda podem ocupar todas as posições do resultado.

A [prova do limite inferior](hipotese.md) continua válida. Para uma soma S dos códigos e a distância D do último colocado, mantém-se o candidato se S for menor que 33 + piso(D / 1024). Isso inclui empates no limite, pois os grupos podem ser processados fora da ordem global dos IDs. O corte de cada bloco usa a distância ao fim do bloco anterior. Ela só pode diminuir. Cada inserção compara o par (distância exata, ID original), nessa ordem. Um bloco parcial só lê o preenchimento do próprio buffer e ignora as posições excedentes.

## Critérios e reprodução

- Conferir todas as posições dos dez IDs e respectivas distâncias com a varredura v5 e o controle int64. Exigir zero divergência nas 64 consultas do exemplo e em 2.048 consultas com ruído. Repetir a verificação com as linhas distintas, mantendo a ordem de primeira ocorrência.
- Medir os quatro perfis Zig e GCC com e sem AVX2. Em cada perfil, exigir economia mínima de 10% na mediana por consulta em lote, p95 individual até 5% acima da referência e pelo menos 50% das distâncias integrais evitadas no índice de 2.600 linhas. A medição sem duplicatas é um controle adicional.
- Rodada 03 com a semente original 910247. Rodada 04 com outra amostra, semente 428117 e perfis em ordem inversa. O piloto de desenvolvimento usou 871354. As duas rodadas compartilham o índice e os 64 casos do exemplo.
- Após duas passagens de aquecimento, alternar a ordem dos métodos em 16 pares de lotes. Para a latência individual, preparar as entradas e saídas antes de cronometrar a chamada Python/ctypes dos dois métodos. Há uma nova preparação dos ponteiros em relação às rodadas anteriores. Calcular os ganhos relativos dentro de cada arquivo.
- Medir 17 preparos após um aquecimento. O ponto de equilíbrio estimado é o custo mediano do preparo dividido pela redução de tempo por consulta em lote, arredondado para cima quando há ganho. Não inclui a codificação R8. Registrar a memória dos buffers persistentes, excluindo o espaço temporário da construção e os objetos Python.

Com as [dependências do observador](hipotese.md), na raiz do repositório, execute os testes e uma combinação por arquivo novo. Para comparar GCC, use `--cc gcc`. Para desativar AVX2 em x86-64, acrescente `--portatil`.

~~~sh
python -m pytest -q experimentos/EXP-002c-microkernel-nativo/src/test_prepared_topk.py axia_lang/tests/test_prepared_cortex.py
python experimentos/EXP-082-observacao-topk/src/preparado.py --revisao "$(git rev-parse HEAD)" --seed 910247 --saida medicao.json
~~~

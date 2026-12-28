# EXP-096 · Busca exata com filtro de bytes

[Critérios e pilotos](hipotese.md) · [Resultados](conclusao.md) · [Exemplo em Axia](../../axia/matematica/README.md#filtro-de-bytes)

Na carga Q16 do [EXP-095](../EXP-095-blocos/conclusao.md), os raios se sobrepõem e a busca por blocos conserva todas as linhas. O novo objeto opcional `FiltroL1` usa os mesmos vetores originais e examina um resumo de 32 bytes por ID. A preparação e o controle dos lotes estão em [Axia](../../axia/rt/filtro_l1.ax). A rotina vetorial é emitida pelo [compilador](../../axia/alvo.ax). As fontes das instruções estão em [x64](src/filtro-x64.s) e [ARM64](src/filtro-arm64.s). A instalação continua independente de montador externo.

## Por que o corte conserva os IDs

Fixe a origem inteira m e o passo inteiro positivo s. Para cada coordenada x, o código é o piso de (x − m) / s limitado ao intervalo de 0 a 255. A divisão com truncamento usada no Core dá o mesmo resultado depois da saturação, inclusive abaixo de m. O passo é 1 + piso de (máximo − mínimo) / 256.

Sem saturação, a diferença de duas coordenadas é a diferença dos códigos multiplicada por s, mais a diferença dos restos. Os restos variam de 0 a s − 1. Saturar os códigos só pode diminuir sua diferença absoluta. Para a soma D das 32 diferenças absolutas entre bytes, vale

$$d_1(x,q) \ge sD - 32(s-1).$$

O limite pode ser negativo. A comparação usa i64 com sinal. Os IDs são visitados em ordem crescente. Depois que k posições estiverem preenchidas, se o limite for maior ou igual à pior distância aceita, o candidato perde por distância ou por ID. Para todos os demais, o núcleo avalia as coordenadas originais. O limite nunca define a posição de um vizinho.

A via rápida aceita coordenadas inteiras de 27 bits com sinal. A distância completa máxima é 32 × (2²⁷ − 1) = 4.294.967.264, representável sem sinal em 32 bits. O filtro usa SSE2 em x64 e Advanced SIMD em ARM64. Com menos de 16 linhas, com k igual ao total ou com uma base ou consulta fora da faixa rápida, o índice padrão mantém o contrato i32.

## Escolha da escala e custo

Com pelo menos 16 linhas distintas, o preparo também testa o segundo menor mínimo e o segundo maior máximo por linha distinta. Se a largura inteira total exceder quatro vezes a interna, o filtro usa a faixa interna e satura as pontas. O vetor original permanece disponível para a distância exata.

Para passo maior que 1, quando mais de 75% das linhas têm o mesmo código, o preparo desativa o filtro. O cancelamento de pares distintos encontra o único candidato possível a essa maioria. Uma nova contagem confirma a fração. O teste reduz trabalho inútil em algumas distribuições e não garante ganho em qualquer base. O perfil zero registra uso do plano padrão. Nessa situação, zero distâncias no filtro não significa zero distâncias na busca.

O objeto compartilha o índice. São 32 bytes de cabeçalho, 32 bytes de consulta temporária e 32 bytes por ID, inclusive duplicatas. A memória permanece alocada se o teste de maioria desativar o filtro. Para uma base pequena ou fora da faixa o objeto guarda apenas o cabeçalho. Uma chamada em lote usa a área fornecida e verifica que a posição do alocador não mudou. Não compartilhe o mesmo filtro entre buscas simultâneas.

## Reprodução

Na raiz em Linux x64, com Python apenas para a auditoria externa, execute os comandos abaixo. O segundo teste também usa NumPy. O diretório de comparação precisa ser novo e a referência precisa conter os binários da [0.13](https://github.com/Samuklvm/Axia/tree/423cae77fe04cbe5175143ae0ffc2967e51f5bc4/axia/bin).

```sh
s=experimentos/EXP-096-filtro/src
python3 -B "$s/referencia.py" axia/bin/linux-x64/axia
python3 -B "$s/referencia_modelo.py"
python3 -B "$s/comparar.py" ../referencia-013/axia/bin/linux-x64/bancada axia/bin/linux-x64/bancada medicao
python3 -B "$s/comparar.py" medicao
```

O primeiro teste compila casos gerados e confronta 648 perfis e 7.896 IDs em 17 bases com a ordenação integral em Python. A referência recalcula o limite coordenada a coordenada, guarda também as distâncias dos candidatos excluídos e testa a ordem de desempate. Inclui os dois extremos de i32, 15 e 16 linhas, passo unitário, saturação, k igual a n, repetições e o limiar de 75%. O segundo teste reconstrói os dados com o [modelo independente](../EXP-089-cortex/src/conferir.py) e confere os cinco perfis da bancada. Os [testes do Core](../../axia/testes/filtro.ax) também comparam o lote com a referência bruta e conferem a restauração da base.

A [integração contínua](../../.github/workflows/axia-core.yml) realiza a verificação nativa nos quatro alvos, recalcula os diagnósticos das tentativas automáticas e forçadas e compara os executáveis de hashes fixados. Os oito arquivos de cada comparação e os metadados ficam no diretório escolhido. O comparador verifica integridade e expõe as diferenças de tempo. A revisão das variações de desempenho é separada do controle automático de correção.

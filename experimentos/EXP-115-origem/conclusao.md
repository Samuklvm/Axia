# EXP-115 · Resultados da origem compacta

No piloto Windows x64 do Core 0.26, os dados de origem ocupariam **528.848 bytes** no esquema anterior e passaram a **264.640 bytes** no novo, para a mesma sequência de 33.053 tokens e 27 leituras de arquivo. A economia lógica foi de **264.208 bytes**, ou **49,96%**. As contagens vieram de uma cópia instrumentada do compilador. Os tamanhos resultam da largura de cada entrada.

| Fontes do compilador no piloto | Tokens | Leituras | Esquema anterior | Esquema novo | Redução |
|---|---:|---:|---:|---:|---:|
| 0.25 com apenas a mudança de origem | 30.905 | 26 | 494.480 B | 247.448 B | 49,96% |
| 0.26 com as mudanças combinadas | 33.053 | 27 | 528.848 B | 264.640 B | 49,96% |

Cada linha compara os dois esquemas sobre os mesmos tokens. As contagens mudam entre linhas porque a 0.26 incorpora outras modificações à biblioteca, incluindo um módulo adicional. A sonda imprime os totais de cada execução para que mudanças no runtime ou no sistema operacional não dependam de contagens fixas do piloto.

## Por que a codificação preserva a origem

O [leitor](../../axia/leitura.ax) guarda o caminho uma vez no início de cada chamada a `lex`. Para um arquivo de índice `f` e uma linha `l`, grava `f × 2³¹ + l` na coluna inteira. A verificação de tamanho garante que mesmo uma quebra de linha por byte deixa `l < 2³¹`. O índice também precisa ser menor que `2³¹`. Assim, o código fica abaixo de `2⁶²` e cabe em um inteiro com sinal de 64 bits. A divisão e o resto por `2³¹` recuperam os dois campos sem ambiguidade.

Os [diagnósticos](../../axia/estado.ax), as importações e a [leitura dos arquivos embutidos](../../axia/expressoes.ax) recuperam a origem do token correspondente. O [compilador](../../axia/axia.ax) conserva a base da fonte principal para o marcador final, mesmo quando a última leitura pertence a um módulo importado.

## Verificação e limites

O [verificador](src/verificar.py) conferiu as 92 origens do exemplo, a saída das três pastas, oito diagnósticos e o limite de módulos. Os testes passaram tanto com a mudança isolada quanto com a cópia combinada. As duas últimas gerações de cada compilador coincidiram byte a byte no Windows x64.

Para esse exemplo, cada variante produziu os mesmos bytes que a 0.25 em Linux x64, Linux ARM64, Windows x64 e Windows ARM64. O piloto executou nativamente apenas a imagem Windows x64. A comparação das demais imagens foi por compilação cruzada. A igualdade vale para o programa verificado e não se estende a programas que usem outras rotinas modificadas.

O ganho cresce com a razão entre tokens e leituras. Se houver tantos arquivos lidos quanto tokens, a economia lógica é zero. Muitos arquivos vazios podem inverter a vantagem. O teste não mediu tempo de compilação, memória residente nem o efeito das reservas da arena.

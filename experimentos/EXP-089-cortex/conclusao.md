# EXP-089 · O custo de preservar cada posição

O [programa de índice L1](../../axia_lang/examples/cortex_indice_l1.ax) rodou em Linux x64 no Core 0.8.0-dev com o fonte da [revisão 0.7](https://github.com/Samuklvm/Axia/blob/da94f521509a44189eadf87917af1942b5847dd8/axia_lang/examples/cortex_indice_l1.ax) intacto. A execução produziu `{"consultas":64}`. Os metadados de diretório e programa do interpretador são específicos do ambiente anterior.

## Correção

- A entrada Q16, a saída após oito passos e a reconstrução do índice coincidiram componente a componente com a referência NumPy. São 16.384 valores por matriz. A codificação coincidiu também com o kernel C v5 do EXP-002c.
- As sementes 2026, 42 e 75 resultaram em 192 consultas e 1.920 IDs iguais aos da ordenação independente. O teste cobre os vetores de consulta antes e depois da codificação.
- O [teste nativo](../../axia/testes/cortex.ax) inclui colisões de balde, repetições intercaladas, empates, extremos de i32, mutação da matriz original e todos os valores válidos de k em bases pequenas.
- Na verificação local, a compilação de 67 programas do conjunto anterior gerou os mesmos bytes para os quatro destinos, totalizando 268 comparações. O conjunto inclui o fonte antigo da bancada. As novas funções só entram no executável que usa essas funções.

## Memória do índice

A referência contígua de 512 × 32 usa 131.072 bytes em i64 e 65.536 bytes em i32, sem cabeçalhos. A segunda comparação isola o efeito que resta depois de representar cada coordenada com 32 bits.

| Base | Linhas distintas | Índice em bytes | Variação contra i64 | Variação contra i32 |
|---|---:|---:|---:|---:|
| Exemplo original | 384 | 57.368 | −56,23% | −12,46% |
| Controle sem repetições | 512 | 73.752 | −43,73% | +12,54% |

O exemplo original repete uma linha a cada quatro. No controle substituímos a primeira coordenada pelo ID da linha para retirar repetições. O [piloto](resultados/run_01/pilotos.csv) com tabelas de 64 bits ocupou 65.560 bytes no exemplo, 24 a mais que a referência i32. A versão final usa IDs de 32 bits e reutiliza espaço de construção para as distâncias.

Os números incluem o cabeçalho, as quatro tabelas e os valores do índice. A matriz de origem continua alocada. A distribuição do Core retém as listas e os resultados das consultas até o encerramento do processo. **Não medimos queda de RAM total ou de pico de memória.**

## Tempo para consultar a base

Uma thread, Linux x64 virtualizado. Cada sessão fez um aquecimento e seis rodadas alternando a ordem das buscas. A tabela mostra medianas de 18 medições em µs por lote de 64 consultas, cada uma com dez resultados. A última coluna de tempo toma a mediana das somas por rodada.

| Base | Construir | Direta | Preparada | Construir e consultar | Direta / preparada |
|---|---:|---:|---:|---:|---:|
| Exemplo original | 238,5 | 4.547 | 1.949 | 2.193 | 2,33× |
| Sem repetições | 280,5 | 4.238 | 2.436,5 | 2.744 | 1,74× |

A busca preparada venceu a direta nas 18 rodadas de cada base. A direta verifica os limites das coordenadas da matriz em cada consulta. A preparada valida a matriz na construção e acessa linhas compactas. As duas validam a consulta. Por isso o ganho reúne validação, disposição dos dados e reaproveitamento de distâncias. A referência cronometrada é a busca direta no mesmo Core. O kernel C anterior serve de controle numérico e não participa da comparação de tempo.

## Do programa inteiro à medição de energia

Em oito processos alternados por tamanho, contando inicialização, geração de dados, codificação, consultas, checagem e saída, as medianas foram de 29,12 para 26,41 ms com [um lote](resultados/run_01/carga1.json) e de 577,11 para 292,29 ms com [128 lotes](resultados/run_01/carga128.json). São quatro amostras por método. A carga de um lote concentra parte do tempo no preparo comum.

O ambiente não disponibilizou um contador físico. **A energia ficou sem medição** e os registros trazem valores nulos. A [próxima comparação](README.md#energia-por-tarefa) exige leituras instrumentadas e controle de repouso. A recuperação lógica das coordenadas demonstra uma propriedade da representação. O mecanismo físico que executa o programa ainda precisa ser medido.

[Hipóteses](hipotese.md) · [Rodadas completas](resultados/run_01/buscas.csv) · [Metadados](resultados/run_01/metadados.json) · [Reprodução](README.md)

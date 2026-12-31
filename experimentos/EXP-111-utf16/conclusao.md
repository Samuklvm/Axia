# EXP-111 · Quanto espaço foi poupado na conversão de caminhos

Em Windows x64 e ARM64, a soma das reservas de 60 conversões caiu de **10.208 para 5.536 bytes**, uma redução de **45,77%**. Antes do arredondamento individual de oito bytes, os pedidos somaram 9.960 e 5.316 bytes, respectivamente. A economia ultrapassou 50% no grupo de ideogramas. O grupo ASCII conservou o mesmo tamanho.

| Nome do diretório | Reserva anterior (B) | Reserva nova (B) | Economia |
|---|---:|---:|---:|
| 24 letras ASCII | 1.008 | 1.008 | 0,00% |
| 24 letras ç | 1.872 | 1.008 | 46,15% |
| 24 ideogramas 漢 | 2.736 | 1.008 | 63,16% |
| 24 caracteres suplementares 🧭 | 3.600 | 1.872 | 48,00% |
| ação 測試 🛰 | 784 | 496 | 36,73% |
| ç | 208 | 144 | 30,77% |
| **Total** | **10.208** | **5.536** | **45,77%** |

Cada linha inclui duas operações no diretório e oito em `nome/nome.dat`. No grupo de ideogramas, o nome do diretório ocupa 72 bytes em UTF-8 e 24 unidades em UTF-16. Com o NUL e o arredondamento, a reserva cai de 152 para 56 bytes. Para o caminho do arquivo, cai de 304 para 112 bytes. As duas parcelas dão `2 × 56 + 8 × 112 = 1.008` bytes com a nova conversão.

O [verificador](src/verificar.py) conferiu os nomes e o conteúdo final dos arquivos no Windows x64. A criação exclusiva preservou o arquivo já existente. As quatro entradas inválidas terminaram com código 74. Na replicação em ARM64, o resultado por grupo coincidiu com o de x64. Linux x64 e ARM64 passaram nos controles dos nomes em bytes, sem conversão para UTF-16.

O cálculo usa duas chamadas a `MultiByteToWideChar`. A primeira determina a capacidade necessária e a segunda verifica se a escrita devolve a mesma quantidade. Ambas usam UTF-8, validação estrita e a convenção de terminar no primeiro NUL. [Documentação da Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-multibytetowidechar)

O custo de uma chamada adicional por caminho não foi cronometrado. Os números representam reservas da arena durante a conversão. O consumo total de RAM depende também da quantidade de páginas reservadas e das demais alocações. A guarda de entradas de pelo menos 512 MiB foi revista pela fórmula, sem alocar uma entrada desse tamanho.

[Critérios e reprodução](hipotese.md)

[Registros e saídas por plataforma](resultados/run_01/metadados.json) · [Execução no GitHub Actions](https://github.com/Samuklvm/Axia/actions/runs/52896380323)

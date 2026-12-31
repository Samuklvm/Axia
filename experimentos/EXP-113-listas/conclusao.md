# EXP-113 · Resultados

No Windows x64, a lista de 4.092 inteiros passou de 65.176 para 32.760 bytes ocupados na arena, uma queda de 49,74%. O endereço da tabela deixou de mudar nas nove expansões após a primeira reserva. Duas listas intercaladas de 252 inteiros consumiram a mesma quantidade de espaço nas duas versões.

| Cenário | Medida | 0.25 | Crescimento local |
|---|---|---:|---:|
| Lista isolada | Total com cabeçalho | 65.176 B | 32.760 B |
| Duas listas intercaladas | Total com cabeçalhos | 7.728 B | 7.728 B |
| Uma alocação entre as expansões | Acréscimo de 4 até 13 itens | 320 B | 224 B |
| Componentes de soma f64 | Acréscimo ao anexar o 73º inteiro | 1.184 B | 608 B |
| Concatenação de três elementos | Acréscimo ao anexar o 4º inteiro | 80 B | 56 B |
| Resultado L1 com área de trabalho | Acréscimo ao anexar o 3º inteiro | 64 B | 64 B |
| Montagem de 256 escapes | Lista de partes e texto final | 8.200 B | 4.360 B |
| Exatos 64 B livres | Mudanças de endereço | 1 | 0 |
| Apenas 56 B livres | Mudanças de endereço | 1 | 1 |

Os totais de reserva vêm da diferença de cursores medida no mesmo bloco. Os dois últimos cenários registram a mudança de endereço e o espaço remanescente no bloco, pois a subtração de endereços de blocos diferentes não mede bytes reservados.

Na lista isolada, as capacidades são 4, 12, 28, 60, 124, 252, 508, 1.020, 2.044 e 4.092 posições. As nove tabelas anteriores somam 4.052 posições. Os 32.416 bytes dessas posições são também o volume de cópia inferido na referência a partir das mudanças de endereço. No caso intercalado as dez mudanças persistem, com 3.648 bytes de cópia inferidos.

A formação do token confirma os 8.200 bytes previstos no [EXP-110](../EXP-110-literais/conclusao.md) para a 0.25. Com a expansão no fim, são 24 bytes de cabeçalho, 508 posições de oito bytes e 272 bytes de texto alinhado. O ensaio reproduz só as operações da montagem do token.

O [verificador](src/verificar.py) conferiu ainda a preservação dos dados por aliases, o código de saída 70 acima do limite reduzido de 224 bytes e a aceitação do encaixe exato. A estratégia não recupera reservas abandonadas nem garante menor consumo para entradas fragmentadas. O pico de memória do processo, o tempo e a fronteira real de 1 GiB não foram medidos.

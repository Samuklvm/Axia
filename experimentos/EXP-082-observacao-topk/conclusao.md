# EXP-082 · O custo de pular distâncias na busca R8

**Decisão de integração.** Manter a busca integral como padrão. O filtro conservou todas as respostas e atingiu a meta de velocidade nas duas execuções com Zig e AVX2. GCC e o perfil sem AVX2 ficaram abaixo do critério. O [observador](src/observar.py) é opcional e usa uma cópia das entradas do programa. Nenhum retorno do aplicativo é substituído.

## O que foi observado

O [exemplo do córtex](../../axia_lang/examples/cortex_top10_l1.ax) executou 64 buscas com os pesos da EXP-002c e oito passos discretos. O observador guardou os vetores Q16 e os IDs produzidos pelo programa. Para ampliar o teste, foram criadas mais 2.048 consultas, com ruído antes da codificação. Os três perfis usaram o mesmo índice de 2.600 vetores e os mesmos dados em ambas as rodadas.

| Conjunto | Consultas | Distâncias integrais | Distâncias recalculadas pelo filtro | Fração evitada |
|---|---:|---:|---:|---:|
| Exemplo Axia | 64 | 166.400 | 9.153 | 94,5% |
| Perturbações | 2.048 | 5.324.800 | 278.523 | 94,8% |

Em todas as 2.112 consultas por perfil, a lista dos dez IDs e as dez distâncias coincidiu com a varredura v5 e com o cálculo int64 independente, incluindo a ordem dos empates. Nos 64 casos originais, os IDs também coincidiram com a saída capturada. As repetições medem a mesma amostra. Os códigos de bytes ainda precisam ser examinados para decidir se a distância completa pode ser descartada.

## Medidas por perfil

As duas colunas de tempo mostram a mediana por consulta em lotes de 2.048 vetores perturbados. A última coluna mede a mudança do percentil 95 quando a biblioteca é chamada uma consulta de cada vez via ctypes. Um valor positivo indica uma piora. Os links levam às medidas brutas.

| Compilação e rodada | Integral em µs | Filtro em µs | Tempo em lote | p95 individual |
|---|---:|---:|---:|---:|
| [Zig com AVX2 · 01](resultados/run_01/zig_avx2.json) | 5,899 | 4,076 | −30,9% | −9,6% |
| [Zig com AVX2 · 02](resultados/run_02/zig_avx2.json) | 6,012 | 4,106 | −31,7% | −9,4% |
| [GCC com AVX2 · 01](resultados/run_01/gcc_avx2.json) | 4,634 | 4,364 | −5,8% | +7,9% |
| [GCC com AVX2 · 02](resultados/run_02/gcc_avx2.json) | 4,417 | 4,199 | −5,0% | +10,0% |
| [Zig sem AVX2 · 01](resultados/run_01/zig_portatil.json) | 10,359 | 33,833 | +226,6% | +31,0% |
| [Zig sem AVX2 · 02](resultados/run_02/zig_portatil.json) | 11,891 | 40,630 | +241,7% | +35,7% |

![Lotes e medianas na primeira rodada](resultados/run_01/tempo_por_consulta.png)

A [segunda rodada](resultados/run_02/tempo_por_consulta.png) inverteu a ordem das compilações, mantendo a semente. A ordem dos dois métodos dentro de cada perfil foi alternada nas duas rodadas. O teste usou uma máquina virtual Linux x86-64, AMD EPYC 9V45, sem controle exclusivo da CPU. Não houve execução desse experimento em Windows.

## Diagnóstico e limites

- **Zig com AVX2.** O preparo com cópia levou 94,3 e 101,8 µs. Dividido pela economia mediana por consulta, esse custo seria recuperado após aproximadamente 52 e 54 consultas, respectivamente, sob a vazão medida em lote. É uma projeção para o índice fixo. O ponto de equilíbrio de consultas unitárias precisa de outra medição.
- **GCC com AVX2.** A referência integral já foi mais rápida que a referência compilada com Zig. A diferença entre os caminhos diminuiu e o p95 individual subiu acima dos 5% permitidos nas duas rodadas. O ganho de vazão ficou abaixo dos 10% exigidos.
- **Sem AVX2.** O código portátil percorre os 32 bytes de cada linha sem o descarte vetorial de quatro candidatos por vez. Essa passagem adicional custou mais que o trabalho poupado. A grande dispersão dos tempos em lote impede atribuir toda a diferença a uma única causa. O p95 também piorou nas duas rodadas.
- **Memória.** O observador mantém uma cópia independente de 332.800 bytes do índice e 83.200 bytes de códigos, além das entradas, saídas e estruturas do processo. Qualquer mudança de índice exige novo preparo.
- **Energia.** A máquina não expôs um contador powercap. Os campos ficaram nulos. O benchmark cobre a busca após a codificação e não mede energia, FPS ou tempo total de uma sessão do Nexo.

## Reprodução e acompanhamento

O [protocolo e a prova](hipotese.md) foram publicados com o [código da medição](https://github.com/Samuklvm/Axia/tree/c26c14b351a6892352b1fe6267c4052ec751109f/experimentos/EXP-082-observacao-topk) antes da rodada 01. Os testes exploratórios usaram outra semente. Num piloto sem o descarte vetorial em grupo, o GCC chegou a gastar 3,7% mais tempo. A versão medida nesta rodada usa o descarte em grupo. O comparativo portátil confirmou em tempo de execução que a biblioteca foi compilada sem AVX2.

Os 32 testes locais cobrem as extremidades dos códigos, os empates, a mutação do índice de origem, limites de k, o contador de energia com reinício simulado e os dois caminhos de compilação. Para produzir o gráfico de uma nova pasta com os três JSON de mesmo nome, use `python src/grafico.py caminho/da/rodada` dentro desta pasta, com Matplotlib.

Antes de qualquer ativação automática, medir a busca em outras CPUs e em Windows, separar custo de preparação e latência de uso e rejeitar a troca se o perfil regredir em consultas reais. O alvo aqui é o R8. A consulta ao equilíbrio contínuo tem outra definição e precisa de uma medição própria.

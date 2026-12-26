# EXP-082 · Quando compensa preparar o índice L1?

**Em lotes de 2.048 consultas sobre o índice de 2.600 vetores, o tempo mediano por consulta caiu entre 47,7% e 78,5% nas oito medições.** O p95 individual também caiu, de 27,1% a 55,7%. O resultado vale para a etapa de busca após os oito passos de codificação Q16, numa máquina virtual Linux x86-64. As duas rodadas usam o mesmo índice e amostras diferentes de consultas com ruído.

O recurso é opcional a partir da v0.7.5. Use-o quando muitas consultas compartilham o mesmo índice. Recrie o índice preparado ao mudar os vetores ou sua ordem. Para consultas avulsas, o preparo pode custar mais do que o tempo economizado.

## Uso em Axia

~~~ax
let indice = cortex.preparar_indice_l1(vetores);
let ids = cortex.topk_l1_preparado(consulta, indice, k=10);
~~~

O [exemplo distribuído com a versão](../../axia_lang/examples/cortex_indice_l1.ax) usa 512 vetores sintéticos e confere os resultados de 64 buscas. Ele funciona no interpretador sem PyTorch. No repositório, execute `python -m axia_lang run axia_lang/examples/cortex_indice_l1.ax`. Pela API Python dos núcleos v5 e v6, use `indice = rt.prepare_topk(vetores)` e `ids, distancias = indice.search(consultas, k=10)`. Cada matriz deve ter 32 colunas inteiras, módulo até 2²⁴ e de 1 até 2²⁰ linhas. O valor de k deve estar entre 1 e o menor entre 64 e o total de linhas.

## Medições sobre o índice original

O [protocolo](protocolo_indice.md) e a [implementação medida](https://github.com/Samuklvm/Axia/tree/e06062182fc8e26485eb3e52d1c711d43bbbeb8d/experimentos/EXP-002c-microkernel-nativo/src) foram registrados antes das rodadas. Cada link da tabela abre os tempos brutos. As medianas por consulta são de 16 lotes após dois aquecimentos. O p95 inclui a chamada Python/ctypes com buffers prontos. O preparo inclui a cópia dos vetores.

| Perfil e rodada | Integral (µs) | Preparado (µs) | Redução | p95 integral → preparado (µs) | Preparo (µs) | Consultas para compensar¹ |
|---|---:|---:|---:|---:|---:|---:|
| [Zig AVX2 · 03](resultados/run_03/zig_avx2.json) | 5,895 | 2,052 | 65,2% | 7,458 → 4,066 | 61,2 | 16 |
| [Zig AVX2 · 04](resultados/run_04/zig_avx2.json) | 5,887 | 2,058 | 65,0% | 7,588 → 4,203 | 63,6 | 17 |
| [GCC AVX2 · 03](resultados/run_03/gcc_avx2.json) | 4,493 | 2,337 | 48,0% | 6,219 → 4,537 | 84,8 | 40 |
| [GCC AVX2 · 04](resultados/run_04/gcc_avx2.json) | 4,532 | 2,371 | 47,7% | 6,650 → 4,667 | 83,1 | 39 |
| [Zig SSE2 · 03](resultados/run_03/zig_portatil.json) | 11,099 | 2,691 | 75,8% | 10,582 → 4,687 | 64,3 | 8 |
| [Zig SSE2 · 04](resultados/run_04/zig_portatil.json) | 11,295 | 2,434 | 78,5% | 10,372 → 4,667 | 66,6 | 8 |
| [GCC SSE2 · 03](resultados/run_03/gcc_portatil.json) | 9,669 | 3,046 | 68,5% | 12,058 → 5,331 | 89,0 | 14 |
| [GCC SSE2 · 04](resultados/run_04/gcc_portatil.json) | 9,998 | 3,049 | 69,5% | 12,050 → 5,479 | 88,8 | 13 |

¹ Estimativa com o tempo mediano de preparo e a economia por consulta em lote. O ponto de equilíbrio em consultas individuais depende do custo de cada chamada.

O índice reúne 1.391 grupos de linhas idênticas. Os vetores completos de cada grupo são comparados antes do agrupamento. A passagem sobre os códigos, em blocos de oito ou dezesseis candidatos, poupou entre 97,04% e 97,25% das distâncias completas em relação à varredura das 2.600 linhas. Os buffers persistentes somaram 398.144 bytes, dos quais 332.800 foram a cópia original. A tabela temporária do agrupamento ocupa mais 32.768 bytes durante o preparo.

## Controle sem duplicatas

Ao manter apenas a primeira ocorrência de cada vetor, o índice encolhe e as respostas esperadas mudam. Recalculamos a referência sobre essas 1.391 linhas. A tabela mede a redução do tempo por consulta em lote em relação à varredura **do próprio índice menor**.

| Perfil | Rodada 03 | Rodada 04 |
|---|---:|---:|
| Zig AVX2 | 31,2% | 33,7% |
| GCC AVX2 | 5,5% | 5,0% |
| Zig SSE2 | 43,8% | 50,6% |
| GCC SSE2 | 38,8% | 38,3% |

A repetição de vetores explica parte importante do ganho. Com GCC e AVX2, o índice sem duplicatas ficou abaixo da meta de 10%. Índices com valores muito além da faixa dos códigos podem exigir quase todas as distâncias completas.

## Exatidão e alcance

- Em cada rodada e perfil, as 64 consultas do [programa original](../../axia_lang/examples/cortex_top10_l1.ax) e as 2.048 perturbadas coincidiram com a v5 e a referência int64 nos dez IDs, nas distâncias e na ordem dos empates. O controle sem duplicatas verificou as 2.048 perturbadas de cada rodada com as mesmas duas referências.
- As sementes das perturbações foram 910247 e 428117. A ordem dos perfis foi invertida na segunda rodada. A primeira amostra e o índice têm as mesmas assinaturas das [medições anteriores](conclusao.md).
- A VM usou AMD EPYC 9V45, afinidade de processo na CPU lógica 3 e nenhuma reserva exclusiva. O perfil SSE2 foi compilado sem AVX2 no mesmo processador. Os dados não medem CPUs antigas, o instalador Windows, energia, FPS nem o tempo de ponta a ponta do Mako ou do Nexo.
- O Windows recebe bibliotecas Q16 x64 e AVX2 para v5 e v6. O instalador testa a paridade das bibliotecas compatíveis antes de empacotar o aplicativo. A seleção da biblioteca compatível é independente da escolha de preparar o índice, que continua explícita.

# M-01D — Agendador MoE out-of-core sobre shards Q4/Q2 reais

Data: 2027-01-02
Base: `e79708bca7d15dafac741c98373070bfe177916d` (M-01C — GEMV fundido Q4/Q2 out-of-core e kernel nativo)

## Diff real no núcleo

```text
git diff --stat e79708bc
 axia/SHA256SUMS                                   |    8 +-
 axia/axia.ax                                      |    1 +
 axia/bin/linux-arm64/axia                         |  Bin 393983 -> 422671 bytes
 axia/bin/linux-x64/axia                           |  Bin 348414 -> 377030 bytes
 axia/bin/windows-arm64/axia.exe                   |  Bin 397312 -> 425984 bytes
 axia/bin/windows-x64/axia.exe                     |  Bin 352256 -> 380416 bytes
 axia/expressoes.ax                                |    1 +
 axia/rt/moe.ax                                    |  768 ++++++
 axia_barriers/ledger/pending_idle_benchmarks.json |   17 +
 milestones/M-01D/REPORT.md                        |  128 +
 milestones/M-01D/base.txt                         |    1 +
 milestones/M-01D/bench.ax                         |   60 +
 milestones/M-01D/raw/type_a_evidence.json         | 2689 +++++++++++++++++++++
 milestones/M-01D/verify.py                        | 1335 ++++++++++
 14 files changed, 5004 insertions(+), 4 deletions(-)
```

Arquivos de núcleo alterados/adicionados:
- `axia/rt/moe.ax` (novo, 768 linhas): runtime do agendador MoE out-of-core. API `__moe_executar(expertes, xs, rotas, linhas, colunas, capacidade, politica, modo, lote, saida)`.
  - Valida cada shard AXQC v1 em disco (magic/versão, campos, contagem de grupos, bitmap/zeros, tamanho do payload empacotado, índices de outliers estritamente crescentes, Adler-32) antes de usá-lo; executa o mesmo GEMV fundido Q4/Q2 do M-01C (`__q_grupo_dot` alinhado + cauda escalar + correção esparsa de outliers f32/f16 + compensação de Neumaier) direto sobre o buffer do shard.
  - Cache RAM de orçamento fixo `K < E` com `K+1` buffers de `stride = ceil(max_shard/4096)*4096` bytes (um buffer extra para o prefetch em voo), tabelas de estado fixas em 4096 B via `__reservar`, políticas LRU (0) e LFU (1), contadores de hits/misses/evictions/bytes.
  - Agrupamento por lote (`lote` tokens): ordena os experts distintos do lote, executa uma vez por expert e computa todos os tokens do grupo sobre o mesmo shard; saída gravada na ordem original dos tokens em f64 (`T*linhas*8` bytes, um único objeto `__novo` com `__dados` ao fim).
  - Prefetch assíncrono real: ao terminar de carregar o expert atual e antes do GEMV, abre o próximo expert (do grupo atual ou do início do próximo lote) com `__arq_abrir(path, 1)` + `__arq_async_iniciar` (ReadFile overlapped no Windows, leitura direta no Linux) para um buffer livre; conclui com `__arq_async_concluir` + cauda síncrona, valida antes de inserir no cache e aborta pendência ao final.
  - Modos: `0` cache+agrupamento+prefetch, `1` ingênuo (recarrega o shard inteiro a cada token, sem cache/grupo/prefetch), `2` residente (todos os `E` shards na RAM, baseline de RSS), `3` cache+agrupamento sem prefetch (controle).
  - Retorno de sucesso (18 valores): `[status, tokens, hits, misses, groups, sync_loads, prefetch_started, prefetch_completed, prefetch_used, evictions, bytes_experts, bytes_x, capacity, max_shard_bytes, mode, policy, out_bytes, prefetch_pending]`; erro: `[rc]` com `-1` argumentos/rotas/dimensões, `-2` arquivo/leitura, `-3` cartucho inválido, `-4` `x` incompatível, `-5` memória, `-6` estado de prefetch.
- `axia/expressoes.ax`: builtin `sistema.moe_executar` (`SSIiiiiiis`) adicionado.
- `axia/axia.ax`: passa a embutir `rt/moe.ax` após `rt/gemv.ax`.
- `axia/bin/{linux-x64,linux-arm64,windows-x64,windows-arm64}/axia*`: seeds reconstruídos a partir do stage-2; bootstrap bit-idêntico `seed = stage1 = stage2 = d86690163586406c7a4428bb0acb1e2ece0a0b73a767356b2ecb092457aa58ce` (windows-x64). Hashes dos 4 alvos: linux-x64 `6e34e58fe9a87c75…`, linux-arm64 `27540f78d66ac8ab…`, windows-x64 `d86690163586406c…`, windows-arm64 `bf526d190173fda0…`. Os 4 binários `bancada` permaneceram byte-a-byte iguais aos versionados.
- `axia/SHA256SUMS`: hashes dos 4 compiladores atualizados; hashes dos 4 `bancada` inalterados.
- `axia_barriers/ledger/pending_idle_benchmarks.json`: entrada formal `M-01D-type-b-moe` em `AWAITING_IDLE_BENCHMARK`.
- `milestones/M-01D/*`: `bench.ax` (sonda Axia `pack`/`moe`), `verify.py` (gates independentes), `raw/type_a_evidence.json` e este relatório.

## Uso em Axia

```axia
fn principais() -> Unit {
    let rc = sistema.quant_empacotar("exp_00.f32", "exp_00.axq", 4, 32, 50, falso);
    imprimir("PACK", rc);
    let expertes = ["exp_00.axq", "exp_01.axq", "exp_02.axq", "exp_03.axq"];
    let xs = ["x_000.f32", "x_001.f32"];
    let rotas = [2, 0, 1, 0, 2];
    // modo 0 = cache + agrupamento + prefetch; politica 0=LRU, 1=LFU
    let r = sistema.moe_executar(expertes, xs, rotas, 3072, 1536, 2, 0, 0, 3, "y.f64");
    se lista_tamanho(r) == 18 {
        imprimir("MOE", lista_obter(r, 0), lista_obter(r, 2), lista_obter(r, 3), lista_obter(r, 4), lista_obter(r, 9));
    }
}
```

A lista de experts precisa ter `E > 1` (até 64); cada rota em `[0, E)`; `xs` tem exatamente `T` caminhos de vetores f32 com `colunas*4` bytes; `0 < capacidade < E`; `lote >= 1`; `modo` em `{0,1,2,3}`; `politica` em `{0,1}`. A saída é um arquivo de `T*linhas*8` bytes f64 na ordem original dos tokens.

## Verificação real (Type A determinístico)

Comando executado via `safe_runner.py`:

```text
python -B axia_barriers/tools/safe_runner.py --cwd D:\Axia\projeto --timeout 600 --label m01d-final -- python -B milestones/M-01D/verify.py --repo D:\Axia\projeto --axia axia\bin\windows-x64\axia.exe --out milestones\M-01D\raw\type_a_evidence.json
```

Resultado real do runner: `status=OK`, `exit=0`, `elapsed=81.2329s`, `max_rss=179.5 MiB`, `min_avail=672.7 MiB`. Evidência bruta: `milestones/M-01D/raw/type_a_evidence.json` (`status: PASS`, `generated_at: 2027-01-02T18:15:35Z`), todos os 7 gates obrigatórios com `passed: true`.

### Corpus real de especialistas

16 shards AXQC v1 reais empacotados pelo próprio runtime Axia (`sistema.quant_empacotar`) a partir de matrizes `3072×1536` Student-t df=3 (escala 0,02) com 96 outliers isolados de magnitude 8..40 (seed 20270110+e):

| Shards | Bits/Grupo | Outliers | Tamanho de cada shard (B) | Outliers por shard |
| --- | --- | --- | ---: | ---: |
| 0,4,8,12 | Q4 G32 FP32 | 0,5% | 3.156.424 | 23.593 |
| 1,5,9,13 | Q4 G32 FP16 | 0,5% | 3.109.238 | 23.593 |
| 2,6,10,14 | Q2 G64 FP32 | 0,5% | 1.672.648 | 23.593 |
| 3,7,11,15 | Q2 G64 FP16 | 0,5% | 1.625.462 | 23.593 |

Soma dos shards: `38.255.088 B`; total de pesos `16 × 4.718.592 = 75.497.472`; maior shard `3.156.424 B`, stride do buffer `3.158.016 B`. Todos os 16 cartuchos foram reabertos e revalidados de forma independente (cabeçalho, checksum Adler-32, tamanho) pelo `verify.py`.

### Workload principal, cache, prefetch e I/O

`E=16`, `K=4`, `T=160` tokens (`128` Zipf s=1,35 seed 20270106 + rajada de `16` tokens no expert 0 + varredura `0..15`), `lote=6`, vetores `x` f32 determinísticos (seed 20270200+t). O I/O foi medido externamente pelo processo (`GetProcessIoCounters` sobre o handle do filho após saída, com amostragem de RSS a cada 2 ms; `safe_runner` como camada externa).

| Braço | Modo/Pol | Hits/Misses | Grupos | Loads | Tempo (ms) | Read proc. (B) | Write proc. (B) | RSS pico (B) | Swap Δ (B) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cache LRU + prefetch | 0/LRU | 50/110 | 109 | 85 | 2.439,951 | 213.843.915 | 3.932.251 | 25.706.496 | -192.512 |
| cache LFU + prefetch | 0/LFU | 70/90 | 109 | 74 | 2.118,525 | 190.757.529 | 3.932.250 | 25.702.400 | -4.096 |
| cache LRU sem prefetch | 3/LRU | 50/110 | 109 | 85 | 2.556.165 | 213.843.915 | 3.932.248 | 22.564.864 | 0 |
| ingênuo reload/token | 1/LRU | 0/160 | 160 | 160 | 3.836.606 | 437.950.531 | 3.932.247 | 13.197.312 | -12.288 |
| residente todos E | 2/LRU | 0/160 | 160 | 16 | 1.554.340 | 39.247.897 | 3.932.245 | 48.537.600 | -12.288 |

- **Cache**: orçamento fixo `(K+1)*stride = 15.790.080 B` e `K=4 < E=16`. LRU: 50 hits (31,25%), 110 misses, 81 evictions, 85 carregamentos; LFU: 70 hits (43,75%), 90 misses, 70 evictions, 74 carregamentos. Agrupamento reduziu 160 tokens para 109 grupos (fator 1,468×).
- **Prefetch**: 84 prefetches iniciados, 84 concluídos, 84 usados diretamente na miss seguinte, 84 retornos `IO_PENDING` assíncronos reais; modo 3 iniciou 0. Medianas de 5 amostras alternadas: com prefetch `2.150,005 ms` `[2439,951; 2150,005; 2147,101; 2103,338; 2164,451]`, sem prefetch `2.553,073 ms` `[2556,165; 2553,073; 2565,855; 2545,247; 2531,499]` → ganho `1,187×`. Leituras de experts são idênticas com e sem prefetch (`212.851.106 B` internos).
- **I/O real do processo**: LRU+prefetch leu `213.843.915 B` vs ingênuo `437.950.531 B` → redução de `2,048×` (conta interna `212.851.106 + 983.040 = 213.834.146 B`, coerente; diferença de ~10 KB é imagem/DLLs do processo). Escritas do processo `~3.932.251 B` (saída de 3.932.160 B + metadados). Tempo total `1,572×` menor que o ingênuo; RSS pico do cache é `1,888×` menor que o residente `E` (`48.537.600 B`) e o pagefile commit pico do processo foi `23.142.400 B`.
- **Roteamento**: Zipf concentrou 58/160 tokens (36,25%) no expert 0 (`[58,18,12,8,4,12,4,4,9,3,2,5,5,7,7,2]`); rajada contígua de 16 tokens no expert 0 e varredura contígua `0..15` verificadas. Todos os braços produziram saída bit-idêntica (`sha256 492bde91938e…`).

### Referências numéricas independentes

- NumPy FP64 sobre os pesos dequantizados em chunks (16 experts × tokens roteados) e sobre os casos adversarial e de varredura: `183` entradas finitas não negativas em `numeric.errors`; maior erro absoluto `4,973799150320701e-14` (limite `1e-6`).
- `mpmath` com `mp.dps=120` em 4 pares (token, linha) cobrindo Q4 G32 FP32/FP16 e Q2 G64 FP32/FP16: erros absolutos `5,96e-17`, `8,70e-17`, `1,39e-17`, `5,20e-18`; mais uma linha adversarial com erro registrado em `adv_mpmath_abs`.

### Adversarial (3 casos de topo, todos `passed: true`)

1. `non_multiple_dims_zero_groups_fp16`: 3 experts `67×101` (Q4 G32 FP32 50%, Q2 G64 FP16 50%, Q4 G128 FP32 20%), com 2 blocos zerados por matriz (grupos zerados reais), 12 outliers, 10 tokens com vetor nulo; 5 braços (LRU/LFU prefetch, ingênuo, residente, sem prefetch) bit-idênticos, finitos, erro máximo `3,552713678800501e-15` vs NumPy FP64 e erro `mpmath` finito < `1e-6`.
2. `corrupted_and_invalid_inputs`: 11 subcasos, 11/11 rejeitados com o código esperado e sem arquivo de saída: `K=E`, `K=0`, política inválida, modo inválido, lote 0 (`-1`), dimensões erradas (`-4`), rota fora do range (`-1`), contagem de `xs` divergente (`-1`), shard ausente (`-2`), checksum corrompido (`-3`), cartucho truncado (`-3`).
3. `cache_thrash_full_scan_reverse`: 48 tokens varrendo os 16 experts em ordem direta e reversa 3 vezes com `K=4` e `lote=4`; LRU+prefetch e ingênuo bit-idênticos, erro máximo `4,263256414560601e-14` vs NumPy FP64.

### Erros reais encontrados durante a implementação

- Os manifestos gerados em Python no Windows saíam com CRLF e `inteiro()` no Axia falhava ao interpretar as linhas; `bench.ax` passou a normalizar `\r` em `ler_linhas` e o `verify.py` grava manifestos com `newline="\n"`.
- O caso de varredura adversarial falhava com `MOEERR -1` porque o manifesto de `xs` tinha 160 vetores enquanto o de rotas tinha 48 tokens; o `verify.py` passou a montar um manifesto `scan_xs.txt` com exatamente 48 vetores.
- A carga síncrona de shard fazia um `__arq_ler` de 4096 B por iteração (centenas de chamadas por shard); foi trocada por uma leitura única do piso alinhado + cauda, reduzindo o tempo sem alterar os dados lidos.
- O contador de prefetch não distinguia conclusão assíncrona pendente; foi adicionado o contador `prefetch_pending` (retornos `-2`/`IO_PENDING` de `__arq_async_iniciar`) para provar sobreposição real, e a sonda `bench.ax` passou a imprimir os 18 valores do retorno.
- A primeira versão do `verify.py` comparava o I/O interno com `safe_runner` (que não expõe contadores de I/O); a medição passou a ser feita por um wrapper que lê `GetProcessIoCounters` do processo filho após o término, mantendo o `safe_runner` como camada de execução.

## Tipo B (hardware real)

Status: `AWAITING_IDLE_BENCHMARK`.

A telemetria real de `2027-01-02T18:07:34Z` (antes da entrada na fila) mediu CPU `24,7%` (limiar `<15%`), RAM disponível `0,91 GiB` (mínimo 4 GiB; `93,4%` usada), com processo pesado em primeiro plano `RobloxPlayerBeta.exe` e `idle_clean=false`. Entrada formal na fila: `axia_barriers/ledger/pending_idle_benchmarks.json`, `id: M-01D-type-b-moe`, `status: AWAITING_IDLE_BENCHMARK`, dataset dos 16 shards reais `tmp_bench_weights/M-01D/experts/exp_00.axq..exp_15.axq` (`3072×1536`, mix Q4/Q2, grupos 32/64, outliers f32/f16) + 160 vetores `x`, roteamento Zipf s=1,35 + rajada + varredura. Requer `system_telemetry.py --idle-gate` limpo (`>=45 s`, CPU externa `<15%`, RAM `>=4 GiB`), warmup e `>=30` repetições A/B intercaladas via `safe_runner.py` para medir I/O do processo, tempo total, taxa de acerto LRU/LFU, RSS pico e zero swap. Nenhum número de hardware Tipo B foi fabricado; os tempos, I/O e RSS desta seção Type A não substituem o gate ocioso.

## Limpeza

Os arquivos temporários de `tmp_bench_weights/M-01D/` e o diretório de trabalho do `verify.py` são apagados pelo próprio script ao final; a pasta `tmp_bench_weights/M-01D/` está ausente após a execução final. A pasta pré-existente `tmp_bench_weights/M-01A/` não foi tocada.

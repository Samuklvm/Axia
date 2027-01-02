# M-01C — GEMV fundido Q4/Q2 out-of-core e kernel nativo

Data: 2027-01-02
Base: `0fc14ea4afa324cf44b00e93cadbcfe9610563f8` (M-01B — quantização nativa Q4/Q2, outliers e AXQC v1)

## Diff real no núcleo

```text
git diff --stat 0fc14ea4
 axia/SHA256SUMS                                   |    8 +-
 axia/alvo.ax                                      |    4 +
 axia/axia.ax                                      |    1 +
 axia/bin/linux-arm64/axia                         |  Bin 370831 -> 393983 bytes
 axia/bin/linux-x64/axia                           |  Bin 325542 -> 348414 bytes
 axia/bin/windows-arm64/axia.exe                   |  Bin 374272 -> 397312 bytes
 axia/bin/windows-x64/axia.exe                     |  Bin 329216 -> 352256 bytes
 axia/expressoes.ax                                |    3 +
 axia/rt/gemv.ax                                   |  478 +++++++
 axia/rt/quant.ax                                  |   44 +-
 axia_barriers/ledger/pending_idle_benchmarks.json |   17 +
 milestones/M-01C/REPORT.md                        |  124 +
 milestones/M-01C/base.txt                         |    1 +
 milestones/M-01C/bench.ax                         |   70 +
 milestones/M-01C/raw/type_a_evidence.json         | 1429 +++++++++++++++++++++
 milestones/M-01C/verify.py                        | 1184 +++++++++++++++++++++
 16 files changed, 3352 insertions(+), 11 deletions(-)
```

Arquivos de núcleo alterados/adicionados:
- `axia/rt/gemv.ax` (novo): runtime do GEMV fundido `batch=1` sobre cartuchos AXQC v1 Q4/Q2. O payload empacotado é lido em blocos de 128 KiB direto do arquivo (`__g_ler`/`__g_ptr`/`__g_avancar`), sem materializar a matriz dequantizada; escalas, bitmap e índices ficam em um único bloco alinhado a 64 B liberado ao fim. O caminho nativo alinhado (`colunas % grupo == 0 && modo == 0`) chama `__q_grupo_dot` por grupo e acumula com compensação de Neumaier; o caminho escalar determinístico (`__g_grupo_escalar` com `__g_somar`) cobre dimensões não alinhadas e serve de comparação. A correção esparsa de outliers (f32/f16) é aplicada em lotes de 4096 B após a decodificação; validação estrutural completa do cabeçalho, contagem de grupos zerados, consumo integral do payload (`packSeen == packedBytes`) e Adler-32 antes de gravar `y` em f64. `__q_gemv_fp32` é o baseline residente FP32 com acumulação f64 (`__q_dot_fp32` + cauda escalar).
- `axia/alvo.ax`: primitivas nativas `__q_grupo_dot` (Q4/Q2; x86-64 SSE2 com tabela de 16/4 entradas escalada via `cvtdq2ps`/`mulps` e 8 códigos desenrolados por palavra; AArch64 escalar com `fmadd`) e `__q_dot_fp32` (x86-64 SSE2 e AArch64 escalar).
- `axia/expressoes.ax`: builtins `sistema.quant_gemv(ssiis)`, `sistema.quant_gemv_escalar(ssiis)` e `sistema.gemv_fp32(ssiis)`, retornando `linhas * 8` ou código negativo.
- `axia/axia.ax`: passa a embutir `rt/gemv.ax` após `rt/quant.ax`.
- `axia/rt/quant.ax`: `__q_empacotar` deixou o `__ler` limitado a 64 MiB e passou a abrir a entrada em modo streaming (`__arq_*`) para um buffer `__reservar`, viabilizando a matriz 4096×11008 (180 MiB); corrigido o avanço de `outpos` quando um grupo zerado contém outliers (antes o índice do outlier ficava pendente e era requantizado no grupo seguinte, causando dupla contagem no GEMV).
- `axia/bin/{linux-x64,linux-arm64,windows-x64,windows-arm64}/axia*`: seeds reconstruídos a partir do stage-2; bootstrap local bit-idêntico `seed = boot1 = boot2 = cc0d4b43951d715b0df8afd53143794917348f1fd4c67c1f966a78e669125342` (windows-x64). Os 4 binários `bancada` permaneceram byte-a-byte iguais aos versionados (`2217f8f3…`, `dfc8052d…`, `a8a25f14…`, `440af70a…`).
- `axia/SHA256SUMS`: hashes dos 4 compiladores atualizados; hashes dos 4 `bancada` inalterados.
- `axia_barriers/ledger/pending_idle_benchmarks.json`: entrada formal `M-01C-type-b-gemv` em `AWAITING_IDLE_BENCHMARK`.
- `milestones/M-01C/*`: `bench.ax` (sonda Axia para pack/GEMV/GEMV escalar/GEMV FP32/repetições), `verify.py` (gates independentes), `raw/type_a_evidence.json` e este relatório.

## Uso em Axia

```axia
fn principais() -> Unit {
    let pack = sistema.quant_empacotar("pesos.f32", "pesos.axq", 4, 64, 50, falso);
    imprimir("PACK", pack);
    let rc = sistema.quant_gemv("pesos.axq", "x.f32", 4096, 11008, "y.f64");
    imprimir("GEMV", rc);
    // fallback escalar determinístico / baseline residente:
    let rc2 = sistema.quant_gemv_escalar("pesos.axq", "x.f32", 4096, 11008, "y_esc.f64");
    let rc3 = sistema.gemv_fp32("pesos.f32", "x.f32", 4096, 11008, "y_fp32.f64");
}
```

`quant_gemv` e `quant_gemv_escalar` esperam um cartucho AXQC v1 válido e um vetor `x` f32 de exatamente `colunas` elementos; gravam `linhas` f64 em `y` e retornam `linhas * 8`. Códigos de rejeição: `-1` dimensões inválidas, `-2` arquivo ausente/leitura curta/escrita falha, `-3` cabeçalho, layout, checksum ou payload inválido, `-4` dimensões/`x` incompatíveis, `-5` memória. `gemv_fp32` lê a matriz f32 residente inteira e usa o mesmo acumulador f64.

## Verificação real (Type A determinístico)

Comando executado via `safe_runner.py`:

```text
python -B axia_barriers/tools/safe_runner.py --cwd D:\Axia\projeto --timeout 900 --label m01c-verify-final -- python -B milestones/M-01C/verify.py --repo D:\Axia\projeto --axia D:\Axia\projeto\axia\bin\windows-x64\axia.exe --out D:\Axia\projeto\milestones\M-01C\raw\type_a_evidence.json
```

Resultado real do runner: `status=OK`, `exit=0`, `elapsed=55.4323s`, `max_rss=339.8 MiB`, `min_avail=791.3 MiB`. Evidência bruta: `milestones/M-01C/raw/type_a_evidence.json` (`status: PASS`, `generated_at: 2027-01-02T17:47:37Z`). Matrizes reais geradas pelo verificador: 4096×4096 (seed 20270104, 67.108.864 B) e 4096×11008 (seed 20270105, 180.355.072 B), Student-t df=3 escala 0,02 em f32 com 500 e 600 super-pesos (magnitude 8..40). Referências independentes: NumPy FP64 sobre os pesos dequantizados em chunks e `mpmath` com `mp.dps=120` em 4 linhas amostradas (`0, 1365, 2730, 4095`) de cada configuração.

### GEMV fundido sobre AXQC v1 (4096×4096 e 4096×11008)

| Configuração | Cartucho (B) | Packed (B) | Outliers | Tempo Axia (ms) | Erro máx vs NumPy FP64 | Erro máx vs mpmath 120 dps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4096×4096 Q4 G32 0,5% FP32 | 11.222.520 | 8.388.608 | 83.887 | 108,041 | 1,2079226507921703e-13 | 7,528428835196221e-17 |
| 4096×4096 Q4 G128 0,2% FP16 | 9.130.738 | 8.388.608 | 33.555 | 56,681 | 4,973799150320701e-14 | 2,1389953610423396e-16 |
| 4096×4096 Q2 G64 0,5% FP32 | 5.946.872 | 4.194.304 | 83.887 | 58,463 | 2,842170943040401e-14 | 9,71445146547012e-17 |
| 4096×11008 Q4 G64 0,5% FP32 | 27.254.176 | 22.544.384 | 225.444 | 223,285 | 5,861977570020827e-14 | 3,5323306779577734e-16 |
| 4096×11008 Q2 G64 0,5% FP16 | 15.531.096 | 11.272.192 | 225.444 | 154,948 | 1,4210854715202004e-14 | 2,167828362566876e-16 |

- Todos os 5 cartuchos passaram por validação estrutural completa, contagem de grupos zerados, consumo total do payload e Adler-32 dentro do próprio runtime Axia; a matriz dequantizada nunca foi materializada pelo runtime (buffer de stream fixo de 128 KiB).
- O maior erro absoluto contra NumPy FP64 foi `1,2079226507921703e-13` (limite `1e-6`); contra `mpmath` 120 dps foi `3,5323306779577734e-16`. As 25 entradas de `numeric.errors` são finitas e não negativas.
- Baseline `gemv_fp32` (matriz f32 residente): 4096×4096 `192,716 ms`, erro máximo `1,6697754290362354e-13`; 4096×11008 `146,059 ms`, erro máximo `3,481659405224491e-13`.

### Otimização real (nativo vs escalar determinístico, mesma matriz 4096×4096)

| Configuração | Nativo (ms) | Escalar (ms) | Ganho | Erro nativo | Erro escalar | Diferença nativo-escalar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q4 G32 0,5% FP32 | 98,668 | 1303,173 | 13,208× | 1,2079226507921703e-13 | 1,2079226507921703e-13 | 3,552713678800501e-15 |
| Q2 G64 0,5% FP32 | 59,889 | 942,855 | 15,743× | 2,842170943040401e-14 | 2,842170943040401e-14 | 3,552713678800501e-15 |

Amostras brutas por modo (µs) registradas em `optimization` no JSON final: Q4 nativo `[98668, 97647, 101700]`, escalar `[1281186, 1307989, 1303173]`; Q2 nativo `[59748, 60239, 59889]`, escalar `[942855, 920967, 1021392]`. Tempos medidos com `sistema.microssegundos()` em 3 repetições alternadas após aquecimento de ambos os caminhos; são observações Type A, não substituem o Tipo B.

### Memória (RSS pico via `safe_runner.py`)

| Configuração | RSS Axia Q4/Q2 (B) | RSS baseline FP32 residente (B) | Razão baseline/Axia | Passou |
| --- | ---: | ---: | ---: | :---: |
| 4096×4096 Q4 G32 0,5% FP32 | 8.396.800 | 73.117.696 | 8,71× | sim |
| 4096×4096 Q4 G128 0,2% FP16 | 6.758.400 | 73.117.696 | 10,82× | sim |
| 4096×4096 Q2 G64 0,5% FP32 | 7.569.408 | 73.117.696 | 9,66× | sim |
| 4096×11008 Q4 G64 0,5% FP32 | 9.953.280 | 186.433.536 | 18,73× | sim |
| 4096×11008 Q2 G64 0,5% FP16 | 9.916.416 | 186.433.536 | 18,80× | sim |

RSS pico medido pelo `safe_runner` com `gemv_reps` (4 repetições para Axia, 5 para o baseline) para que a amostragem de 50 ms observe o estado residente; em todos os casos o RSS do Axia ficou abaixo do tamanho da matriz FP32 e abaixo do baseline residente.

### Adversarial (4 casos de topo, todos `passed: true`)

1. `non_multiple_dimensions_groups_q4_q2` (5 subcasos): 7×13 Q4 G32 FP32, 5×17 Q2 G64 FP16, 3×33 Q4 G128 FP32, 1×1 Q4 G32 FP32 e 11×129 Q2 G128 FP16; erro máximo nativo e escalar `2,842170943040401e-14`.
2. `zero_groups_null_vector_subnormals`: 4 grupos zerados (incluindo grupos zerados que contêm outliers), 13 outliers, vetor nulo com saída exatamente +0.0, subnormais (`1e-40`, `2e-40`, `5e-41`); erro máximo nativo `2,220446049250313e-16`, escalar `8,326672684688674e-17`.
3. `isolated_superweights_1000x_fp16` (2 subcasos): 6 super-pesos isolados de até 1000× com outliers FP16 em Q4 G32 e Q2 G64; erro máximo `4,547473508864641e-13`.
4. `corrupted_and_invalid_inputs` (18 subcasos): checksum, magic, versão, bits, grupo, contagem de zerados, tamanhos de payload/total, truncamentos de payload/cabeçalho, dimensões/x incompatíveis, arquivos ausentes, dimensões nulas/overflow, índices de outliers fora de ordem/fora da faixa — 18/18 rejeitados com códigos `-1`, `-2`, `-3`, `-4`.

### Erros reais encontrados durante a implementação

- O primeiro kernel Q2 divergia da referência em cerca de 16 unidades porque o caminho Q2 do blob emitido não extraía os 8 códigos de 2 bits na ordem esperada pelo empacotador; os testes isolados via `ctypes`/keystone e a comparação com a referência Python localizaram o erro, o kernel foi regenerado e passou com erro `<= 5,68e-14`. Q4 já estava exato.
- O teste adversarial de grupos zerados com outliers expôs um bug real de `__q_empacotar` em `axia/rt/quant.ax`: ao zerar um grupo, `outpos` era restaurado ao início do grupo mas não avançava além dos outliers daquele grupo; o grupo seguinte não reconhecia o índice pendente, quantizava o valor do outlier de novo e o GEMV somava o código quantizado mais a correção esparsa. A correção (`outposFim`) fez o cartucho voltar a ter 4 grupos zerados e erro `2,22e-16` contra a referência.
- A matriz 4096×11008 tem 180.355.072 B e excedia o limite de 64 MiB de `__ler`; `__q_empacotar` passou a ler a entrada em blocos via `__arq_ler` para um buffer reservado (`__reservar`), e o pack de 45.088.768 pesos concluiu em ~5,2–6,1 s.
- O harness de verificação inicial media RSS em execuções únicas de ~70 ms e a amostragem de 50 ms do `safe_runner` perdia o pico do baseline 4096×4096 (2,69 MB em vez de ~73 MB); o `verify.py` passou a medir o pico com `gemv_reps` (4/5 repetições) e o bug do harness foi corrigido sem alterar o núcleo.
- O modo `gemv_reps` da sonda `bench.ax` checava 7 argumentos em vez de 8 e falhava antes de executar; corrigido para 8.

## Tipo B (hardware real)

Status: `AWAITING_IDLE_BENCHMARK`.

A telemetria real de `2027-01-02T17:45:59Z` (snapshot antes da fila) mediu CPU `25,6%` (limiar <15%), RAM disponível `1,09 GiB` (mínimo 4 GiB; 92,2% usada), com processo pesado em primeiro plano `RobloxPlayerBeta.exe` e `idle_clean=false`. Entrada formal na fila: `axia_barriers/ledger/pending_idle_benchmarks.json`, `id: M-01C-type-b-gemv`, `status: AWAITING_IDLE_BENCHMARK`, dataset `tmp_bench_weights/M-01C/matrix_4096x4096.f32` (67.108.864 B) e `tmp_bench_weights/M-01C/matrix_4096x11008.f32` (180.355.072 B). Requer `system_telemetry.py --idle-gate` limpo (>=45 s, CPU externa <15%, RAM >=4 GiB), warmup e >=30 repetições A/B intercaladas via `safe_runner.py` para medir GB/s, ms/camada e RSS pico baseline FP32 residente vs Axia Q4/Q2 fundido out-of-core. Nenhum número de hardware Tipo B foi fabricado; os tempos e RSS desta seção Type A não substituem o gate ocioso.

## Limpeza

Os arquivos temporários de `tmp_bench_weights/M-01C/` (matrizes, vetores, cartuchos e saídas) e o diretório de trabalho do `verify.py` são apagados pelo próprio script ao final; a pasta `tmp_bench_weights/M-01C/` está ausente após a execução final.

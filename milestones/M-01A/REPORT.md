# M-01A — Arena alinhada e I/O de blocos

Data: 2026-01-02
Base: `fab3c5d6a0d62d10d9ffb12ec4f9f0377fa03407` (Fase 2 — auditor de marcos)

## Diff real no núcleo

```text
 axia/SHA256SUMS                                   |   8 +-
 axia/alvo.ax                                      |   1 +
 axia/axia.ax                                      |   5 +-
 axia/bin/linux-arm64/axia                         | Bin 316407 -> 341991 bytes
 axia/bin/linux-x64/axia                           | Bin 272642 -> 296909 bytes
 axia/bin/windows-arm64/axia.exe                   | Bin 319488 -> 345088 bytes
 axia/bin/windows-x64/axia.exe                     | Bin 276480 -> 300544 bytes
 axia/estado.ax                                    |   5 +-
 axia/expressoes.ax                                |  23 ++
 axia/formato.ax                                   |  21 +-
 axia/rt/arena_io.ax                               | 367 ++++++++++++++++
 axia/rt/arena_linux.ax                            |  93 +++++
 axia/rt/arena_win.ax                              | 137 ++++++
 axia/rt/sys_arm64.ax                              |   2 +
 axia/rt/sys_x64.ax                                |   2 +
 axia/rt/windows.ax                                |   1 +
 axia_barriers/ledger/pending_idle_benchmarks.json |  20 +-
 milestones/M-01A/REPORT.md                        |  77 ++++
 milestones/M-01A/base.txt                         |   1 +
 milestones/M-01A/bench.ax                         | 130 ++++++
 milestones/M-01A/raw/type_a_evidence.json         | 219 ++++++++++
 milestones/M-01A/verify.py                        | 483 ++++++++++++++++++++++
 22 files changed, 1582 insertions(+), 13 deletions(-)
```

Arquivos de núcleo alterados/adicionados:
- `axia/rt/arena_io.ax`: arena sem GC, helpers de memória, Adler-32 incremental, stream com buffers duplos assíncronos, baseline ingênuo e leitura multi-shard em tiras com prefetch.
- `axia/rt/arena_win.ax`: `CreateFileW` com `FILE_FLAG_OVERLAPPED`/`FILE_FLAG_NO_BUFFERING`/`FILE_FLAG_SEQUENTIAL_SCAN`, `ReadFile` assíncrono, `GetOverlappedResult`, evento por contexto e fallback para handle bufferizado.
- `axia/rt/arena_linux.ax`: leitura posicional com `pread64` e tentativa `O_DIRECT`, com fallback bufferizado.
- `axia/expressoes.ax`, `axia/axia.ax`: builtins `sistema.arena_*`, `sistema.mem_*`, `sistema.checksum`, `sistema.arquivo_*`, `sistema.stream_checksum`, `sistema.naive_checksum`, `sistema.shards_checksum` e embutição dos novos módulos de runtime.
- `axia/formato.ax`, `axia/alvo.ax`, `axia/estado.ax`, `axia/rt/windows.ax`, `axia/rt/sys_x64.ax`, `axia/rt/sys_arm64.ax`: imports PE novos (`GetLastError`, `GetOverlappedResult`, `CreateEventW`, `ResetEvent`, `VirtualFree`) emitidos somente quando a biblioteca alcancada os usa (mantendo o binario identico ao Core 0.25 quando nao ha uso); `__liberar` e `__ler_fd_em` (pread64).
- `axia/bin/{linux-x64,linux-arm64,windows-x64,windows-arm64}/axia*`: seeds recompilados a partir do stage-2; bootstrap stage-1/stage-2 bit-idêntico no x64 e builds cruzados ARM64.

## Uso em Axia

```axia
fn principais() -> Unit {
    let arena = sistema.arena_criar(12582912, 4096);
    let arqs: Lista[Texto] = ["shard0.bin", "shard1.bin"];
    let checks = sistema.shards_checksum(arena, arqs, 2097152, verdadeiro);
    sistema.arena_reiniciar(arena);
    let c = sistema.stream_checksum(arena, "stream_512.bin", 4194304, verdadeiro);
    imprimir(c, lista_obter(checks, 0));
}
```

## Verificação real (Type A determinístico)

Comando: `python -B axia_barriers/tools/safe_runner.py --cwd D:\Axia\projeto --timeout 900 --label m01a-verify -- python -B milestones/M-01A/verify.py --repo D:\Axia\projeto --axia <stage2> --out <evidence.json>`

Artefato bruto: `milestones/M-01A/raw/type_a_evidence.json`.

| Gate | Resultado real |
|---|---|
| Arena | base `% 64 = 0`, base `% 4096 = 0`; reuso determinístico de 3 ponteiros; marcar/restaurar; overflow/desalinhamento retornam 0; mem helpers OK; `usado = 8969` B em 4 arenas. |
| I/O alinhado | 5 arquivos (1 048 699; 1; 4 095; 4 099; 0 bytes), 50 verificações de fatia, 0 divergências; `direct` suportado nos 5; fallback bufferizado idêntico ao caminho direto. |
| Stream 512 MiB | 536 870 912 B lidos com bloco de 4 MiB; arena usada `8 388 736` B (buffers duplos 8 388 608 B + 128 B de contextos), capacidade 12 MiB; pico RSS do processo `14 217 216` B (13,56 MiB) < teto 64 MiB; checksum `2467152157` idêntico a `zlib.adler32`; tempo `1 513 545` us; `338,2787` MiB/s. |
| Baseline ingênuo | 128 alocações `VirtualAlloc`/`VirtualFree` novas (uma por bloco de 4 MiB), mesmo I/O direto; checksum `2467152157`; `2 623 848` us; `195,1333` MiB/s; RSS `10 022 912` B; Axia `1,7336x` mais rápido. |
| Shards | 4 arquivos (`8 388 731`, `4 194 304`, `0`, `12 583 689` B; total `25 166 724` B), bloco 2 MiB, arena usada `16 781 312` B, RSS `18 534 400` B, `88 414` us, `271,4599` MiB/s; checksums `[1492760316, 2750903003, 1, 223608121]` idênticos a `zlib.adler32`. |
| Numérico | referência independente Python `zlib.adler32`; todos os erros de checksum = `0.0` (bit-exato), inclusive arquivo vazio (Adler-32 = 1). |
| Adversarial | 6 casos aprovados: arquivo vazio, tamanhos 1/4095/4099/1048699 desalinhados, fallback direto vs bufferizado, overflow de arena/alignment inválido, stream 512 MiB > orçamento de buffers com RSS < 64 MiB, shards com vazio e tamanhos não múltiplos. |

Limpeza: o arquivo temporário de 512 MiB e os shards em `tmp_bench_weights/M-01A/` são apagados por `verify.py` ao final (`tmp_bench_weights/` é ignorado no git).

## Tipo B (hardware real)

Status: `AWAITING_IDLE_BENCHMARK`.

O PC estava em uso pelo usuário (RAM disponível ~1 GiB, abaixo dos 4 GiB exigidos; CPU externa acima de 15%), então o Tipo B não foi medido. Entrada formal na fila: `axia_barriers/ledger/pending_idle_benchmarks.json` (`id: M-01A-type-b-stream-io`), exigindo `system_telemetry.py --idle-gate` limpo (>=45 s, CPU<15%, RAM ok), warmup e >=30 repetições A/B intercaladas via `safe_runner.py` no mesmo dataset de 512 MiB (stream alinhado Axia vs baseline ingênuo).

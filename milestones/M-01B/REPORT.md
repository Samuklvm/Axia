# M-01B — Quantização Q4/Q2 empacotada e cartucho AXQC v1

Data: 2027-01-02
Base: `15a41296c8803e283fe95d66a770c8cdfaeaeeee` (M-01A — arena alinhada e I/O direto)

## Diff real no núcleo

```text
git diff --stat 15a41296
 axia/SHA256SUMS                                   |    8 +-
 axia/axia.ax                                      |    1 +
 axia/bin/linux-arm64/axia                         |  Bin 341991 -> 370831 bytes
 axia/bin/linux-x64/axia                           |  Bin 296909 -> 325542 bytes
 axia/bin/windows-arm64/axia.exe                   |  Bin 345088 -> 374272 bytes
 axia/bin/windows-x64/axia.exe                     |  Bin 300544 -> 329216 bytes
 axia/expressoes.ax                                |    4 +
 axia/rt/quant.ax                                  |  751 ++++++++++
 axia_barriers/ledger/pending_idle_benchmarks.json |   17 +
 docs/arquitetura/10_cartucho_axqc_v1.md           |  163 +++
 milestones/M-01B/REPORT.md                        |  143 ++
 milestones/M-01B/base.txt                         |    1 +
 milestones/M-01B/bench.ax                         |   36 +
 milestones/M-01B/raw/type_a_evidence.json         |  646 +++++++++
 milestones/M-01B/verify.py                        | 1529 +++++++++++++++++++++
 15 files changed, 3295 insertions(+), 4 deletions(-)
```

Arquivos de núcleo alterados/adicionados:
- `axia/rt/quant.ax` (novo): runtime nativo de quantização Q4/Q2 com grupos 32/64/128, seleção determinística de outliers no topo de `|w|` em bits f32, conversão f32/f64/f16 com arredondamento par (RNE) e saturação em `±65504`, empacotamento/desempacotamento bit-exato, validação estrutural, Adler-32 e métricas em f64 (`rmse`, L∞, cosseno, erro relativo de Frobenius e somas compensadas por agregação direta).
- `axia/expressoes.ax`: builtins `sistema.quant_empacotar(ssiiib)`, `sistema.quant_desempacotar(ss)`, `sistema.quant_medir(ss)` e `sistema.quant_info(s)`.
- `axia/axia.ax`: embute `rt/quant.ax` na biblioteca de runtime do compilador.
- `axia/bin/{linux-x64,linux-arm64,windows-x64,windows-arm64}/axia*`: seeds recompilados a partir do stage-2; bootstrap local bit-idêntico `seed = boot1 = boot2 = 4e7023f0f882ae97ad75eaed2783761fd1e6bd22c37d58fdae81e877d368c968`. Os 4 binários `bancada` permaneceram byte-a-byte iguais aos versionados (`2217f8f3…`, `dfc8052d…`, `a8a25f14…`, `440af70a…`).
- `axia/SHA256SUMS`: hashes dos 4 compiladores atualizados; hashes dos 4 `bancada` inalterados.
- `docs/arquitetura/10_cartucho_axqc_v1.md`: especificação formal do cartucho AXQC v1 (cabeçalho de 128 B, seções, algoritmo de quantização, outliers, validação, códigos de erro e API).
- `axia_barriers/ledger/pending_idle_benchmarks.json`: entrada formal `M-01B-type-b-quant-packing` em `AWAITING_IDLE_BENCHMARK`.
- `milestones/M-01B/*`: `bench.ax` (sonda nativa), `verify.py` (gates independentes), `raw/type_a_evidence.json` e este relatório.

## Uso em Axia

```axia
fn principais() -> Unit {
    let bytes = sistema.quant_empacotar("pesos.f32", "pesos.axq", 4, 64, 50, falso);
    imprimir("PACK", bytes);
    imprimir("INFO", sistema.quant_info("pesos.axq"));
    let dec = sistema.quant_desempacotar("pesos.axq", "pesos.dec.f32");
    imprimir("UNPACK", dec);
    imprimir("MEDIR", sistema.quant_medir("pesos.f32", "pesos.axq"));
}
```

Os argumentos de `quant_empacotar` são `origem`, `destino`, `bits` (4 ou 2), `grupo` (32/64/128), `frac_bps` (0..1000, em partes por 10.000) e `fp16` (Booleano). Em sucesso retorna o total de bytes do cartucho; `-1` indica configuração inválida, `-2` entrada vazia/não múltipla de 4/não finita e `-3` falha de escrita. `quant_info` e `quant_medir` retornam `ERRO <código>` quando o cartucho é inválido (`-1` curto, `-2` magic/versão, `-3` estrutura, `-4` checksum, `-5` índices).

## Verificação real (Type A determinístico)

Comando executado via `safe_runner.py`:

```text
python -B axia_barriers/tools/safe_runner.py --cwd D:\Axia\projeto --timeout 900 --label m01b-verify-final -- python -B milestones/M-01B/verify.py --repo D:\Axia\projeto --axia D:\Axia\projeto\axia\bin\windows-x64\axia.exe --out D:\Axia\projeto\milestones\M-01B\raw\type_a_evidence.json
```

Resultado real do runner: `status=OK`, `exit=0`, `elapsed=37.5134s`, `max_rss=305.7 MiB`, `min_avail=4287.7 MiB`. Evidência bruta: `milestones/M-01B/raw/type_a_evidence.json` (`status: PASS`, `generated_at: 2027-01-02T17:01:07Z`). Matriz real 4096×4096 (16.777.216 pesos, Student-t df=3 escala 0,02 em f32, seed 20270103) com 500 super-pesos (magnitude 8..40, seed 20270104) e SHA-256 `52c883821caf80a554d05b20d5a109b40e193573a28f20b972e14d212da55880`.

### Empacotamento e bytes em disco

FP32 de referência: `67.108.864` bytes. Cada configuração abaixo foi comparada byte a byte contra um empacotador Python independente e teve decodificação também bit-exata contra a referência Python.

| Cartucho | packed | escalas | bitmap | índices | valores | total | razão vs FP32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Q4 G64 50 bps (0,5%) FP32 | 8.388.608 | 1.048.576 | 32.768 | 335.548 | 335.548 | 10.141.176 | 6,6175× |
| Q2 G64 50 bps (0,5%) FP32 | 4.194.304 | 1.048.576 | 32.768 | 335.548 | 335.548 | 5.946.872 | 11,2847× |
| Q2 G64 10 bps (0,1%) FP16 | 4.194.304 | 1.048.576 | 32.768 | 67.112 | 33.556 | 5.376.444 | 12,4820× |

- Q4 empacota exatamente `2,0` pesos por byte de códigos (`16.777.216 / 8.388.608`); Q2 empacota exatamente `4,0` pesos por byte (`16.777.216 / 4.194.304`).
- Os 5 cartuchos grandes testados (Q4 G32/G64/G128, Q2 G64 FP32, Q2 G64 FP16) tiveram `pack_bit_exact=true`, `decode_bit_exact=true` e `headers_ok/checksums_ok` verdadeiros.
- Tempos de pack medidos pelo `safe_runner` na execução Type A: 1,67–1,95 s por cartucho, RSS do processo de pack 74,31–80,94 MiB. São observações determinísticas de funcionamento, não medições Tipo B.

### Escalas por grupo (Q4, 0,5% outliers, matriz real completa)

| Grupo | grupos | `scale_bytes` | `packed_bytes` | RMSE | cosseno |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | 524.288 | 2.097.152 | 8.388.608 | 0,003627430556 | 0,999693582910 |
| 64 | 262.144 | 1.048.576 | 8.388.608 | 0,004221340393 | 0,999585096250 |
| 128 | 131.072 | 524.288 | 8.388.608 | 0,004760608893 | 0,999472405504 |

Grupos menores aumentam o custo de escalas e reduzem o RMSE de forma monotônica nos três tamanhos testados; os três packs e decodes foram bit-exatos.

### Outliers e comparação com quantização uniforme ingênua

- Contagem real: 83.887 outliers para `frac_bps=50` (0,500005% de 16.777.216, arredondado para cima por `ceil`) e 16.778 para `frac_bps=10` (0,100005%).
- Todos os 500 super-pesos injetados foram capturados como outliers nas três configurações avaliadas (`superweights_caught_* = 500`); nenhum código quantizado ficou não nulo em posição de outlier (`zero_codes_at_outliers = 0`).
- Valores FP16 comparados com o cast NumPy: `0` divergências em 16.778 outliers; saturação FP16 testada à parte com 8 metades saturadas em `±65504`, sem Inf/NaN.
- Fração dos bytes totais usada por outliers: 6,62% no Q4 G64 FP32 e 11,28% no Q2 G64 FP32.

Métricas reais na matriz completa (Axia vs referência NumPy FP64 chunked; a linha ingênua usa o mesmo grupo G64 sem proteção de outliers):

| Configuração | RMSE | L∞ (`lin`) | Cosseno | RelFro |
| --- | ---: | ---: | ---: | ---: |
| Q4 G64 0,5% outliers | 0,004221340393 | 0,010643787682 | 0,999585096250 | 0,028815811515 |
| Q4 G64 ingênuo uniforme | 0,006423501527975098 | 2,329906463623047 | 0,9990399311485771 | 0,04384825483499743 |
| Q2 G64 0,5% outliers | 0,021487242419 | 0,074525855482 | 0,989244187586 | 0,146676711635 |
| Q2 G64 ingênuo uniforme | 0,023590506511834163 | 7,916912078857422 | 0,987010632461845 | 0,16103406167378134 |
| Q2 G64 0,1% outliers FP16 | 0,022945554914 | 0,130063831806 | 0,987713019590 | 0,156631478144 |

Ganhos reais contra o ingênuo: RMSE `1,522×` no Q4 e `1,098×` no Q2; L∞ `218,90×` no Q4 e `106,23×` no Q2; cosseno `+0,000545` no Q4 e `+0,002234` no Q2.

### Cartucho AXQC v1 e erros numéricos

- Cabeçalho de 128 bytes, magic `0x43515841` (`AXQC`), versão 1; checksums reais de payload `4133787320` (Q4 G64) e `895509253` (Q2 G64).
- 10 corrupções testadas e 10 rejeitadas: magic/versão `-2`, checksum `-4`, truncado/trailing/n=0/grupo inválido/bits inválido/bitmap inconsistente `-3`, ordem de índices `-5`; `unpack` não criou arquivo de saída em nenhuma rejeição.
- Erro máximo absoluto entre métricas Axia e NumPy FP64 (referência independente): `5,241883316298157e-13` (relFro); erro relativo máximo das somas compensadas (`err2/sw2/sh2/dot`): `5,37538245058285e-12`.
- Referência independente `mpmath` com `mp.dps=120` em matriz real heavy-tail de 2.048 elementos (Q4 FP32 e Q2 FP16, com outliers): maior diferença absoluta entre Axia, NumPy e mpmath `3,395538330078125e-13`; 128 valores dequantizados da matriz grande conferidos em 120 dígitos com `0` divergências de bits.
- Todas as 28 entradas de erro registradas em `numeric.errors` são finitas e não negativas.

### Adversarial (9 casos, todos `passed: true`)

1. `all_zero_blocks` (2 subcasos): todos os grupos zerados por bitmap, sem códigos no payload, métricas zeradas corretas.
2. `non_multiple_dimensions` (3): n = 37/100/129 com grupos 64/128/32 e cauda parcial.
3. `tiny_all_outlier` (3): n = 1/5/37 onde todos os não nulos viram outliers esparsos e o grupo fica zerado.
4. `negatives_and_ties` (3): negativos, empates exatos de meio passo, `frac_bps=0` e `1000`.
5. `subnormals_and_huge` (3): subnormais, `FLT_MAX` e `-FLT_MAX`, métricas finitas (corrigiu o estouro do formatador).
6. `invalid_arguments_rejected` (7): bits/grupo/frac inválidos rejeitados com `-1`, sem criar arquivo.
7. `malformed_and_nonfinite_inputs_rejected` (5): NaN, Inf, -Inf, arquivo vazio e 7 bytes rejeitados com `-2`.
8. `corrupted_cartridge_rejected` (10): 10/10 corrupções rejeitadas.
9. `fp16_overflow_saturation` (2): saturação `±65504` bit-exata e saída finita.

### Erros reais encontrados durante a implementação

- O empacotador inicial calculava `total_bytes = 128 + pos + ...`, duplicando o tamanho do cabeçalho; a comparação byte a byte com a referência independente detectou a divergência e o cálculo foi corrigido para `total_bytes = pos + outCount*4 + outCount*valTam`.
- No caso adversarial de números muito grandes, `__fixo` estourou a faixa i64 ao formatar `err2/sw2` (`Axia: real fora da faixa i64`); `__q_num` passou a emitir notação científica para magnitudes `>= 1e12` e o caso passou com métricas finitas.
- O harness de verificação tinha um reshape errado para Q2 no decoder Python e um `bad_in.astype` indevido; ambos eram bugs do teste, corrigidos antes da evidência final (o runtime passou sem alteração de formato).
- `axia/rt/quant.ax` estava salvo com CRLF no disco local enquanto o repositório normaliza o arquivo para LF; como o compilador embute o texto-fonte do runtime, os seeds gerados localmente tinham bytes diferentes do checkout limpo (`9ea8b9a2…`, 329.728 B contra `4e7023f0…`, 329.216 B) e o bootstrap do CI falhou. O arquivo foi normalizado para LF, os 4 seeds foram reconstruídos e a evidência Type A foi reexecutada com o seed final.

## Tipo B (hardware real)

Status: `AWAITING_IDLE_BENCHMARK`.

A telemetria real de `2027-01-02T16:51:55Z` (snapshot rápido, antes da fila) mediu RAM disponível `1,02 GiB` (92,6% usada; mínimo exigido 4 GiB), CPU `15,0%` (limiar <15%) e `idle_clean=false`, com os motivos `cpu 15.0% >= 15.0%` e `ram_available 1.02 GiB < 4 GiB`. Durante uma tentativa de verify o próprio `safe_runner` abortou por queda externa de memória (`KILLED_SYSTEM_LOW_MEMORY`, mínimo 95,8 MiB) quando o PC estava em uso; a execução final passou depois, mas isso confirma que não havia janela limpa para benchmark de hardware.

Entrada formal na fila: `axia_barriers/ledger/pending_idle_benchmarks.json`, `id: M-01B-type-b-quant-packing`, `status: AWAITING_IDLE_BENCHMARK`, dataset `tmp_bench_weights/M-01B/heavy_4096.f32` (seed 20270103, 67.108.864 bytes). Requer `system_telemetry.py --idle-gate` limpo (>=45 s, CPU externa <15%, RAM >=4 GiB), warmup e >=30 repetições A/B intercaladas via `safe_runner.py` para medir ms, MB/s, RSS e bytes em disco por cartucho Q4/Q2 com grupos 32/64/128 e outliers FP32/FP16. Nenhum número de hardware Tipo B foi fabricado; os tempos desta seção Type A não substituem esse gate.

## Limpeza

Os arquivos temporários de `tmp_bench_weights/M-01B/` (matriz heavy-tail, cartuchos, decodificados e corrupções) e o diretório de trabalho do `verify.py` são apagados pelo próprio script ao final; a pasta `tmp_bench_weights/M-01B/` está ausente após a execução final.

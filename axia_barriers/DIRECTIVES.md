# Directives — Axia Milestones (pós-faxina, 2026-01-02)

> Este documento substitui as ordens antigas de 811 barreiras. `AGENTS.md` e este arquivo vencem qualquer instrução legada.

## 1. Fonte de referência

- `Barreiras_Axia_Filtradas.txt` é **apenas catálogo de referência** de problemas. Não existe mais pasta `barriers/`, ledger de status ou carimbo por barreira.
- Ficam preservadas somente as ferramentas reais em `axia_barriers/tools/`: `safe_runner.py`, `system_telemetry.py`, `math_verifier.py` e o auditor `audit_milestone.py`.
- A fila de benchmarks de hardware em espera fica em `axia_barriers/ledger/pending_idle_benchmarks.json`.

## 2. Antiteatro permanente

- Proibido gerar templates em lote, pastas `B-XXXX`, `proof_report.json` sintéticos, 7/7 PASS fabricado, mocks, stubs ou scripts que só imprimem fórmula.
- Proibido teste que só usa calculadora simbólica: todo marco precisa de dados reais, dimensões não triviais, comparação numérica independente e código real da Axia.
- Proibido afirmar verificação sem:
  1. diff real no núcleo (`axia/axia.ax`, IR, codegen, runtime nativo, stdlib), excluindo `testes/` e `axia_barriers/`;
  2. `axia.exe`/`axia` nativo recompilado e bootstrap stage-1/stage-2 bit-idêntico;
  3. testes reais passando (núcleo + regressão + adversariais + referenciais NumPy FP64 e `mpmath.dps >= 100` amostrado);
  4. benchmark real de hardware no mesmo dataset (Tipo B), ou `AWAITING_IDLE_BENCHMARK` registrado na fila quando o PC estiver ocupado.
- `audit_milestone.py` deve retornar `FAIL` automático quando faltar qualquer gate acima, quando o diff for vazio/substantivo demais para o alegado, ou quando o benchmark Tipo B não tiver sido executado ou enfileirado formalmente.

## 3. Ordem estrita

Faxina → Auditor → M-01A → M-01B → M-01C → M-01D.

Nenhum sub-marco começa antes de o anterior compilar no núcleo, passar todos os testes, ser commitado e empurrado (`git push`). Cada sub-marco gera `milestones/M-01X/REPORT.md` factual com `git diff --stat`, uso em Axia, erros reais e resultados de hardware ou `AWAITING_IDLE_BENCHMARK`.

## 4. M-01 — Núcleo de inferência local

### M-01A — Arena e I/O de blocos alinhados
- Arena sem GC alinhada a 64 B / 4 KiB, reuso determinístico de buffers.
- I/O de blocos binários alinhados com caminho direto/sequencial e fallback limpo.
- Leitura multiarquivo/shard em tiras/paralela com buffers duplos de tamanho fixo (MB fixo).
- Prova real de stream maior que o orçamento de buffers (512 MB–1 GB em disco temporário, apagado ao fim) com RSS OS < 64 MB (teto configurado), checksum bit-exato e MB/s real baseline (alocação ingênua) vs streaming Axia alinhado.

### M-01B — Quantização Q4/Q2 empacotada
- Pack/unpack nativo Q4 (2 pesos/byte) e Q2 (4 pesos/byte), escalas por grupo 32/64/128.
- Proteção esparsa FP32/FP16 de outliers/super-pesos no top 0.1%–0.5%, blocos quantizados zerados, cartuchos binários reais (`.axpkg` se compatível).
- Prova em matriz real 4096×4096 heavy-tail + 500 super-pesos: bytes em disco (FP32 vs Q4 vs Q2+outliers), RMSE, L∞ e similaridade de cosseno contra quantização uniforme ingênua.

### M-01C — GEMV fundido dequantizado
- GEMV fundido `batch=1` sobre Q4/Q2 empacotado + correção esparsa de super-pesos, sem materializar a matriz dequantizada inteira.
- Acumulação estável por tile/grupo; otimização real no compilador/backend (eliminação de checagem de limites, unroll/vectorização ou emissão nativa x86-64/SSE/AVX2 com fallback escalar determinístico).
- Prova contra NumPy FP64 e `mpmath` 100 dígitos (amostrado) em 4096×4096 e 4096×11008; erro vs FP64 dequantizado < 1e-6 além do limite de quantização; Tipo B: GB/s, ms/camada, RSS pico baseline FP32 residente vs Axia Q4/Q2 fundido out-of-core.

### M-01D — Agendador MoE out-of-core
- `E` especialistas reais como shards Q4/Q2 em disco; cache RAM LRU/LFU com orçamento fixo `K < E` (ex.: K=4).
- Agrupamento de especialistas + prefetch do próximo especialista sobrepondo computação; executa o GEMV real do M-01C.
- Prova com roteamento Zipf + rajadas adversariais sobre arquivos reais em disco: bytes de I/O do processo, tempo total, taxa de acerto, RSS pico vs roteamento ingênuo, mesmas saídas bit-a-bit, redução real de I/O e zero swap.

## 5. Coexistência com o PC

- `safe_runner.py`: CPU `max(1, floor(logical_cores * 0.40))` threads, prioridade baixa (`BELOW_NORMAL` / `nice -n 15`); RAM até 35% da física mantendo ≥ 4 GB livres.
- `system_telemetry.py --idle-gate`: Tipo B só com CPU externa < 15% por ≥ 45 s, sem jogos/renderizadores pesados, RAM folgada. Warmup + ≥ 30 repetições A/B intercaladas; abortar/reenfileirar se o usuário voltar a usar o PC.
- Temporários de pesos em `tmp_bench_weights/` (ignorado no git), 256 MB–1 GB por teste, apagados automaticamente.

## 6. Limites de disco

- Limpeza restrita ao repositório `D:\Axia\projeto` e a temporários criados pela Axia em `%TEMP%`/`/tmp`.
- Proibido apagar, mover ou editar arquivos fora desse escopo.

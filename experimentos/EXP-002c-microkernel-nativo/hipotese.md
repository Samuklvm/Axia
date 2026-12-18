# Hipótese — `EXP-002c`: Micro-Kernel Nativo `int32 Q16.16` (`MUL=0`)

- **ID:** `EXP-002c-microkernel-nativo` (`run_01`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..05`

## 1. Objetivo (Portão 3 — Prova no Metal)

Implementar a inferência real do `FWHT-16 + Sparse-CSD-Banach (K=5/7) + Shift-Sat + IsoCSD-16 + Parada Δ + CoordFreeze + Zero-Delta` em ponto fixo inteiro `int32_t` **Q16.16** (`1.0 = 1<<16`), onde todo shift `>> k` é instrução inteira de 1 ciclo e **não há instrução de multiplicação (`*`/`mul`) no loop de inferência**. Comparar com baseline `Euc-FP32 d=64` (2 camadas FP32, `-O3 -march=native`/SIMD) em latência real `µs/consulta` (p50, p95, throughput, 1 thread) sobre 100.000 consultas.

## 2. Arquivos

- `src/kernel_axia_q16.c`: kernel nativo C Q16.16 (região `BEGIN_NO_MUL_INFERENCE` … `END_NO_MUL_INFERENCE` sem `*` nem `mul`).
- `src/kernel_euc_fp32.c`: baseline FP32 `32→64→64` denso.
- `Makefile` e `build.ps1`: detecção automática de `gcc`/`clang`/`cl` e compilação `-O3`.
- `src/q16_ref.py`: exportação de parâmetros do modelo PyTorch e implementação NumPy **bit-a-bit** do mesmo kernel Q16.16 (fallback obrigatório quando não há compilador C no ambiente, conforme cláusula da missão).
- `src/run_microkernel.py`: detecção de compilador, validação Q16.16 vs referência PyTorch (`erro máx < 1e-3`), benchmark 100.000 consultas, gráficos e JSON.

## 3. Critério falsificável (Portão 3)

O micro-kernel C `Q16.16` (`MUL=0`) bate `Euc-FP32 d=64` em latência real (`µs/consulta`) em modo adaptativo e `zero-delta`. Caso não exista compilador C no ambiente, registrar honestamente `compiled=false`, executar o fallback NumPy Q16.16 exato (bit-a-bit) e deixar os fontes C + scripts de build prontos; o veredito de "metal nativo" fica marcado como **não comprovado em binário nativo**, com os números do fallback reportados separadamente.

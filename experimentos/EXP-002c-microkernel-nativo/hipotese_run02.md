# Hipótese — `EXP-002c run_02`: Compilação Nativa C Real (`ziglang cc`) e Prova no Metal

- **ID:** `EXP-002c-microkernel-nativo` (`run_02`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..07`, `EXP-002b/resultados/run_01..02`, `EXP-002c/resultados/run_01`
- **Data de Registro:** 2026-12-18

## 1. Motivação

A `run_01` validou a equivalência Q16.16 (`8,14e-5 < 1e-3`) e a auditoria estática `MUL=0`, mas não havia compilador C no Windows (`compilador_detectado: null`), forçando fallback NumPy interpretado (`12,6 µs` vs `0.20 µs` PyTorch). A `run_02` instala `ziglang` (LLVM/clang) no `.venv`, compila DLLs nativas Windows com `-O3 -march=native -shared`, audita o assembly (`0` `imul`/`mul`), e mede latência real no metal em dois regimes de produção.

## 2. Formulações

1. **Compilador:** `uv pip install --python .venv/Scripts/python.exe ziglang` → `python -m ziglang cc --version` (clang 22.1.8). `src/build_native.py` compila `build/axia_q16.dll`, `build/euc_fp32.dll` (mesmas flags `-O3 -march=native -shared`) e `build/kernel_axia_q16.s`.
2. **Kernel Axia Q16.16 v7 (`src/kernel_axia_q16.c`):** campeão limpo `SparseBanach5/7-Iso16` (sem FWHT/g_spec, passo autônomo), `int32_t` Q16.16 (`1.0 = 1<<16`), projeção de entrada ternária por índices ativos (listas positivas/negativas), núcleo esparso com apenas $K$ somas/subtrações por linha (zero loop sobre zeros), `Shift-Sat` ímpar inteiro, amortecimento `>>1`, `IsoCSD-16` v7 (até 3 termos CSD-2/3), parada adaptativa $\Delta$ L1 (`tau0=1.0`), `CoordFreeze` real (pula o recálculo da linha $i$ se $|h_i-h_{\text{prev},i}|<\eta_{Q16}$) e `Zero-Delta` (`memcmp` do bloco de entrada; em hit devolve cache com `0` ops).
3. **Auditoria dupla:** (i) fonte — região `BEGIN_NO_MUL_INFERENCE…END_NO_MUL_INFERENCE` com `0` caracteres `*` e `0` tokens `mul`; (ii) assembly — `0` instruções `imul`/`mul`/`pmul`/`vpmul` em todo o `.s`.
4. **Baseline justo:** `euc_fp32.c` (32→64→64, ReLU, FP32) compilado com as mesmas flags + `Euc-FP32 d=64` PyTorch 1 thread. Validação C vs PyTorch do Euc registrada.
5. **Validação numérica:** DLL Axia vs PyTorch hard R=8 em 256 consultas: erro máximo absoluto no `tangent` `< 1e-3`; adaptativo + `CoordFreeze` bit-a-bit igual à referência Q16 (`q16_ref_v7`).
6. **Benchmark (100.000 consultas, 1 thread, aquecimento prévio, via `ctypes`):**
   - **Regime A — Interativo (`batch = 1`):** 100k chamadas unitárias (uma consulta por vez).
   - **Regime B — Lote (`batch = 64`):** blocos de 64 consultas reciclados até 100k consultas.
   - Modos: `Euc-FP32 d=64 (C -O3)`, `Euc-FP32 d=64 (PyTorch 1T)`, `Axia-Q16 (R=8)`, `Axia-Q16 (Adaptativo + CoordFreeze, ε=0.15, η=0.05)`, `Axia-Q16 (Zero-Delta)`.

## 3. Critério falsificável (Portão 3)

`c_compilado == true` e `Axia-Q16` (adaptativo + `CoordFreeze` e zero-delta) **bate `Euc-FP32 d=64` (C `-O3` e PyTorch) em latência real (`µs/consulta`) em ambos os regimes**. Veredito honesto em `conclusao_run02.md`.

# EXP-026 — Axia Geração 6: `HermTT-Orbit-⊢` + Tri-Guarda `@cirurgico`

**Status:** confirmado localmente (`run_02`, Ryzen 5 5600GT / AVX2, custo US$ 0,00; `run_01` preservado intacto via SHA-256).

## Resultados medidos

| Métrica | Valor |
| --- | ---: |
| Instruções `MUL` no assembly AVX2 do kernel Gen-6 | `0` |
| Redução de MSE com alinhamento de órbita `B4 wr S4` + H(2) 512 B | `80.81%` |
| MSE H(2) — codebook 32 B / 128 B / 512 B | `13.662` / `3.959` / `1.089` |
| Tucker-TT diádico — compressão / erro relativo | `12.8×` / `1.88%` |
| TT MatVec Q8 — diferença máxima vs exato | `0` |
| IEEB — erro / p95 | `0.0%` / `13.3 µs` (< 20 µs) |
| IEEB intervalos `[1,5)` / `(1,5]` / `[1,5]` / `(1,5)` | `4` / `4` / `5` / `3` |
| C-DAG violações antes / depois do reparo silencioso | `2` / `0` |
| Portão Atômico ⊢ — ECE (LUT Q8.8, 0 MUL) | `0.0023` (<= 0,015) |
| C-DAG — reparo silencioso / barreira de papéis / vazamento filtrado | `True` / `True` / `True` |
| Portões totais | `OK` |

## Leitura

- O alinhamento de órbitas hiperoctaédricas (384 permutações com sinal por bloco) leva o resíduo para
  a célula central do codebook H(2); os codebooks de 32 B / 128 B / 512 B cabem em L1-D e reduzem o MSE
  monotonicamente.
- O kernel `axia_gen6_avx2.c` compilado com `ziglang cc -O3 -march=native` não possui nenhuma instrução
  de multiplicação; a LUT de quadrados de 512 B realiza a métrica hermitiana `|dx+i dy|²` com somas.
- O Tri-Guarda `@cirurgico` mantém `IEEB` 100% exato e abaixo de 20 µs, `ECE = 0.0023` na LUT
  inteira Q8.8, repara restrições violadas do C-DAG sem vazar notas internas e isola papéis
  `system/user/assistant`.

Artefatos: `resultado_exp026_run_02.json`, `resumo_exp026_run_02.csv`, `exp026_hermtt_triguarda_run_02.png`.

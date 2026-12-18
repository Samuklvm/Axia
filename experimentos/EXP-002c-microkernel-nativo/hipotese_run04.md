# Hipótese — `EXP-002c run_04`: Micro-Kernel Nativo v4 (`AnisoCSD2-16` + AVX2 `batch=64` + Multi-Thread + Busca 2.600 Nós)

- **ID:** `EXP-002c-microkernel-nativo` (`run_04`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..09`, `EXP-002b/resultados/run_01..04`, `EXP-002c/resultados/run_01..03`
- **Data de Registro:** 2026-12-18

## 1. Motivação e correção de seleção

A `run_03` cravou os alvos de metal (`0,446 µs` batch=1 e `0,111 µs` batch=64 no Adapt+CF, `44,6 ns` Zero-Delta, `0` multiplicações no assembly v3), mas usou o modelo `SB5-Dual10-Iso16` treinado em `bal_b2_L8` com `c=0,25` hardcoded (`mAP_hard = 0,501`, longe do selecionado real em `c*_J=0,05`). A `run_04` corrige isso: carrega automaticamente o campeão da `EXP-002 run_09` na curvatura `c*_J` realmente selecionada (para `bal_b2_L8`, seed 42) e verifica no smoke test `mAP_hard ≥ 0,90` antes de qualquer benchmark. O campeão `run_09` é `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` (`c*_J=0,05` em `bal_b2_L8`, `mAP_hard=0,9569` na execução selecionada).

## 2. Formulações

1. **Kernel v4 (`src/kernel_axia_q16_v4.c`, DLL `build/axia_q16_v4.dll`, assembly `build/kernel_axia_q16_v4.s`):** `DualSparse` (`W_in` Top-$K_{\text{in}}$ + `W_core` Top-$K_{\text{core}}$), `p_i∈{1,2}`, `tau0=4.0`, parada Δ, `CoordFreeze`, Zero-Delta e **readout anisotrópico por coordenada** `(e1, e2, s2)` — no máximo 2 termos CSD e 1 ADD/SUB por coordenada (para `AnisoShift-8`, `s2=0` e 1 shift puro). O caminho de consulta única usa produto ternário vetorizado em colunas (`vpsignd`) e o `batch=64` usa `__m256i` inteiro (8 consultas por registrador, apenas add/sub/shift/min/max/blend). O kernel v3 (`axia_q16_v3.dll`/`kernel_axia_q16_v3.s`) e o legado v7 são preservados.
2. **Auditoria dupla de `MUL=0`:** (i) fonte — região `BEGIN_NO_MUL_INFERENCE…END_NO_MUL_INFERENCE` com `0` `*` e `0` tokens `mul`; (ii) assembly `kernel_axia_q16_v4.s` inteiro com **`0` instruções `mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*`**.
3. **Validação numérica:** DLL v4 vs PyTorch FP32 `<1e-3` e vs referência `q16_ref_v4` **bit-exata `0.0`** (estático, adaptativo+`CoordFreeze`, lote quebrado `n=50`, `p_i=2`, funções de consulta única e `Zero-Delta`); `pytest src/test_exp002c_run04.py` mais regressões `run_01..03`.
4. **Benchmark 100.000 consultas:**
   - **Regime A** (`batch=1`, 1 thread) e **Regime B** (`batch=64`, 1 thread) vs `Euc-FP32 C -O3`, `Euc-FP32 PyTorch 1T` e histórico `run_02`/`run_03` (Static R8, Adapt+CF, Zero-Delta);
   - **Regime C** (escala multi-thread): throughput total real em `1T`, `4T`, `8T` para `batch=64` (Axia v4 Adapt+CF e Euc C);
   - **Regime D** (ponta-a-ponta): codificação da consulta com `Axia-Q16 v4 Adapt+CF` + recuperação exata top-10 em índice de 2.600 nós (`axia_full_ast_large`, features reais), comparado ao pipeline Euc C + busca L2.

## 3. Critérios

- Smoke de seleção: `mAP_hard ≥ 0,90` no modelo campeão exportado em `c*_J` real (bloqueante: falha explicitamente se `<0,90`);
- `0` multiplicações na fonte e no assembly v4; erro `<1e-3` vs PyTorch e `0.0` exato vs `q16_ref_v4`;
- manutenção do Portão 3 (Adapt+CF e Zero-Delta batem Euc C e PyTorch nos dois regimes) e registro honesto dos regimes C/D mesmo se algum ganho não se confirmar.

Veredito honesto em `conclusao_run04.md` com os números reais de `resultados/run_04/`.

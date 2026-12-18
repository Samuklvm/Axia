# Hipótese Científica — `EXP-002 run_08`: `DualSparse` + `IsoCSD-16` v8 + Amortecimento `p_i` + `tau0=4.0`

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_08`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v8)
- **Dependências Imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01/` … `run_07/`, `EXP-002b/resultados/run_01..02/`, `EXP-002c/resultados/run_01..02/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-18

## 1. Diagnóstico que motiva a rodada

A `run_07` confirmou **B7 (24/24)**: o atrator autônomo sem `FWHT`/`g_spec` eliminou o ciclo de período 2 (`λ̂=-0.1587±0.0059` em `K=5`, `||Δh_128||_1=2.29e-8`, norma máx. `4.0`, mAP plano em `R=8→128`). Porém **A7/C7/D7 foram refutados** por três gargalos identificados:
1. `alpha_soft` colapsava para `0.08–0.11` antes da projeção mínima `0.25` da tabela v7, gerando choque de ~3× na leitura quantizada.
2. A raiz travava em `root_max=8` porque `tau0=1.0` era pequeno frente a `||h||_1` das folhas (~40–60), impedindo a parada adaptativa na raiz.
3. Os ADDs/SUBs adaptativos (`~1632`) superavam o controle `Static-v7` (`~1354`) porque `W_in` era densa (~624 nnz).

## 2. Formulações v8

- **`IsoCSD-16` v8 (4 bits, MUL=0):** tabela de 16 escalas em `[0.25, 1.5]` com gap máximo `0.125` — `[0.25, 0.3125, 0.34375, 0.375, 0.40625, 0.4375, 0.5, 0.5625, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.375, 1.5]` — todas em CSD-2/3 exato (≤3 shifts + ≤2 add/sub por coordenada). Escalar único `u`: `alpha_soft = 0.25 + 1.25*sigmoid(u)`, init `0.50` (`u=log(0.2/0.8)`), `wd=0`; leitura quantizada por STE já a partir do passo `80`; garantia analítica `|alpha_hard - alpha_soft| ≤ 0.0625`.
- **`DualSparse` (MUL=0):** projeção de entrada ternária `W_in` com **Top-K_in exato por linha** (`K_in=10` em `SB5-Dual10`; `K_in=12` em `SB5-Dual12` e `SB7-Dual12`) via STE; núcleo esparso `W_core` Top-K_core (`K_core=5/7`). `fixed_adds` cai para `480/544` e `adds_subs_R8` para `3552/3616/4128`.
- **Amortecimento diádico por coordenada `p_i ∈ {1,2}`:** `p_soft = 1 + sigmoid(p_logits)`, `p_hard = 2` se `p_soft ≥ 1.5` senão `1`; STE com valor forward `p_hard` (corrigido: `p_used = p_soft + (p_hard - p_soft).detach()`), `1 bit/coord = 32 bits`, passo `h + (u_clip - h)/2^{p_i}` via `ldexp`/shift (MUL=0).
- **Parada adaptativa com `tau0=4.0`:** denominador `max(||h||_1, 4.0)`; peso extra de equilíbrio na raiz `0.05*||h_1(root) - h_0(root)||_1`.
- **Perda v8:** `450` passos, `AdamW lr=0.04`, warmup `25`, cosseno até `0.004`, `grad_clip=2.0`, `quant_warmup_steps=80`, `wd=1e-4` apenas em pesos `W`; batch `2048 = 65% uniformes + 15% locais (d_T≤2) + 20% ancestrais` (512 anc, 256 arestas); `λ_dist=1.50`, `λ_anc=0.90`, `λ_rad_anc=0.15` (`m_rad=0.08`), `λ_gromov=0.18`, `λ_root=0.12`, `λ_rad=0.15` (casca `[0.74, 0.96]`), `λ_eq=0.25` (`stopgrad`) + `0.05*||h_1(root)-h_0(root)||_1`, multi-passo `0.35` (`R/2`) + `0.65` (`R`).
- **Memória (`d=32`, `d_in=32`):** `5728.16 bits = 0.6992 KB = 2.854%` de `Euc-FP32 d=64` (inclui 32 bits de `p_i`), `MUL=0`.

## 3. Protocolo

- **Grade:** 3 modelos novos (`Hyp-T3-SB5-Dual10-Iso16-R8`, `Hyp-T3-SB5-Dual12-Iso16-R8`, `Hyp-T3-SB7-Dual12-Iso16-R8`) + controle `Hyp-T3-Shift-Static-v8` (`d=32`) × 4 árvores (`bal_b2_L8`, `bal_b3_L6`, `bal_b4_L5`, `irregular_n600`) × 4 curvaturas (`0.05, 0.1, 0.25, 0.5`) × 3 seeds = **192 treinos** + **48 pós-treinos** em `c*_J` (extrapolação `16×` `R=8→128`, parada Δ, `CoordFreeze`, Zero-Delta, `OOD-UltraHard`, latência CPU).
- **Integridade:** snapshot SHA-256 de todos os resultados anteriores antes/depois; nenhuma alteração em `run_01..07`, `EXP-002b run_01..02`, `EXP-002c run_01..02`.

## 4. Critérios Falsificáveis (Portão 1 — 4/4)

| Critério | Validação | Refutação |
| --- | --- | --- |
| **A8** | Ao menos um modelo novo em `d=32` (`<3%` bits, `MUL=0`): mAP `≥0.91` (std `≤0.06`), distorção `≤0.23`, MAE LCA `≤0.65` e erro base de ancestralidade `≤0.05` | Nenhum modelo novo fecha todas as condições |
| **B8** | 100% de convergência (16× por modelo novo): `||Δh_128||_1 < 1e-6`, `λ̂ < 0`, queda de mAP `≤0.02`, `||h_t||_∞ ≤ Λ` | Qualquer violação |
| **C8** | Economia `≥30%` com queda de mAP `≤0.015`, `0` ops em zero-delta, `root_max < 8.0` e ADDs/SUBs adaptativos + `CoordFreeze` `≤ Static-v8` (referência lida de `ops_agregado["adds_subs_R8_mean"]`) | Nenhuma configuração atinge |
| **D8** | AUROC `OOD-UltraHard ≥ 0.85` **e** redução de erro de ancestralidade `≥45%` em 80% de cobertura seletiva | Qualquer condição falha |

Vereditos honestos em `conclusao_run08.md` com os números reais de `resultados/run_08/`.

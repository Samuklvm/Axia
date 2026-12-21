# EXP-012 — Borda do caos / Gramática de Hopf (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp012_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- RPSP-dPhi (NARMA-10): MSE por ρ = `0,000518` (ρ=0,42), `0,000171` (ρ=0,88), `0,000190` (ρ=1,33) contra MLP ternário estático de mesmo bit `0,014198` → ganho de borda do caos `98,8%`.
- RPSP-dPhi (NARMA-20): MSE `0,000579/0,000265/0,000293` contra `0,030564` → ganho `99,13%`; controle IID estático não vence (`reservatorio_vence=false`).
- Overhead tANS `0,037 bpw` (≤0,05); HOGW-dPhi `density_bpw = 0,0625`; `mgg_matriz_bytes = 0`.
- Assembly dos kernels `rpsp_mgg` (780 linhas) e `hogw_slp` (522 linhas): `0` MUL; total `0` MUL e `0` DIV no scan atual.
- Escopo: prova sintética/local de reservatório; não integrado ao chat.

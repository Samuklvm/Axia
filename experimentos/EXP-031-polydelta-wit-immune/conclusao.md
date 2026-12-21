# EXP-031 — PolyΔ + WIT-Immune (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_02/resultado_exp031_run_02.json` (nenhum arquivo em `resultados/` foi alterado).

- PolyΔ Q24.8 (10.000 nós): `0` MUL e `0` DIV no assembly (1.593 instruções auditadas); layout completo p50 `125.383,9 µs` vs Δ=0 p50 `1,9 µs` (ganho `65.991,53×`); fast-path `200` hits OK.
- Raiz Q24.8: `w_q=204800`, `h_q=184320` = `800×720 px`; layout demo/inc zero OK; motivos claros OK.
- WIT/WASI: parser WIT OK e entrada inválida rejeitada; `wasmtime` disponível; WASI real executou módulo de `163 B` com stdout `axia-wasi-real` em modo `wasmtime_wasi_sandbox`.
- Supply-chain: `8/8` ataques bloqueados (`100%`); import GitHub pinado por SHA-40 e mutável rejeitado.
- Escopo: kernel/biblioteca e sandbox WASI reais; a UI `polydelta/status` passou a auditar o assembly real na v0.6.6 (não é mais dict fixo).

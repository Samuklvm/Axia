# EXP-037 — Conclusão (`run_01`, Axia `v0.6.7`)

- **Resultado:** `APROVADO (3/3 gates)` em `73.37s` (100% local, US$ 0,00).
- **G1 (Forja Anti-Crash):** `mmap_used=False`, `readinto_calls=5406`, `threads_limit=4`, `watchdog_75pct_ok=True`, `L0 min_cos=0.993215`, `L1 min_cos=0.993103`, `896` especialistas MoE no 3-Tier SC-SLBF (`H=8, K=14, M=578, tail=296`), BLAKE3 `100%`.
- **G2 (Ponte Híbrida Kimi):** motor `kimi_k31_axpkg65` em subprocesso limpo com `RSS pico=50.86 MiB <= 200 MiB`, `KDA` double-buffer `<= 6 MiB`, `Gated DSA` `0-MUL/0-DIV`, `Block AttnRes`, `MoE` sob demanda (`0` NaN/Inf) e template oficial Kimi.
- **G3 (Mako Studio & Integridade):** seletor `kimi_k31_axpkg65` validado via `axia check` e `EXP-001..036/resultados/` 100% intactos.

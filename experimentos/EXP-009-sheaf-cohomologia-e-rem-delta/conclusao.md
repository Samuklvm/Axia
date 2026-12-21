# EXP-009 — Sheaf-⊢ + REM-ΔW (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp009_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- Assembly nativo: `847` linhas, `0` MUL (`zero_mul_assembly=true`).
- Benchmark com `2.000` consultas (`1.200` consistentes, `500` erro de compressão, `300` contradições): AUROC Sheaf H1 `1,0`, AUROC xtalk `1,0`.
- Latência: p50 `7,2 µs`, p95 `13,3 µs` (`latency_under_10us=true` para o critério do experimento); `conformal_alpha=0,05`.
- REM-ΔW: `5` merges preservando certificado de Banach, taxa de esquecimento média `0,0%`; `TaintGuard` OK.
- Escopo: prova sintética/local do orquestrador Sheaf-⊢/REM-ΔW (o chat usa heurística lexical/estrutural, não cohomologia completa).

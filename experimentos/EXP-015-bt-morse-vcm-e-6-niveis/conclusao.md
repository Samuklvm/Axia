# EXP-015 — Bruhat-Tits / Morse / VCM 6 níveis (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp015_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- Assembly nativo: `3.376` linhas, `0` MUL (`zero_mul_assembly=true`) e `0` DIV no scan atual.
- Bruhat-Tits T2: `0` violações ultramétricas (desigualdade forte) em 200.000 triplas; latência `0,203 ns` por v2.
- B8 bundle: `0` holonomia não nula consistente (consistente zero); latência B8 `1,853 ns`.
- Paginação 256 KiB: p50 `0,0281 ms`, p95 `0,0617 ms`, p99 `0,0917 ms`; 6 níveis com `0` violações de monotonicidade/segurança.
- Escopo: prova sintética de estrutura hierárquica/paginação; não é o runtime de inferência.

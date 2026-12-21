# EXP-010 — Lie-Carnot / Lyndon (CLS-ΔΦ) (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp010_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- Assembly nativo: `706` linhas, `0` MUL (`zero_mul_assembly=true`) e `0` DIV no scan atual.
- `sl32`: dimensão/rank de saturação `1023/1023` (`100,0%`); determinante exato `1`.
- Reversão Q16 com erro `0`; dicionário Lyndon com `1.536 B`, `bpw = 0,1885`; `lyndon_mse = 0,0`; `64` comutadores (16 revertidos no benchmark).
- Escopo: experimento sintético de codec/álgebra de Lie; não integrado ao motor de inferência.

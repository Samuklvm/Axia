# EXP-013 — QCM-Morph + SFO-J3 (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp013_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- Assembly nativo: `3.044` linhas, `0` MUL (`zero_mul_assembly=true`) e `0` DIV no scan atual.
- QCM-Morph: rank `128/128` (cheio); MSE inicial `44.469.706,3` → final `0,53` (queda `100,0%`); projeção em Ammann-Beenker sem multiplicação.
- SFO-J3: `5/5` Catalan separados sem posição; latência Singer `4,13 ns`; `effective_bpw = 0,000325` para PG(2,32).
- Escopo: experimento sintético de morfologia/compressão; não usado no pipeline de inferência.

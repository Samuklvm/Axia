# EXP-014 — DEMS-TRS / Hopfield-Sobol (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp014_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- Assembly nativo: `3.271` linhas, `0` MUL (`zero_mul_assembly=true`) e `0` DIV no scan atual.
- DEMS: recall `100,0%` (512 consultas, ruído 10%), latência por bucket `1,619 µs`.
- Sobol (dimensão 3, 256 lanes): RMSE `0,001925` (L=256, critério ≤0,011), ganho `18,432×`; acumulador AVX2 OK.
- TRS: hit de especulação `83,2%`, escalonamento `16,8%`, `1.168` passes especulativos, taxa de erro `0,0%`.
- Escopo: experimento sintético de memória associativa/amostragem; não integrado à Aria.

# EXP-030 — Self-hosting DDC (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp030_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- `Stage0_Py == Stage0_C99` (saídas iguais); `Stage1_C` compilado a partir de Py e C99 tem SHA-256 idêntico `665ba73799949fb9868c3f0c3ee0e9ba31391d5999927d449c5c3c4bba8ef5a4`.
- Ponto fixo DDC: `Stage1_output == Stage2_output == 2a9890b90feab7bac5649b890bc5f0daec0eba6b5b0a0784f18cf93b6e5239ea`; `Stage1==Stage2`; executável `208.384 B`; bundle `.ax` `36.984 B` (SHA-256 `e1581fe1…`).
- Desempenho: compilação `433,2/40,63/868,12/876,8 ms` (Stage0 Py/C99, Stage1, Stage2); RAM de compilação `20,36 MiB`; cold boot mediano `5,29 ms` / máx `24,09 ms`.
- `4/4` programas executados sem Python (`programs_without_python=true`), zero MUL aritmético, `@mul_zero` rejeitado estaticamente, bilíngue PT/EN e BLAKE3 canônico OK.
- Escopo: DDC real em subconjunto (hello/fib/calc/strings + self-compile); o app completo continua no interpretador Python `.ax`.

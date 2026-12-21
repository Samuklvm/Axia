# EXP-011 — Eisenstein-Kerdock-SMUX (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp011_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- Assembly nativo: `827` linhas, `0` MUL (`zero_mul_assembly=true`) e `0` DIV no scan atual.
- Constelação `Z[ω]` com `μ6`: SQNR `10,453 dB`; ganho Eisenstein sobre QPSK `3,403 dB` (SQNR QPSK `7,049 dB`).
- Curva IHT: coerência Kerdock-SMUX `1,0` em M=4/8/16; `bpw` cresce de `0,1904` a `0,2072` (L=0,04..0,32); zona segura L≤0,16 com cosseno mínimo `1,0`.
- Colapso em L≥0,32 (cosseno `0,0`) e AUROC de alarme de xtalk `0,9959` (≥0,92); chamadas de kernel OK.
- Escopo: experimento sintético de modulação/codec; não usado no runtime da Aria.

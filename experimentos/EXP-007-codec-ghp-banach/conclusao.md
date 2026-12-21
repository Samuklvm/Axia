# EXP-007 — Codec GHP-Banach (resumo raiz)

Resumo preenchido na v0.6.6 a partir de `resultados/run_01/resultado_exp007_run_01.json` (nenhum arquivo em `resultados/` foi alterado).

- Assembly nativo: `2.266` linhas, `0` instruções MUL (`zero_mul_assembly=true`).
- Golay(11,6): `729` codewords, distância mínima `5` (corrige 2 erros), tabela de decodificação `2.005 B`.
- Compressão (400 blocos, bloco de 56 B): `bpw_sem_kb = 0,4542`; `bpw_zstd_estimado = 25,3429`; referências FP16 `16,0 bpw` e Q4 `4,0 bpw`.
- Reconstrução: cosseno médio `0,8951`, MSE médio `4.528.153.361,15`; wavelet53 com erro máximo `0` e latência `14,48 µs/bloco`; codec `442,12 µs/bloco`.
- Escopo: experimento sintético/local de codec; não é usado como codec do runtime de inferência da Aria.

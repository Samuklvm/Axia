# EXP-027 — `MerkleABT-QType-ΔLens`: BLAKE3 ARX, Q-TPDA, CEGIS `??` e Lentes

**Status:** confirmado localmente (`run_01`, Ryzen 5 5600GT, custo US$ 0,00).

## Resultados medidos

| Métrica | Valor |
| --- | ---: |
| Vetores oficiais BLAKE3 ARX (0-MUL) | `True` |
| Invariância PT-BR/EN + renomeação | `True` (`a07ae154e2d9667d…`) |
| SCC mutuamente recursivo (par/ímpar ↔ even/odd) | `True` (`1d4432190ceaacb1…`) |
| Q-TPDA — classes / máscara L1-D | `384` / `16000 B (15.62 KiB)` |
| Q-TPDA — instruções MUL no assembly | `0` |
| Q-TPDA — latência p50 | `0.0247 µs/token` (< 10 µs) |
| Q-TPDA — sintaxe/tipo/capacidade bloqueados | `True` |
| CEGIS `??` — constantes verificadas exaustivamente (65.536 valores) | `True` |
| CEGIS — candidatos / podados por intervalo / MUL | `5` / `123` / `0` |
| Lentes incrementais — verificações / violações nas 4 leis | `6720` / `0` |
| Parser/`axia check` Gen-6 (decoradores, `??`, `Lente[S,V]`) | `True` / `True` |

## Síntese CEGIS (BV16, 0 MUL)

- `7` → `(x << 5) - (x << 4) - (x << 3) - x` (verificado=True, podados=22)
- `37` → `(x << 6) - (x << 5) + (x << 2) + x` (verificado=True, podados=31)
- `45` → `(x << 6) - (x << 4) - (x << 2) + x` (verificado=True, podados=36)
- `100` → `(x << 8) - (x << 7) - (x << 5) + (x << 2)` (verificado=True, podados=22)
- `255` → `(x << 10) - (x << 9) - (x << 8) - x` (verificado=True, podados=12)

## Leitura

- O hasher canônico usa BLAKE3 em ARX puro (sem multiplicação), variáveis por índice de De Bruijn e
  resolução de SCC; programas equivalentes em PT-BR/EN e com nomes trocados geram o mesmo digest.
- Q-TPDA particiona tokens em 384 classes contíguas com máscara de 16.000 B (15,62 KiB) e executa em
  `0.0247 µs/token` com 0 MUL no assembly AVX2.
- CEGIS sintetiza `??` como somas/subtrações de shifts e prova exaustivamente em BV16; as 4 leis de
  `Lente[S,V]` (GetPut, PutGet, PutPut, Comutatividade ∂Δ) têm 0 violações.
- O parser e o `axia check` reconhecem nativamente `@cirurgico`, `@uma_gpu`, `@persistente`,
  `@reversivel`, `@excelencia`, o buraco `??` e o tipo `Lente[Texto, Inteiro]`.

Artefatos: `resultado_exp027_run_01.json`, `resumo_exp027_run_01.csv`, `exp027_merkle_qtpda_cegis.png`.

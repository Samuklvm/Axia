# EXP-031 — PolyΔ-WIT-Immune: layout Q24.8 0-MUL/0-DIV, WIT/WASI 0.3 e `@github` pinado

**Status:** confirmado localmente (`run_01`, Ryzen 5 5600GT, custo US$ 0,00).

## Resultados medidos

| Métrica | Valor |
| --- | ---: |
| Benchmark incremental — nós | `10000` |
| Instruções MUL / DIV no assembly do kernel Q24.8 | `0` / `0` |
| Layout completo (mediana) / Δx=0 (mediana) | `119740.9` µs / `1.9` µs |
| Speedup Δx=0 (zero recálculo) | `63021.53`× |
| Δx=0 — recálculo de nós / fast-path hits | `0` / `200` |
| WIT parser/validador (WASI 0.3) | `True` (inválido rejeitado: `True`) |
| wasmtime disponível no host | `False` (senão isolamento por capacidades, honesto) |
| `@github` SHA completo aceito / `@main` rejeitado | `True` / `True` |
| Ataques supply-chain bloqueados | **`8/8` (`100.0%`)** |
| Portões totais | `OK` |

## Bateria de 8 ataques supply-chain

- `exfiltracao_segredo` (Segredo<T>/TaintGuard): bloqueado=True — 
- `tag_mutavel` (@github): bloqueado=True — ref nao imutavel rejeitada: 'main' (exige SHA completo de 40 hex)
- `path_traversal` (filesystem): bloqueado=True — path traversal bloqueado: fora da raiz de capacidade
- `fork_bomb` (@orcamento): bloqueado=True — fork bomb/blowup de processos: excede @orcamento (<= 6 threads, 0 filhos)
- `rede_nao_declarada` (WIT capabilities): bloqueado=True — 
- `prompt_injection_metadado` (TaintGuard): bloqueado=True — prompt injection em metadado bloqueada por TaintGuard
- `overflow_memoria` (@orcamento): bloqueado=True — overflow de memoria: 4096 MiB > 200 MiB
- `escalacao_permissao` (capabilities): bloqueado=True — escalacao de permissao: admin nao concedido; escrita/leitura de filesystem nao declarada

## Leitura

- O kernel `axia_native/csrc/polydelta_q24_8.c` opera em Q24.8 com somas, shifts e
  subtrações; o assembly (`-O3 -march=native`) tem **0 MUL e 0 DIV**. O estado incremental
  DBSP retorna fast-path quando Δx=0, com **zero recálculo** de nós.
- `axia_lang/wit_bridge.py` valida `.wit`/WASI 0.3, impõe `NaoConfiavel<T>` e `@orcamento`,
  e usa wasmtime quando disponível ou isolamento por capacidades reportado honestamente.
- `importar github("owner/repo@sha")` exige SHA completo de 40 hex; tags mutáveis são
  rejeitadas e metadados passam por TaintGuard.

Artefatos: `resultado_exp031_run_01.json`, `resumo_exp031_run_01.csv`, `exp031_polydelta_wit_immune.png`.

# EXP-029e — Axia-Forge-K3.1 Cloud Kit: Kimi-K3.1-Pro (93L/96S, 1,561 TB, W_gate 896 experts)

**Status:** kit validado em dry-run local (`run_01`, custo zero, sem baixar pesos) e fluxo `full` validado offline em shards sintéticos L19–L20 (`mako/tests/test_engine_k31_cloud.py`).

## O que foi entregue

- [`scripts/cloud_forge_k31_exp029e.py`](../../scripts/cloud_forge_k31_exp029e.py):
  - `--dry-run-plan` (apenas plano + `resultado_exp029e_plan.json`/`.md`; não aprova o full);
  - `--mode dry-run` (5 portões locais; grava `resultado_exp029e_dryrun.json` com `aprovado` + fingerprint);
  - `--mode full --profile A|B|C` (exige dry-run aprovado de mesmo fingerprint, salvo `--force`; adquire **somente os shards de L19–L20** em subprocesso isolado; valida `W_gate` 896 experts no header real; forja L19–L20 via `axia_forge/shardstream_k31.py --worker` com rANS bit-exato + páginas 256 KiB seladas BLAKE3 e marcadores `layer_XX.blake3.done`);
  - `--simulate-topology`: gera a topologia declarada 93L/96S/1,561 TB/896 experts para validar o kit offline (marcada como `indice.simulado: true`).
- [`docs/guia_forja_k31_nuvem.md`](../../docs/guia_forja_k31_nuvem.md): guia operacional completo (pré-requisitos, comandos, portões, perfis, trava, saídas e auditoria).

## Resultado do dry-run (`run_01/resultado_exp029e_dryrun.json`)

| Métrica | Valor |
| --- | ---: |
| Modelo | `moonshotai/Kimi-K3.1-Pro` |
| Topologia (índice simulado declarado) | `93 camadas / 96 shards / 1.561 TB` |
| Pico de temporários (ShardStream) / teto | `45,431 GiB` / `≤ 80 GiB` |
| Foco L19–L20 (shards) | `kimi-k31-00020-of-00096`, `kimi-k31-00021-of-00096` (2 shards) |
| G1 rANS bit-exato / G2 páginas 256 KiB BLAKE3 | `True` / `True` |
| G3 plano 93L/96S ≤ 80 GiB / G4 W_gate 896 experts | `True` / `True` (metadata do índice declarado) |
| G5 trava dry-run (`aprovado=true` + fingerprint) | `True` |
| `portoes_ok` / `aprovado` | `True` / `True` |

## Validação do fluxo full (offline, shards sintéticos L19–L20)

Coberta por `mako/tests/test_engine_k31_cloud.py::test_cloud_forge_exp029e_trava_gate_e_full_offline_l19_l20`:
`W_gate` verificado por header `safetensors` real (`shape[0] == 896`), trava bloqueando full sem dry-run aprovado (`rc=2`), aquisição em subprocesso (`pid` real, `somente_L19_L20=true`, exatamente 2 shards), forja L19 e L20 em subprocessos com páginas 256 KiB válidas e marcadores `.blake3.done`.

## Honestidade

- O `run_01` versionado usa **topologia declarada** (índice simulado), pois o índice real do modelo não é baixado nesta máquina; na nuvem, rode `--mode dry-run --index <model.safetensors.index.json real>` para gerar o dry-run aprovado com o fingerprint real antes do `--mode full`.
- Nenhum peso `.safetensors`/`.axpkg`/`.axk3` é rastreado no Git; o workspace `full_<perfil>_work/` é local à execução.

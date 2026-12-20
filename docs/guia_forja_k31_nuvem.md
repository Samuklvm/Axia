# Guia de Forja na Nuvem — `EXP-029e` Kimi-K3.1-Pro (Axia-Forge-K3.1)

Este guia descreve o **kit nuvem** [`scripts/cloud_forge_k31_exp029e.py`](../scripts/cloud_forge_k31_exp029e.py)
para validar e forjar o `moonshotai/Kimi-K3.1-Pro` (**2,78T parâmetros**, **1,561 TB MXFP4**,
**93 camadas / 96 shards**, **W_gate com 896 experts**) sem baixar o modelo inteiro na
máquina local e sem commitar pesos no Git.

O kit executa três etapas:

1. **Dry-run local (custo zero):** lê `model.safetensors.index.json`, roda o planejador
   `ShardStream` com teto rígido de **≤ 80 GiB** de temporários, valida rANS bit-exato,
   páginas de 256 KiB seladas BLAKE3, topologia 93L/96S e **W_gate 896 experts**, e grava
   `resultado_exp029e_dryrun.json` com `aprovado: true` + fingerprint do índice.
2. **Trava lógica:** `--mode full` **recusa** rodar sem um `resultado_exp029e_dryrun.json`
   aprovado com o mesmo fingerprint; somente `--force` explícito ignora a trava.
3. **Forja full (L19–L20):** baixa **somente os shards das camadas 19 e 20** em
   **subprocesso isolado** (com retomada por `.part`/HTTP Range), confirma W_gate 896
   experts no header real do shard e forja L19 e L20 em outro subprocesso
   (`shardstream_k31.py --worker`) com rANS adaptativo bit-exato + páginas 256 KiB
   seladas BLAKE3 e marcadores atômicos `layer_XX.blake3.done`.

---

## 1. Pré-requisitos

- Python 3.10+ com as dependências do projeto (`numpy`, `requests`, `psutil`; `axia` no `PYTHONPATH` ou rodando da raiz).
- Índice `model.safetensors.index.json` do modelo alvo (baixe apenas o JSON do repositório
  Hugging Face; ele tem poucos MB e não contém pesos).
- Espaço em disco para os shards de L19–L20 (≈ 2 shards ≈ 32,5 GiB no Kimi-K3.1-Pro) e
  para o workspace de forja (`<out-dir>/full_<perfil>_work/`).
- Nenhum peso `.safetensors`/`.axpkg`/`.axk3` deve ser commitado (já cobertos pelo `.gitignore`).

## 2. Dry-run e plano (sem baixar pesos)

```bash
# 1) Plano apenas (não aprova o modo full; grava resultado_exp029e_plan.json + .md)
python scripts/cloud_forge_k31_exp029e.py --dry-run-plan \
  --index caminho/para/model.safetensors.index.json \
  --config caminho/para/config.json \
  --out-dir experimentos/EXP-029e-kimi-k31-cloud-kit/resultados/run_01

# 2) Dry-run completo (5 portões; grava resultado_exp029e_dryrun.json aprovado)
python scripts/cloud_forge_k31_exp029e.py --mode dry-run \
  --index caminho/para/model.safetensors.index.json \
  --config caminho/para/config.json \
  --out-dir experimentos/EXP-029e-kimi-k31-cloud-kit/resultados/run_01
```

Para validar o kit **offline** na topologia declarada (93 camadas / 96 shards / 1,561 TB /
896 experts), sem alegar leitura de um índice remoto:

```bash
python scripts/cloud_forge_k31_exp029e.py --simulate-topology --mode dry-run
```

O JSON gerado marca `indice.simulado: true` e registra explicitamente que a topologia foi
declarada a partir da ficha do modelo. No artefato versionado
`experimentos/EXP-029e-kimi-k31-cloud-kit/resultados/run_01/resultado_exp029e_dryrun.json`
o dry-run foi executado assim (5/5 portões, pico `45,431 GiB ≤ 80 GiB`, L19–L20 =
shards `kimi-k31-00020-of-00096` e `kimi-k31-00021-of-00096`). Na nuvem, substitua
`--index`/`--config` pelos arquivos reais baixados do repositório do modelo antes de
aprovar o dry-run que libera o modo full.

### Portões do dry-run

| Portão | Critério |
| --- | --- |
| **G1 `G1_rans_bitexato`** | rANS adaptativo (Ordem-0 vs Delta-rANS) com canonicalização `-0.0 → +0.0`; roundtrip bit-exato. |
| **G2 `G2_paginas_256kib_blake3`** | Páginas alinhadas de 256 KiB, selos BLAKE3-256 válidos, unpack bit-exato e tamper detectado. |
| **G3 `G3_plano_80gb_93L_96S`** | Índice lido de `model.safetensors.index.json`: 93 camadas, 96 shards, 1,561 TB; pico de temporários ≤ 80 GiB; foco restrito a L19–L20 (≤ 2 shards) e marcadores de retomada. |
| **G4 `G4_w_gate_896_experts`** | Evidência real de `W_gate` com 896 experts: `config.json` (`n_routed_experts`/`num_experts`), `metadata` do índice ou header `safetensors` do shard (`shape[0] == 896` para tensor `*.gate.weight`). Sem evidência, o portão falha (não simula). |
| **G5 `G5_trava_dry_run`** | Só existe `aprovado: true` se G1–G4 passarem; o fingerprint BLAKE3 do índice fica gravado para a trava do modo full. |

## 3. Modo full (perfil A/B/C)

```bash
# Perfil A (Lossless Bit-Exact), B (REAP-Fisher + HermTT) ou C (cartucho 8 GiB + páginas frias)
python scripts/cloud_forge_k31_exp029e.py --mode full --profile A \
  --index caminho/para/model.safetensors.index.json \
  --config caminho/para/config.json \
  --shards-dir /dados/shard_cache          # opcional: usa shards já baixados localmente
  --out-dir experimentos/EXP-029e-kimi-k31-cloud-kit/resultados/run_01
```

Sem `--shards-dir`, o script calcula os shards que contêm tensores de L19 e L20 a partir
do `weight_map` e chama um **subprocesso de aquisição** (`--acquisition-worker`) que baixa
**somente esses arquivos** de `https://huggingface.co/<modelo>/resolve/main/<shard>` com
retomada (`.part` + `Range`). Com `--shards-dir`, o mesmo worker apenas copia os shards de
L19–L20 para o workspace (útil em nós sem internet ou em testes offline).

Em seguida:

- o header real dos shards é lido para confirmar `W_gate` com 896 experts;
- os bytes crus dos tensores de L19 e L20 são concatenados em `layer_19.bin` / `layer_20.bin`;
- cada camada é forjada em um subprocesso isolado (`axia_forge/shardstream_k31.py --worker`)
  gerando `layer_XX.axk3` (rANS + páginas 256 KiB BLAKE3) e `layer_XX.blake3.done`;
- o resultado consolidado sai em `resultado_exp029e_full_<A|B|C>.json` com todos os
  portões e evidências (`pid` do subprocesso, hashes, páginas, razão rANS, tempos).

### Perfis

| Perfil | Nome | Uso no kit |
| --- | --- | --- |
| **A** | Lossless Bit-Exact | rANS bit-exato + páginas 256 KiB seladas BLAKE3 (núcleo sem perda). |
| **B** | REAP-Fisher + HermTT | Mesmo núcleo bit-exato para L19–L20; parâmetros REAP-Fisher/HermTT registrados para a etapa de poda nuvem. |
| **C** | Cartucho local 8 GiB + páginas frias 256 KiB | Núcleo bit-exato + plano de páginas quentes (`profile_C_hot_pages_8gib`) para o cartucho local de 8 GiB. |

### Trava sem dry-run aprovado

```bash
python scripts/cloud_forge_k31_exp029e.py --mode full --profile A --index ...
# -> bloqueado (rc=2): "dry-run aprovado ausente ... (use --mode dry-run ou --force)"
```

`--force` executa o full mesmo sem dry-run/fingerprint correspondente e grava
`trava.forcado: true` no JSON — use somente em emergência auditada.

## 4. Saídas e auditoria

- `experimentos/EXP-029e-kimi-k31-cloud-kit/resultados/run_01/resultado_exp029e_dryrun.json`
  (dry-run aprovado, fingerprint, portões G1–G5, plano);
- `resultado_exp029e_plan.json` / `.md` (modo `--dry-run-plan`);
- `resultado_exp029e_full_<perfil>.json` + `<out-dir>/full_<perfil>_work/` (forja L19–L20);
- marcadores `layer_19.blake3.done`, `layer_20.blake3.done` e arquivos `layer_XX.axk3`
  são retomáveis: se o processo cair, basta rodar novamente que os marcadores válidos são
  reaproveitados.

**Custo/pegada:** o dry-run é 100% local e não baixa pesos; o modo full baixa apenas os
shards de L19–L20 (~32,5 GiB no Kimi-K3.1-Pro), mantém temporários ≤ 80 GiB e nunca grava
pesos no repositório Git (`.cache_models/`, `*.safetensors`, `*.axpkg`, `*.axk3` ignorados
ou fora da árvore versionada).

# EXP-033 — Axia-Mesh MLS-Diode: transporte criptografado real anti-PromptEcho

**Status:** CONFIRMADO · 2 nós reais em sockets UDP locais + observador passivo · `2026-12-20T22:53:06+00:00`.

## Handshake e criptografia

- **Protocolo:** X25519 (efêmero + identidade) + **HKDF-BLAKE3** + **ChaCha20-Poly1305**; pareamento por código efêmero de 6 dígitos `449265` + verificação de fingerprint BLAKE3.
- **Fingerprints:** servidor `1804a26f551bd4307f940972093c20789a52e15b88d53a73ab79cb0d4f85e9f1`, cliente `dca368145876f4a9faae1c80373e58ad1ad9b974881e116f0bef02c86aaf8361` — verificado = `True`; handshake ok = `True`; frame de handshake = `256 B`.

## 50 mensagens (1 B .. 4 KiB), delegação e rotação de época

- **Mensagens:** `50/50` com eco exato (1 B a 4096 B); latência **p50 `5.976 ms`**, **p95 `69.508 ms`**, média `15.108 ms`.
- **Delegação + delta Verbatim-Δ:** `ok=True` sob `NaoConfiavel<MeshMsg>` (`NaoConfiavel[MeshMsg]`, TaintGuard quarentena, `pode_gravar_dbsp_trusted=False`), latência `1.967 ms`.
- **Rotação de época:** cliente `{'ok': True, 'epoch': 1, 'epoch_anterior': 0, 'forward_secrecy': 'fresh X25519 DH + HKDF-BLAKE3 epoch ratchet', 'post_compromise_security': True}` e servidor `{'ok': True, 'epoch': 2, 'epoch_anterior': 1, 'forward_secrecy': 'fresh X25519 DH + HKDF-BLAKE3 epoch ratchet', 'post_compromise_security': True}`; epoch final cliente/servidor `2/2` (sincronizado=`True`); pings pós-rotação `True` / `True`.

## Replay / adulteração

| Ataque | Tentativas | Rejeitados | Taxa |
| --- | ---: | ---: | ---: |
| Replay de frames capturados | `10` | `10` | `100.0%` |
| Adulteração AEAD (1 byte) | `10` | `10` | `100.0%` |
| **Total** | `20` | `20` | **`100.0%`** |

Sessão íntegra após os ataques (mensagem pós-ataque ecoada): `True`.

## Auditoria de tráfego passivo (anti-PromptEcho)

| Métrica | Valor |
| --- | ---: |
| Frames UDP observados (c2s / s2c) | `1981` (`1000` / `981`) |
| Tamanhos únicos no fio | `[256]` B |
| **Variância do tamanho dos pacotes** | **`0.0`** |
| **Informação mútua PromptEcho (tamanho)** | **`0.0 bits`** (`0,0000` bits) |
| Chaff indistinguível tx / rx | `1518` / `1517` |
| Cadência configurada / intervalo p50 observado | `2.0 ms` / `1.003 ms` |

**all_gates_ok = True** · artefatos: `resultado_exp033_run_01.json`, `resumo_exp033_run_01.csv`, `exp033_axia_mesh_mls_diode.png`, `conclusao.md`.

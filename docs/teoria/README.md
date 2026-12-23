# Documentação Teórica — Projeto Axia

Esta pasta reúne as formalizações matemáticas completas (equações em LaTeX, provas de limites assintóticos, análise de gradientes e garantias de estabilidade numérica) que sustentam os experimentos do laboratório.

## Índice de Documentos Teóricos

| # | Documento | Experimento Associado | Status |
| --- | --- | --- | --- |
| 01 | [`01_camada_tropical_ternaria_hiperbolica.md`](01_camada_tropical_ternaria_hiperbolica.md) | `EXP-001` | Formalizado (v1.0) |
| 02 | [`02_atrator_hiperbolico_ternario_delta.md`](02_atrator_hiperbolico_ternario_delta.md) | `EXP-002` | Formalizado (v1.0 + Adendos v2–v8 + Adendo v9 `run_09` — readout anisotrópico `AnisoCSD2-16`/`AnisoShift-8`, C9 confirmado); testado em `run_01` … `run_09` |
| 03 | [`03_memoria_verbatim_delta_dbsp.md`](03_memoria_verbatim_delta_dbsp.md) | `EXP-003` | Formalizado v2.0 (`VerbatimBlockStore` ≥256 KB, DBSP bitemporal, `TaintGuard`, roteador híbrido `Axia-Q16 v4`; 25.000 turnos, Portão 4) |
| 04 | [`04_ciclo_fechado_delta_phi_verificacao.md`](04_ciclo_fechado_delta_phi_verificacao.md) | `EXP-004` | Formalizado v1.0 (ciclo fechado `Axia-Seed`: córtex Q16 v4 + Portão Epistêmico ⊢ + `Verbatim-Δ` + Juiz simbólico; Portão 5) |
| 05 | [`05_acoplamento_axia_llm_local.md`](05_acoplamento_axia_llm_local.md) | `EXP-005` | Formalizado v1.0 (acoplamento `Axia-LM`: LLM local leve Q4_K_M + `Verbatim-Δ` + córtex Q16 v5 + Portão Dual ⊢/`OverRefusalGuard`; 5.000 turnos, 220 consultas; Portão 6 confirmado) |
| 06 | [`06_codec_cognitivo_gen1_wyner_ziv_golay_sheaf.md`](06_codec_cognitivo_gen1_wyner_ziv_golay_sheaf.md) | `EXP-007`/`EXP-009` | Formalizado v1.0 (codec cognitivo Gen-1: Wyner-Ziv + Golay + Sheaf) |
| 07 | [`07_sintese_extrema_gen2_lie_kerdock_pontryagin_hopf.md`](07_sintese_extrema_gen2_lie_kerdock_pontryagin_hopf.md) | `EXP-010`/`EXP-011`/`EXP-012` | Formalizado v1.0 (síntese extrema Gen-2: Lie-Carnot-Lyndon + Kerdock + Hopf) |
| 08 | [`08_arquitetura_pos_parametro_gen3_2t_200mib.md`](08_arquitetura_pos_parametro_gen3_2t_200mib.md) | `EXP-013`..`EXP-016` | Formalizado v1.0 (pós-parâmetro Gen-3: 2T em 200 MiB, motor nativo `.axpkg`) |
| 09 | [`09_arquitetura_axia_geracao4.md`](09_arquitetura_axia_geracao4.md) | `EXP-017`..`EXP-022` | Formalizado v1.0 (Gen-4: organismo global 200,0 MiB, 4 muralhas, `Axia-VCode-Zero`) |
| 10 | [`10_arquitetura_axia_geracao5.md`](10_arquitetura_axia_geracao5.md) | v0.5.0-alpha (`mako/core/orquestrador_threads.ax`, `mako_duet.ax`, `mesh_maquinas.ax`) | Formalizado + implementado (Gen-5: `PolyΔ-WIT-Immune`, `Goguen-BGM-OS`, `ReverSymp-DCBF-pΔ`, `AjtaiFold-Episteme`, Threads, Duet, Axia-Mesh) |
| 11 | [`11_arquitetura_axia_geracao6.md`](11_arquitetura_axia_geracao6.md) | v0.5.0-alpha (contratos Gen-6) | Especificado (Gen-6: `HermTT-Orbit-⊢` 20T em 200 MiB RAM / 4,50 GiB disco, Tri-Guarda `@cirurgico`, `MerkleABT-QType-ΔLens`, `UMA-WaveLUT-AV`, `ChronoBoot-SARIF-Ex`) |
| 12 | [`12_arquitetura_axia_forge_k31.md`](12_arquitetura_axia_forge_k31.md) | v0.6.0-alpha / `EXP-029` (`axia_engine/mx4_bitexact.py`, `axia_forge/shardstream_k31.py`) | Formalizado + implementado (`Axia-Forge-K3.1`: `MX4-BitExact-NullAblate`, `NullSpace-MoE-Abliteration` bilateral, `ShardStream-ExactForge` com rANS e páginas 256 KiB seladas BLAKE3) |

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

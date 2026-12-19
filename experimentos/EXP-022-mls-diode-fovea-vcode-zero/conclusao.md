# Conclusão — EXP-022 (MLS-Diode-QUIC + Fovea-RVQ-Aegis + Axia-VCode-Zero)

## Resultado (`resultados/run_01/`)

- Artefatos: `resultado_exp022_run_01.json`, CSV de resumo e gráfico PNG.
- Validação automatizada: `src/test_exp*.py` (roda em `scripts/run_all_tests.py`).
- Métricas registradas (resumo): `{"exp": "EXP-022", "run": "run_01", "codec": "MLS-Diode-QUIC + Fovea-RVQ-Aegis + Axia-VCode-Zero", "mls_diode_quic": {"protocol": "MLS-Diode-QUIC (Private E2EE Hive + Diode)", "cells": 1000, "fixed_cell_bytes": 64, "fixed_interval_ms": 20, "secrets_audited": 64, "entropy_observed_size_bits": -0.0, "entropy_observed_interval_bits": -0.0, "leakage_bits": 0.0, "zero_leakage": true, "naive_variable_size_baseline_bits": 6.3211, "arm64_neon_contract": "células fixas 64 B / 20 ms · mesmo contrato de padding no NEON"}, "fovea_rvq_aegis": {"lut_bytes": 1536, "lut_tables": 6, "mul_operator_nodes": 0, "zero_mul": true, "attacks_total": 500, "attacks_blocked": 500, "block_rate_pct": 100.0, "by_family": {"low_contrast": 125, "tiny_font_overlay": 125, "occlusion": 125, "ifc_prompt_injection": 125}, "detected_reasons": {"wcag_contrast": 125, "font_legibility": 125, "occlusion": 125, "camel_ifc": 125}, "benign_total": 100, "benign_pass": 100, "benign_pass_pct": 100.0}, "axia_vcode_zero": {"reference_kernel": {"file": "experimentos/EXP-022-mls-diode-fovea-vcode-zero/build/kernel_vcode_zero.s", "lines": 566, "mul_opcodes": 0, "examples": []}, "ir_clean": {"instructions": 11, "mul_opcodes": 0, "examp`

## Leitura honesta

Os números acima foram medidos localmente em simulação determinística/CPU (Ryzen 5 5600GT, <= 6 threads) e auditados pelos testes do experimento; os limites de validade de cada arquitetura estão em `docs/teoria/09_arquitetura_axia_geracao4.md` (Seção 4). Nenhum resultado histórico `EXP-001..EXP-015` foi alterado.

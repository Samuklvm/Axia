# Conclusão — EXP-021 (CIC-Hankel-RG)

## Resultado (`resultados/run_01/`)

- Artefatos: `resultado_exp021_run_01.json`, CSV de resumo e gráfico PNG.
- Validação automatizada: `src/test_exp*.py` (roda em `scripts/run_all_tests.py`).
- Métricas registradas (resumo): `{"exp": "EXP-021", "run": "run_01", "codec": "CIC-Hankel-RG", "build": {"asm_lines": 3381, "mul_instructions_total": 0, "mul_examples": [], "zero_mul_assembly": true, "avx2_ymm_lines": 10}, "cic3": {"decimations_tested": [1, 2, 3], "exact_match": true, "orders": [">>1", ">>2", ">>3"]}, "stream": {"processed_tokens": 10000000, "noise_tokens": 100000, "cells": 262144, "sketch_bytes": 1048576, "stream_ms": 36.19, "tokens_per_s": 276330115.0, "noise_ms": 0.64, "rss_before_mib": 14.9, "rss_after_clean_mib": 15.98, "rss_final_mib": 15.98, "peak_final_mib": 15.98, "rss_budget_mib": 48.0, "within_48_mib": true}, "verifym_delta_drilldown": {"candidates": [{"token": 7, "cms_estimate": 314652, "verbatim_exact": 314656, "abs_error": 4, "rel_error_pct": 0.001}, {"token": 42, "cms_estimate": 314710, "verbatim_exact": 314714, "abs_error": 4, "rel_error_pct": 0.001}, {"token": 1234, "cms_estimate": 314644, "verbatim_exact": 314648, "abs_error": 4, "rel_error_pct": 0.001}, {"token": 4090, "cms_estimate": 314594, "verbatim_exact": 314598, "abs_error": 4, "rel_error_pct": 0.001}], "max_rel_error_pct": 0.001, "drilldown_ok": true}, "flood_attack_100k": {"estimate_shifts": {"7": 1, "42": 2, "1234": 0, `

## Leitura honesta

Os números acima foram medidos localmente em simulação determinística/CPU (Ryzen 5 5600GT, <= 6 threads) e auditados pelos testes do experimento; os limites de validade de cada arquitetura estão em `docs/teoria/09_arquitetura_axia_geracao4.md` (Seção 4). Nenhum resultado histórico `EXP-001..EXP-015` foi alterado.

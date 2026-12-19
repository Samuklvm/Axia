# Conclusão — EXP-018 (AZ-NullGraph)

## Resultado (`resultados/run_01/`)

- Artefatos: `resultado_exp018_run_01.json`, CSV de resumo e gráfico PNG.
- Validação automatizada: `src/test_exp*.py` (roda em `scripts/run_all_tests.py`).
- Métricas registradas (resumo): `{"exp": "EXP-018", "run": "run_01", "codec": "AZ-NullGraph", "self_play_fisher": {"fisher": {"mse": 0.065698, "mean_fisher_info": 0.79809, "arms_covered": 64, "max_samples_arm": 128}, "azr": {"mse": 0.035921, "mean_fisher_info": 0.53198, "arms_covered": 63, "max_samples_arm": 7}, "static": {"mse": 0.037755, "mean_fisher_info": 0.51361, "arms_covered": 64, "max_samples_arm": 4}, "fisher_info_gain_vs_static": 1.554, "fisher_info_gain_vs_azr": 1.5, "fisher_vs_static_mse_gain": 0.575, "rounds": 200}, "nullspace_csd3": {"dim": 256, "dim_null": 24, "edits": 1000, "q_formats": ["CSD-3", "Q8"], "mean_relative_drift": 0.0, "max_relative_drift": 0.0, "csd3_bytes_total": 23962, "q8_bytes_total": 512000, "mean_digits_per_coeff": 0.5, "mul_operator_nodes_in_core": 0, "zero_mul_core": true, "csd3_digit_example": [[0, 1], [3, -1], [6, 1], [12, -1], [14, 1]]}, "federated_single_ridge": {"clients": 8, "features": 32, "samples_per_client": 10, "lambda": 1.0, "fused_mse": 9.080937, "pooled_mse": 9.080937, "avg_local_mse": 22.437974, "fused_vs_pooled_ratio": 1.0, "fused_vs_avg_gain": 2.471, "weight_norm_fused": 7.68868, "weight_norm_pooled": 7.68868, "no_collapse": true}}`

## Leitura honesta

Os números acima foram medidos localmente em simulação determinística/CPU (Ryzen 5 5600GT, <= 6 threads) e auditados pelos testes do experimento; os limites de validade de cada arquitetura estão em `docs/teoria/09_arquitetura_axia_geracao4.md` (Seção 4). Nenhum resultado histórico `EXP-001..EXP-015` foi alterado.

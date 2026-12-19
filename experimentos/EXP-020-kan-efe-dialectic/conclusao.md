# Conclusão — EXP-020 (Kan-EFE-Dialectic)

## Resultado (`resultados/run_01/`)

- Artefatos: `resultado_exp020_run_01.json`, CSV de resumo e gráfico PNG.
- Validação automatizada: `src/test_exp*.py` (roda em `scripts/run_all_tests.py`).
- Métricas registradas (resumo): `{"exp": "EXP-020", "run": "run_01", "codec": "Kan-EFE-Dialectic", "subgraph_bitset": {"graph_nodes": 48, "pattern_nodes": 4, "matches_found": 864, "direct_4cycles": 108, "counts_consistent": true, "latency_us": 21347.9}, "kan_extension": {"objects_B": 6, "objects_A": 4, "left_kan": {"0": 2, "1": 3, "2": 4, "3": 5, "4": 5, "5": 14}, "right_kan": {"0": 2, "1": 3, "2": 4, "3": 5, "4": 1, "5": 1}, "preserves_on_A": true, "naturality_monotone": true, "universal_property_ok": true}, "do_efe_lut256": {"lut_bytes": 256, "lut_entries": 256, "queries": 500, "interventions_per_query": 8, "latency_us_per_query": 19.673, "mul_operator_nodes": 0, "zero_mul": true, "distinct_interventions_chosen": 8}, "debate_aspic": {"debates": 100, "prover_estimator_correct": 100, "accuracy_pct": 100.0, "aspic_grounded_consistent": true}, "bradley_terry_132b": {"items": 12, "pairs": 66, "profile_bytes": 132, "profile_bytes_original": 132, "factual_directions": 2, "factual_drift": 0.0, "zero_factual_drift": true, "ranking_concordance_pct": 98.4, "bt_fit_converged": true}}`

## Leitura honesta

Os números acima foram medidos localmente em simulação determinística/CPU (Ryzen 5 5600GT, <= 6 threads) e auditados pelos testes do experimento; os limites de validade de cada arquitetura estão em `docs/teoria/09_arquitetura_axia_geracao4.md` (Seção 4). Nenhum resultado histórico `EXP-001..EXP-015` foi alterado.

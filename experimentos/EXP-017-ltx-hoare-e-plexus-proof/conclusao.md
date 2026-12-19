# Conclusão — EXP-017 (LTX-Hoare + Plexus-proof)

## Resultado (`resultados/run_01/`)

- Artefatos: `resultado_exp017_run_01.json`, CSV de resumo e gráfico PNG.
- Validação automatizada: `src/test_exp*.py` (roda em `scripts/run_all_tests.py`).
- Métricas registradas (resumo): `{"exp": "EXP-017", "run": "run_01", "codec": "LTX-Hoare + Plexus-proof", "build": {"asm_lines": 3363, "mul_instructions_total": 0, "mul_examples": [], "zero_mul_assembly": true}, "puct_dyadic": {"calls": 1024000, "ns_per_call": 9.749, "corr_vs_float_puct": 0.99768, "sample_out_head": [632, 14652, 45027, 50908, 64269, 44019], "lut_entries": 16}, "cusum": {"trajectories": 200, "steps": 200, "change_at": 100, "mean_detection_delay_steps": 2.31, "p95_detection_delay_steps": 3.05, "max_detection_delay_steps": 4, "false_alarms": 0, "detected_before_change": 0}, "bloom4_copyaware": {"bloom_filter_bytes": 2048, "bloom_bits": 16384, "bloom_probes": 4, "bloom_latency_ns": 2277.0, "bloom_latency_ms": 0.00228, "copycats_total": 6, "copycats_detected": 6, "copycat_scores": [9, 7, 9, 11, 15, 12], "benign_false_positives": 0, "benign_scores": [0, 2, 0, 2, 1, 2, 0, 0], "logodds_trajectories": 200, "logodds_steps": 200, "logodds_copy_events": 10043, "logodds_mean_initial_q16": 16384.0, "logodds_mean_final_q16": 1022032.64, "logodds_mean_abs_delta": 1005648.64}, "swarm_200mib": {"budget_mib": 200.0, "roles": [{"nome": "LTX-Planner", "orcamento_mib": 24.0}, {"nome": "Plexus-Prover", "orcamento_mib": `

## Leitura honesta

Os números acima foram medidos localmente em simulação determinística/CPU (Ryzen 5 5600GT, <= 6 threads) e auditados pelos testes do experimento; os limites de validade de cada arquitetura estão em `docs/teoria/09_arquitetura_axia_geracao4.md` (Seção 4). Nenhum resultado histórico `EXP-001..EXP-015` foi alterado.

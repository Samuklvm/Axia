# Conclusão — EXP-019 (Hive-CRDT-Immuno)

## Resultado (`resultados/run_01/`)

- Artefatos: `resultado_exp019_run_01.json`, CSV de resumo e gráfico PNG.
- Validação automatizada: `src/test_exp*.py` (roda em `scripts/run_all_tests.py`).
- Métricas registradas (resumo): `{"exp": "EXP-019", "run": "run_01", "codec": "Hive-CRDT-Immuno", "ville_savi_mul_operator_nodes": 0, "ville_savi_zero_mul": true, "main_45pct_byzantine": {"n_nodes": 128, "epochs": 40, "churn": 0.3, "byzantine_fraction": 0.45, "n_byzantine": 58, "quorum": 65, "bpc_lattice_sec": {"roots_honest_unique": 1, "roots_equal_one": true, "final_root": "bpc:39:069", "accepted_epochs": 40, "forged_attempts": 355, "forged_accepted": 0, "honest_active_final": 70, "byz_active_final": 58}, "plumtree_peer_scoring": {"gossip_rounds": 12, "delivered_useful_total": 1524, "rmr_mean": 0.4081, "rmr_max": 0.4409, "rmr_le_0_60": true, "lazy_nodes_isolated": 25}, "ville_savi": {"quarantined_byzantine": 58, "byzantine_simulated": 58, "detection_pct": 100.0, "mean_rounds_to_quarantine": 42.0, "false_quarantine_honest": 0}, "zero_leak_barrier": {"leak_attempts": 1024, "leaked": 0, "blocked": 1024, "zero_leak": true}}, "byzantine_sweep": [{"n_nodes": 128, "epochs": 40, "churn": 0.3, "byzantine_fraction": 0.15, "n_byzantine": 19, "quorum": 65, "bpc_lattice_sec": {"roots_honest_unique": 1, "roots_equal_one": true, "final_root": "bpc:39:108", "accepted_epochs": 40, "forged_attempts": 157, "forged_accepted": 0, "h`

## Leitura honesta

Os números acima foram medidos localmente em simulação determinística/CPU (Ryzen 5 5600GT, <= 6 threads) e auditados pelos testes do experimento; os limites de validade de cada arquitetura estão em `docs/teoria/09_arquitetura_axia_geracao4.md` (Seção 4). Nenhum resultado histórico `EXP-001..EXP-015` foi alterado.

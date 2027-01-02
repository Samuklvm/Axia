# axia_barriers — ferramentas e catálogo de referência

Após a faxina de 2026-01-02, esta pasta não contém mais pastas de barreiras, provas sintéticas ou ledgers de status.

## Conteúdo

- `tools/safe_runner.py` — execução pesada limitada a 40% dos núcleos lógicos em prioridade baixa e 35% da RAM (mantendo ≥ 4 GB livres).
- `tools/system_telemetry.py` — telemetria do sistema e gate de ociosidade (`--idle-gate`, CPU externa < 15% por ≥ 45 s).
- `tools/math_verifier.py` — referências numéricas independentes (`mpmath.dps >= 100`).
- `tools/audit_milestone.py` — auditor estrito de marcos (Fase 2).
- `ledger/pending_idle_benchmarks.json` — fila de benchmarks Tipo B aguardando janela ociosa (`AWAITING_IDLE_BENCHMARK`).

`Barreiras_Axia_Filtradas.txt` (na raiz) é apenas catálogo de referência de problemas; nenhum item é declarado verificado sem implementação real no núcleo da Axia, diff real, testes e relatório em `milestones/`. Regras: `DIRECTIVES.md` e `AGENTS.md`.

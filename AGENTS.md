# AGENTS.md — Regras do agente Axia (pós-faxina, 2026-01-02)

Estas regras são vinculantes e têm prioridade sobre instruções antigas.

## Proibições permanentes contra teatro

1. **Proibido gerar templates em lote.** Nada de pastas `B-XXXX` com `spec.md`/`verify_*.py`/`proof_report.json` copiados, 7/7 PASS sintéticos, scripts que só imprimem fórmula pronta, mocks, stubs ou "soluções conceituais".
2. **Proibido testar só calculadora simbólica.** Teste que só valida fórmula com SymPy/mpmath e não exercita código real da Axia não conta como verificação de barreira.
3. **Proibido declarar vitória sem diff real no núcleo.** Todo marco precisa de `git diff --stat` contra o commit base tocando fonte real da Axia (`axia/axia.ax`, IR, codegen, runtime nativo, stdlib), excluindo `testes/` e `axia_barriers/`, além de binário nativo recompilado e bootstrap stage-1/stage-2 bit-idêntico.
4. **Proibido fabricar métricas.** Zero estatística inventada, zero benchmark sem medição real, zero número sem artefato bruto reproduzível. Sem resultado de hardware real, registrar `AWAITING_IDLE_BENCHMARK` em `axia_barriers/ledger/pending_idle_benchmarks.json` e seguir.
5. **Proibido usar Type A como desculpa para não medir hardware.** Testes determinísticos (bytes, RSS via `psutil`, L∞, RMSE, cosseno) não substituem o benchmark Tipo B real no mesmo dataset quando o gate de hardware é exigido.
6. **Proibido ressuscitar listas revogadas**, universos fictícios, ledgers paralelos ou alegações contra leis físicas/tautologias. `Barreiras_Axia_Filtradas.txt` é apenas catálogo de referência de problemas; não é checklist de carimbos.

## Engenharia real

7. Toda capacidade nasce no **núcleo real da Axia** (compilador, IR, tipos, alocador, memória, runtime, stdlib, kernels). `axia/testes/` mantém apenas os 42 testes centrais; não recriar centenas de testes boilerplate.
8. Ordem estrita dos marcos: **Faxina → Auditor → M-01A → M-01B → M-01C → M-01D**. Não iniciar o próximo sub-marco antes de o anterior compilar no núcleo, passar todos os testes e ser commitado/pushado.
9. Auditoria de marco: `axia_barriers/tools/audit_milestone.py` deve dar `FAIL` automático em diff vazio/substancialmente inútil, bootstrap não determinístico, teste só simbólico, ausência de gates reais (dados/números/dimensionais/adversariais) ou ausência de benchmark real de hardware.
10. Relatório de marco: `milestones/M-01X/REPORT.md` conciso e factual, com `git diff --stat` do núcleo, trecho de uso em Axia, erros reais contra NumPy FP64 / `mpmath` (`mp.dps >= 100`), resultados reais de hardware ou `AWAITING_IDLE_BENCHMARK`.
11. Números reais são obrigatórios nos testes: dimensões não triviais, entradas binárias reais, casos adversariais (outliers 1000×, super-pesos isolados, dimensões não múltiplas de 8/16/32, vetores nulos, negativos/subnormais, arquivos desalinhados).

## Coexistência com o PC e limites

12. Comandos pesados passam por `axia_barriers/tools/safe_runner.py`: CPU `max(1, floor(logical_cores * 0.40))` threads em prioridade baixa (`BELOW_NORMAL` / `nice -n 15`), RAM até 35% da física preservando ao menos 4 GB livres.
13. Pesos temporários apenas em diretório dedicado (`tmp_bench_weights/`, no `.gitignore`), 256 MB–1 GB por teste, apagados automaticamente ao fim.
14. Gate Tipo B: `system_telemetry.py --idle-gate` exige CPU externa < 15% por ≥ 45 s, sem jogos/renderizadores pesados e RAM folgada. Warmup + ≥ 30 repetições A/B intercaladas; se o usuário voltar a carregar a máquina, abortar e reenfileirar.
15. Limpeza restrita ao repositório `D:\Axia\projeto` e temporários criados pela própria Axia em `%TEMP%`/`/tmp`. Nunca tocar em arquivos pessoais, do SO ou de outros projetos.
16. Responder em português, tratando Samuel pelo nome, prefixo `[N]`. Commits claros, `git push` a cada marco verificado, sem pedir permissão com trabalho pendente. Nunca parar no meio de um marco.

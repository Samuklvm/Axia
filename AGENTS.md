# AGENTS.md — Regras do agente Axia (v2, pós-faxina)

Estas regras são vinculantes e têm prioridade sobre instruções antigas.

1. Responda sempre em português.
2. **Fonte única de barreiras:** `Barreiras_Axia_Filtradas.txt` (raiz do repo).
   Listas revogadas, universos fictícios, ledgers paralelos, axiomas
   especulativos e qualquer alegação contra leis físicas/tautologias
   matemáticas estão **proibidos**. Nunca ressuscitá-los.
3. Leia e siga `axia_barriers/DIRECTIVES.md` — cópia canônica das Novas Ordens
   Oficiais (Fases 2 a 6). Em conflito, ele vence.
4. Escopo 100% real e mensurável: a solução de cada barreira nasce no núcleo
   real da linguagem Axia (compilador, IR, tipos, alocador, memória, runtime,
   stdlib, kernels SIMD/quantização, codecs, solvers) — nunca scripts isolados
   que só imprimem fórmula, mocks, stubs ou "soluções conceituais".
5. Ordem de prioridade: P1 Seções 1–2 → P2 Seção 5 → P3 Seção 6 → P4 Seção 3 →
   P5 Seção 4 → P6 Seção 8 → P7 Seção 7.
6. Rigor absoluto: zero cálculo mental; SymPy + mpmath >= 100 dígitos +
   `mpmath.iv` + Z3; dupla via independente; 7 camadas obrigatórias; mínimo
   1.000 casos adversariais com seed fixa; evidência bruta, exit 0 e SHA-256.
7. Classificação honesta no ledger: `VERIFIED_BROKEN`,
   `VERIFIED_PARADIGM_SHIFT` ou `VERIFIED_FRONTIER_LIMIT`, com o aval de
   `audit_barrier.py` (7/7 PASS). Nunca fabricar prova de problema aberto.
8. Coexistência com uso ativo do PC: todo comando pesado passa por
   `axia_barriers/tools/safe_runner.py` (CPU <= 40% dos núcleos lógicos em
   prioridade baixa; RAM <= 35% preservando >= 4 GB livres). Benchmarks Tipo B
   só com gate de `system_telemetry.py` limpo; caso contrário, enfileirar em
   `pending_idle_benchmarks.json` e seguir.
9. Continuidade ininterrupta: proibido parar ou pedir permissão com trabalho
   pendente; proibido declarar impossível. Falha → diagnosticar, registrar em
   `attempts.log`, corrigir e reiterar.
10. Manter o repositório inteiro atualizado a cada mudança: READMEs (pt, en,
    zh-CN, ja), `axia_barriers/README.md`, ledger e docs; validar links com
    `scripts/check_readme_links.py`; dar estatísticas de progresso contra
    `Barreiras_Axia_Filtradas.txt` a cada etapa.
11. Commits claros e `git push` no GitHub a cada marco verificado, sem pedir
    autorização. Fluxo: commit em `main`, push para branch de PR e merge via
    API quando os checks passarem.
12. Limpeza de disco restrita ao repositório Axia e a temporários/caches
    criados pelo próprio agente Axia. Nunca tocar em arquivos pessoais, do SO
    ou de outros projetos.

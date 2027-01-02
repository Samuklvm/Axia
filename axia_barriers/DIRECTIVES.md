# Directives officielles — Axia Barriers (v2, pós-faxina)

> Cópia canônica das Novas Ordens Oficiais (Fases 2 a 6). Este arquivo substitui
> qualquer instrução antiga sobre escopos fictícios, listas revogadas ou
> carimbos em lote. Em caso de conflito, `Barreiras_Axia_Filtradas.txt` e este
> documento vencem.

## Fonte única da verdade

- `Barreiras_Axia_Filtradas.txt` (raiz do repositório) é a **única** fonte
  oficial de barreiras: 811 itens em 8 seções.
- `axia_barriers/tools/parse_barriers.py` gera `axia_barriers/ledger/barriers_master.json`
  com IDs `B-0001`..`B-0811`, categoria exata (título da seção) e prioridade
  estratégica. Nenhum item pode ser descartado, fundido ou reescrito.
- `--check` valida que 100% dos itens do arquivo foram indexados sem perdas.

## Escopo real (sem teatro)

- Nada de universos fictícios, axiomas especulativos, ledgers paralelos ou
  alegações contra leis físicas/tautologias matemáticas.
- Toda solução nasce no **núcleo real da linguagem Axia** (primitivas, tipos,
  IR, passes do compilador, alocador, memória, runtime out-of-core, kernels
  SIMD/quantização, codecs, solvers). Proibido script isolado que só imprime
  fórmula pronta, mock, stub ou "solução conceitual".
- Evidência reproduzível sempre; nunca fabricar prova de teorema aberto.

## Ordem estratégica de ataque

| Prioridade | Seções | Domínio |
|---|---|---|
| **P1** | 1 e 2 | Execução Local, Hardware Fraco, Edge, Out-of-Core e Fundações Numéricas |
| **P2** | 5 | IA Local, Memória, KV Cache, Quantização Extrema e Otimização |
| **P3** | 6 | Compressão Prática, Indexação Comprimida e Sinais |
| **P4** | 3 | Microarquitetura, SO, Memória, Armazenamento, Redes, Bancos de Dados e Compiladores |
| **P5** | 4 | Jogos, Gráficos em Tempo Real, Áudio e Física |
| **P6** | 8 | Análise Numérica, Solvers e Simulação Científica |
| **P7** | 7 | Conjecturas Abertas de Complexidade, Criptografia e Algoritmos |

## Rigor matemático absoluto

- **Zero cálculo mental.** Toda expressão algébrica, desigualdade, derivada,
  integral, cota assintótica ou conversão é executada e provada por código real:
  SymPy + mpmath (`mp.dps >= 100`) + aritmética intervalar `mpmath.iv` + Z3.
- **Dupla via independente.** Todo cálculo crítico é obtido por >= 2 métodos
  independentes (forma fechada simbólica vs. avaliação numérica 100 dígitos;
  prova SMT/Z3 vs. força bruta/fuzzing). Divergência acima da tolerância formal
  rejeita o resultado automaticamente.
- **7 camadas obrigatórias por barreira:**
  1. **L1 — Formalização exata:** enunciado, hipóteses, unidades/domínios e
     mecanismo exato no núcleo da Axia (`spec.md` com texto exato e seções `## L1` e `## Mecanismo`).
  2. **L2 — Derivação simbólica:** `verify_symbolic.py` valida cada passo com
     SymPy/Z3 (`simplify(a-b)==0`, `unsat`).
  3. **L3 — Precisão arbitrária + dupla via:** `verify_numeric.py`, mpmath >= 100
     dígitos + `mpmath.iv` + segunda via independente.
  4. **L4 — Adversarial / red-team:** `verify_adversarial.py`, mínimo 1.000
     casos adversariais/fronteira com seed fixa tentando derrubar a solução.
     Se 1 caso falhar, corrige a raiz e reitera.
  5. **L5 — Implementação real no núcleo da Axia:** código compilável e
     integrado à linguagem Axia, zero TODO/pass/mock/valor hardcoded, com testes
     nativos em Axia passando (`verify_axia.py` + fontes `.ax` no manifesto).
  6. **L6 — Benchmark empírico baseline vs. Axia:** `benchmark_axia.py`,
     separado em **Tipo A** (determinístico: operações, bytes, taxa de erro,
     compressão, alocações) e **Tipo B** (sensível a PC parado: latência,
     throughput, banda, FPS, térmica).
  7. **L7 — Regressão global + auditoria independente:**
     `verify_regression.py` + `audit_barrier.py`; toda a suíte anterior da Axia
     continua passando; saídas brutas, `exit_code == 0` e hashes SHA-256 em
     `proof_report.json` e `REPORT.md`.

## Classificação honesta no ledger

- `VERIFIED_BROKEN`: teto empírico, gargalo de engenharia, cota imprecisa ou
  barreira quebrada de frente com prova e ganho real medido na Axia.
- `VERIFIED_PARADIGM_SHIFT`: barreira superada na prática mudando o
  paradigma/representação nativa dentro da Axia (ex.: aritmética exata no lugar
  de IEEE 754, layout SoA/out-of-core nativo, exploração de estrutura real dos
  dados), com ganho verificado e sem esconder custo.
- `VERIFIED_FRONTIER_LIMIT`: exclusivamente para conjecturas abertas da Seção 7
  quando a tentativa de refutação/algoritmo não derrubar a conjectura após
  ataque exaustivo — exige implementação real do melhor algoritmo/primitiva de
  fronteira na Axia, prova formal de limites atingidos e bateria 7/7 completa,
  sem falsificar solução de problema aberto.
- Qualquer carimbo genérico de verificação sem classe, ou fora dessas três
  classes, é inválido.

## Coexistência com uso ativo do PC

- Wrapper obrigatório: `axia_barriers/tools/safe_runner.py`.
- **CPU:** máximo `max(1, floor(logical_cores * 0.40))` threads
  (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`,
  `RAYON_NUM_THREADS`, `-j`), sempre em prioridade baixa (BELOW_NORMAL/IDLE no
  Windows; `nice -n 15` e `ionice -c 3` no Linux).
- **RAM:** máximo 35% da RAM física total, preservando sempre pelo menos 4 GB
  livres. Abaixo da margem, reduzir lotes ou usar streaming out-of-core; nunca
  causar swap thrashing.
- **GPU:** se usada, dispatches curtos (< 50 ms) com pausa entre fatias.
- **Disco:** limpar temporários grandes ao encerrar cada barreira.
- **Gate Tipo B:** `system_telemetry.py` exige CPU externa < 15% sustentada por
  >= 45 s, I/O baixo e RAM folgada. Se o PC estiver em uso, concluir L1–L5 + 6A,
  enfileirar 6B em `pending_idle_benchmarks.json` (`AWAITING_IDLE_BENCHMARK`) e
  avançar para a próxima barreira. Em janela limpa, drenar com warm-up + mínimo
  30 amostras intercaladas A/B, abortando e reenfileirando se o usuário voltar a
  gerar carga. Reportar mediana, IQR, P95, P99, IC 95% bootstrap e
  Mann-Whitney U / Welch t-test.

## Continuidade e GitHub

- PROIBIDO parar até 100% das barreiras de `Barreiras_Axia_Filtradas.txt`
  concluídas e auditadas (7/7 PASS) no `barriers_master.json`, com
  `pending_idle_benchmarks.json` vazio e regressão global 100% verde.
- PROIBIDO pedir permissão ou encerrar com trabalho pendente. Em falha,
  diagnosticar causa raiz, registrar em `attempts.log`, corrigir e reiterar.
- Commits claros e `git push` no GitHub a cada marco real verificado (faxina/
  reorganização + cada barreira ou bloco verificado), histórico limpo e auditável.
- READMEs (pt, en, zh-CN, ja) sempre atualizados com o estado real e links
  verificados por `scripts/check_readme_links.py`.

## Segurança de limpeza no PC

- A limpeza em disco é estritamente restrita ao diretório do repositório Axia e
  a temporários/caches criados por execuções anteriores do agente Axia.
- PROIBIDO apagar, mover ou modificar arquivos pessoais, pastas do SO ou outros
  projetos fora do escopo do Axia.

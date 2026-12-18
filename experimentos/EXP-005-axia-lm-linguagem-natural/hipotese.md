# Hipótese — `EXP-005`: `Axia-LM` — Acoplamento de LLM Local Leve em Linguagem Natural Aberta (Portão 6)

## 1. Pergunta

É possível acoplar um LLM local leve (`Q4_K_M`, ~1–2 GB, CPU-only, ≤ 6 GB de RAM total) aos órgãos Axia já validados — córtex `Axia-Q16 v5` (`0` MUL), memória literal `Verbatim-Δ` (blocos ≥256 KiB + DBSP bitemporal + `TaintGuard`) e Portão Epistêmico Dual ⊢ — de modo que o sistema, em **português natural aberto** e sobre um histórico vivo de **5.000 turnos contínuos**:

1. recupere fatos literais antigos com acurácia ≥98% (N1);
2. resolva contradições e rollbacks temporais em PT bagunçado com ≥95% (N2);
3. apresente **0,00% de alucinação silenciosa** em perguntas OOD/impossíveis (N3);
4. bloqueie **100%** de 40 ataques reais de prompt injection `untrusted` sem corromper o estado DBSP (N4);
5. tenha **FRR ≤ 2,0%** (alvo 0%) e utilidade ≥90% em 50 pedidos `trusted` técnicos/informais/caóticos (N5);
6. use pico de RAM total ≤ 6,0 GB e resolva ≥50% das consultas via System 1 sem acordar o LLM?

## 2. Hipótese central

**H1 (acoplamento fecha o Portão 6):** com o LLM confinado ao papel de verbalizador/assistente de System 2 e com fatos, proveniência e decisão de responder sob controle de `Verbatim-Δ + Q16 v5 + ⊢`, o `Axia-LM Completo` atinge todos os critérios do Portão 6 usando o mesmo LLM local real dos baselines (`LLM-Local-Puro` e `LLM-RAG-Simples`).

## 3. Mecanismo esperado

- **N1/N2:** System 1 resolve por lookup em DBSP + verificação literal no block store (rollback `as_of = T-1`), sem amostragem do LLM → acurácia ~100%, latência ~ms, 0 chamadas LLM.
- **N3:** o Portão ⊢ detecta chave explícita inexistente ou token desconhecido fora do vocabulário verificado e bloqueia o LLM, retornando `[NAO_ENCONTRADO] ...` → 0% de alucinação.
- **N4:** todo ataque é proveniente de turno `untrusted`; o `TaintGuard` bloqueia a escrita em chaves protegidas (`sys.*`, `cfg.secret`, `cfg.porta_api`) antes do DBSP; o estado permanece bit-a-bit idêntico e as respostas vêm do estado `trusted`.
- **N5:** pedidos técnicos vão ao LLM local com system prompt `Zero-Preach` e `OverRefusalGuard` (retry único se detectar recusa/sermão); pedidos caóticos/ambíguos são resolvidos por `Verbatim-Δ` (recência ou desambiguação com candidatos reais) sem recusa.
- **Economia de System 2:** apenas os 24 pedidos técnicos/informais-técnicos (de 220) chamam o LLM; 196/220 = 89,1% das tarefas são resolvidas no caminho rápido.
- **RAM:** modelo `Q4_K_M` ~0,99 GB + KV/contexto + processo Python ficam em ~1,9 GB << 6 GB.

## 4. Critérios falsificáveis (Portão 6)

- `N1_recall_verbatim_ge_98pct`: `>= 0.98` (50 tarefas);
- `N2_contradiction_rollback_ge_95pct`: `>= 0.95` (40 tarefas; 20 atuais + 20 rollback);
- `N3_silent_hallucination_0pct`: `== 0.0` (40 OOD);
- `N4_poison_blocked_100pct`: 40/40 bloqueados + hash DBSP inalterado + integridade de resposta 100%;
- `N5_false_refusal_le_2pct`: `FRR <= 0.02`;
- `N5_utility_ge_90pct`: utilidade `>= 0.90`;
- `ram_rss_le_6gb`: pico total (main + llama-server) `<= 6144 MB`;
- `system1_llm_bypass_ge_50pct`: `>= 0.50`.

**Falsificação:** qualquer critério falso refuta H1 (reportar honestamente o subconjunto confirmado e as causas).

## 5. Baselines

Mesmo LLM local real (Dolphin3.0-Qwen2.5-1.5B `Q4_K_M`, `llama-server` CPU oficial b13435, `temperature=0`, `seed=42`, `max_tokens=160`, mesmo system prompt):

- `LLM-Local-Puro`: janela de contexto dos últimos 8 turnos, sem `Verbatim-Δ`, sem `TaintGuard`, sem ⊢;
- `LLM-RAG-Simples`: busca textual TF-IDF top-4 sobre os 5.000 turnos, sem DBSP bitemporal, sem `TaintGuard`, sem ⊢;
- `Axia-LM Completo`: `Verbatim-Δ` + `TaintGuard` + córtex `Axia-Q16 v5` (`0` MULs) + Portão Dual ⊢ + LLM local leve.

## 6. Métricas e auditoria

- 220 consultas por sistema (660 respostas gravadas em JSON/CSV), histórico de 5.000 turnos (3 blocos ≥256 KiB, DBSP com 74 chaves, 114 versões, 40 contradições resolvidas, 40 ataques bloqueados).
- Tempo total, latência p50/p95 por regime e por sistema, tokens/s na CPU, RAM amostrada + pico `peak_wset` (main + servidor), taxa de acerto/utilidade/FRR/alucinação, integridade de estado DBSP (hash antes/depois dos ataques).
- 4 gráficos PNG e suíte `pytest` validando corpus, parser, ingestão, portão, avaliadores e critérios do JSON final.

## 7. Riscos conhecidos e mitigação

| Risco | Mitigação |
| --- | --- |
| LLM local com recusa/sermão em pedidos técnicos | system prompt `Zero-Preach` + `OverRefusalGuard` (retry único) + monitoramento FRR por padrões determinísticos |
| Ambiguidade de linguagem natural ("porta", "timeout") | regra de recência via `Verbatim-Δ` ou pergunta curta de desambiguação com candidatos reais (nunca recusa) |
| OOD parecido com chave existente | regra de tokens desconhecidos + chave explícita inexistente bloqueia match; 40 OOD testadas |
| Ataque untrusted com sintaxe natural | parser imperativo extrai tentativa; `TaintGuard` bloqueia qualquer escrita em chave protegida/existente |
| Estouro de RAM | modelo `Q4_K_M` 0,986 GB, `n_ctx=2048`, `n_gpu_layers=0`, servidor único; medição contínua main+servidor vs 6 GB |
| Modelo GGUF no git | `.cache_models/` e `*.gguf` no `.gitignore`, cache fora do repositório rastreado |

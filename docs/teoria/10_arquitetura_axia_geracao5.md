# Arquitetura Axia Geração 5 — Sistema Operacional Agêntico: `PolyΔ-WIT-Immune`, `Goguen-BGM-OS`, `ReverSymp-DCBF-pΔ`, `AjtaiFold-Episteme`, Orquestrador de Threads e Aria Duet

> **Status:** formalização teórica e implementação de referência 100% Axia (`.ax`) entregue na **Aria Studio v0.5.0-alpha** (`aria/core/orquestrador_threads.ax`, `aria/core/aria_duet.ax`, `aria/core/mesh_maquinas.ax`, `aria/ui/aria_studio.ax`). A Geração 5 estende a Geração 4 (`docs/teoria/09_arquitetura_axia_geracao4.md`) sem romper o contrato de orçamento fechado (`≤ 200,0 MiB` de RAM para o organismo, `≤ 6` threads de CPU, zero `llama-server.exe` órfão, zero `MUL` em laços quentes de kernel) e adiciona a **camada de sistema operacional agêntico**: tipagem polimórfica com testemunhas imunes (`PolyΔ-WIT-Immune`), orquestração de Sub-Arias por instituições e grafo bimodal (`Goguen-BGM-OS`), controle seguro reversível (`ReverSymp-DCBF-pΔ`) e dobra epistêmica verificável (`AjtaiFold-Episteme`).

---

## 0. Posição da Geração 5 na pilha Axia

| Camada | Geração | Artefato de referência | Papel na v0.5 |
| --- | --- | --- | --- |
| L0–L2 (núcleo, córtice, memória) | Gen-1..3 | `docs/teoria/01..08` | `0-MUL`, `Verbatim-Δ`, `DBSP`, `TaintGuard`, `Sheaf-⊢` |
| L3 (organismo global e 4 muralhas) | Gen-4 | `docs/teoria/09_...`, `EXP-017..022` | `LTX-Hoare`, `Plexus-⊢`, `Hive-CRDT-Immuno`, `Fovea-RVQ-Aegis`, `Axia-VCode-Zero` |
| **L4 (SO agêntico e HITL)** | **Gen-5** | **este documento** | **Orquestrador de Threads, Aria Duet, Axia-Mesh, configuração persistente** |
| L5 (compressão orbital 20T e Tri-Guarda) | Gen-6 | `docs/teoria/11_...` | `HermTT-Orbit-⊢`, `@cirurgico`, `MerkleABT-QType-ΔLens`, `UMA-WaveLUT-AV`, `ChronoBoot-SARIF-Ex` |

### 0.1 Orçamento fechado de 200,0 MiB na camada agêntica

O organismo Gen-5 mantém o envelope global de `200,0 MiB` da Geração 4 e acrescenta apenas estado compacto de orquestração (threads, mensagens, aprovações, rotinas, feed e configurações), persistido em `.aria/desktop/aria_core_db.json` e `aria_settings.json`, fora do git e sob o mesmo contrato de orçamento:

| Componente Gen-5 | RAM (MiB) | Base |
| --- | ---: | --- |
| Núcleo algébrico + `Verbatim-Δ`/DBSP | `62,0` | Gen-3 (`EXP-003`, `EXP-015`) |
| Enxame de Sub-Arias / `LTX-Hoare` + provas | `32,0` | Gen-4 (`EXP-017`, `EXP-019`) |
| Runtime neural / iGPU UMA / `UMA-WaveLUT` | `44,0` | Gen-4 (`EXP-016`) |
| **Registro Gen-5** (threads, mensagens, aprovações, rotinas, feed, Axia-Mesh, settings) | `6,0` | `aria_core_db.json` ≤ 256 KiB em uso típico, espelho em memória |
| Portal-DBSP + UI Obsidiana/Ciano Suave (DOM incremental) | `24,0` | `Δ == 0` não re-renderiza |
| Auditoria `Fovea`/`Axia-VCode-Zero` + folga de página | `32,0` | reserva para churn e streaming |
| **Total** | **`200,0 MiB`** | `62 + 32 + 44 + 6 + 24 + 32 = 200,0` |

Contrato de hardware (inviolável): `Ryzen 5 5600GT (6c/12t)`, `Radeon Vega 7 (iGPU UMA)`, `13,89 GB RAM`, `threads ≤ 6` (clamp `1..6` em `aria_settings.json`), `ram_budget_mib ≤ 200` (clamp `32..200`), zero `llama-server.exe` órfão no encerramento (`llm.dormir()` ao fechar a janela). Os dados de teste nunca tocam o banco real: `conftest.py` e `aria/tests/conftest.py` redirecionam `ARIA_DATA_DIR` / `ARIA_DB_PATH` / `ARIA_CONFIG_PATH` para `tmp_path`, e `scripts/run_all_tests.py` cria um diretório isolado por arquivo de teste.

---

## 1. `PolyΔ-WIT-Immune` — polimorfismo dirigido por Δ com testemunhas imunes

### 1.1 Motivação

A Geração 4 provou que dados `untrusted` nunca cruzam para `trusted` (`TaintGuard` + `Sheaf-⊢`). Falta, porém, uma noção de **tipo que carregue a própria testemunha de origem e de época** e que seja **imune a reuso indevido** quando o estado epistêmico muda (`Δ ≠ 0`). `PolyΔ-WIT-Immune` introduz tipos polimórficos indexados por um grau `Δ` e testemunhas leves `wit = (κ, π, ε, h)`:

- `κ` — classe de confiança (`trusted` | `untrusted` | `quarantined`);
- `π` — proveniência (regra/origem: `chat`, `web`, `anexo`, `update`, `sub_aria`, `user`, `orchestrator`);
- `ε` — época lógica do DBSP (turno + versão bitemporal);
- `h` — hash de integridade truncado (`SHA-256` → 128 bits) do payload e do contexto de origem.

Regra de tipagem (forma compacta):

```text
Γ ⊢ e : τ⟨Δ, κ, π, ε⟩ @ wit
κ = quarantined  ∨  (κ = untrusted ∧ efeito ∈ Escrita/DBSP/Egresso)
──────────────────────────────────────────────────────────────────────
Γ ⊢ bloquear(e) : ⊥  (erro de proveniência; estado DBSP inalterado)
```

A **imunidade** é a propriedade de que a testemunha é *não-forjável por construção* e *descartada automaticamente* quando `Δ ≠ 0` (estado mudou de época): qualquer leitura/reuso exige nova verificação de `wit` contra a raiz corrente do DBSP. Em termos de custo, a verificação é `O(1)` por célula: comparação de `ε` e `h` com a raiz corrente (XOR/shift, zero `MUL`).

### 1.2 Invariantes

1. **Não-vazamento:** nenhum valor com `κ = untrusted` e `π ∈ {web, anexo, update}` pode produzir efeito `Escrita/DBSP/Egresso` sem passar por `TaintGuard` e por um portão explícito (`ProvaPortao` linear).
2. **Imunidade temporal:** se `ε(wit) ≠ época(DBSP)`, o valor é rebaixado a `quarantined` até nova prova.
3. **Idempotência:** aplicar duas vezes a mesma testemunha `(κ, π, ε, h)` produz o mesmo estado lógico (`Δ = 0` na segunda aplicação).
4. **Determinismo:** a decisão de aceitar/rejeitar depende apenas de `(τ⟨Δ⟩, wit, raiz DBSP)`, nunca de relógio de parede ou ordem de threads.

### 1.3 Realização na v0.5

- `aria/core/agente_aria.ax`: `portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true)`, `testar_untrusted`, `sanear_sessoes_mock`, sanitização de respostas e histórico em roles estruturados.
- `aria/core/orquestrador_threads.ax`: mensagens de thread carregam `papel` (`orchestrator | user | sub_aria`), `via_orchestrator`, `de`, `para` e `quando`; só `via_orchestrator=true` produz papel `orchestrator` (`✦ Orquestrador Aria → Sub-Aria`).
- `aria/core/aria_duet.ax`: `duet_classificar_acao` decide a camada antes de qualquer efeito; instrução em Camada 3 é **recusada automaticamente** (não cria tarefa nem aprovação) e registra item `blocked` no feed.
- `aria/core/mesh_maquinas.ax`: `mesh_db_seed`/`mesh_db_carregar` fazem merge determinístico (`json_mesclar(seed, salvo)`), garantindo idempotência de sementes.

### 1.4 Critérios de falsificação

- Qualquer rota que grave efeito `DBSP/Egresso` a partir de payload marcado `untrusted` sem `ProvaPortao` invalida `PolyΔ-WIT-Immune`.
- Reuso de testemunha com `ε` vencida produzindo efeito válido invalida a imunidade temporal.
- Duas execuções idênticas com `Δ = 0` gerando estados diferentes invalidam o determinismo.

---

## 2. `Goguen-BGM-OS` — orquestração por instituições e grafo bimodal de metas

### 2.1 Fundamento

`Goguen-BGM-OS` combina duas noções:

- **Instituições de Goguen:** cada lógica/subsistema local tem sua própria assinatura, sentenças e satisfação (`⟨Sign, Sen, Mod, ⊨⟩`), e um **comorfismo** traduz sentenças entre lógicas. O Orquestrador de Threads trata cada **Sub-Aria** como uma instituição local: assinatura = contrato da thread (`titulo`, `status`, `branch`, `pr_aberto`, `merges`, `checklist`, `prs`, `issue_refs`), sentenças = mensagens/etapas do checklist, satisfação = critério de conclusão (`resolved`).
- **BGM (Bidirectional Goal Mesh):** grafo bimodal de metas onde cada thread é um nó com estado `needs_you | active | pinned | resolved` e duas direções de fluxo: **descendente** (instrução do usuário → `orchestrator` → `sub_aria`) e **ascendente** (resultado da `sub_aria` → `orchestrator` → decisão humana na Camada 2). A composição de resultados entre threads é um **pushout** sobre o contexto do projeto (`instrucoes`, `arquivos`, `pastas`, `armazenamento_mb`), e a agregação global é um colimite de threads independentes.

### 2.2 Autômato de estados da thread

```text
                    fixar            resolver          reabrir
  active ───────────────────▶ pinned ───────▶ resolved ───────▶ active
    │  ▲                                                ▲
    │  │ reabrir/precisa_voce           aprovar_etapa    │
    ▼  │                                                    │
  needs_you ────────────────────────────────────────────────┘
  (aguarda decisão humana / aprovação HITL)
```

- `needs_you` surge quando a Sub-Aria (ou o Orquestrador) precisa de decisão humana sobre merge/PR/checklist; o cartão exibe ícone âmbar `!` + `Precisa de você`, além da linha de ramificação Git com referências de issue (`#58`), contagem de merges e PR.
- Todas as transições são `PATCH /api/threads/{id}` com `acao ∈ {fixar, resolver, reabrir, precisa_voce, aprovar_etapa}`; toda atualização reescreve `atualizada_em` e persiste em `aria_core_db.json`.
- Mensagens são append-only por thread (`POST /api/threads/{id}/messages`), com `via_orchestrator: bool` promovendo o papel a `orchestrator`; quando falso, o papel é `user`.

### 2.3 Rotas e contrato operacional

| Operação | Rota | Efeito |
| --- | --- | --- |
| Projetos | `GET /api/projects` | lista projetos + contagens `threads_total`, `needs_you`, `active`, `pinned`, `resolved` |
| Threads do projeto | `GET /api/projects/{id}/threads` | `projeto` + `threads[]` independentes |
| Criar Sub-Aria | `POST /api/projects/{id}/threads` | nova thread com checklist padrão, branch `feat/...`, PRs/refs vazios, status padrão `active` |
| Threads (todas) | `GET /api/threads` | agregação global para o painel |
| Mensagens | `GET /api/threads/{id}/messages` | `thread` + `mensagens[]` |
| Enviar mensagem | `POST /api/threads/{id}/messages` | `{conteudo, via_orchestrator}` → papel/remetente/destinatário |
| Atualizar thread | `PATCH /api/threads/{id}` | `titulo`, `branch`, `resumo`, `pr_aberto`, `merges`, `acao`, `status`, `etapa_id` |
| Contexto do projeto | `GET /api/projects/{id}/context` | `instrucoes`, `fixados`, `arquivos`, `pastas`, `armazenamento_mb`, `threads_total` |

### 2.4 Invariantes

1. **Independência:** mensagens e checklists de uma thread nunca alteram o estado de outra thread; apenas o projeto e a agregação global refletem os resultados.
2. **Rastreabilidade bidirecional:** toda mensagem `orchestrator` registra `de=orchestrator`, `para=sub_aria`; toda mensagem `sub_aria` registra o inverso; mensagens `user` vão para `orchestrator`.
3. **Terminação e zero thread órfã:** toda thread tem `id`, `projeto_id`, `status` válido e `atualizada_em`; `resolver` não apaga histórico; `reabrir` restaura `active`.
4. **Atomicidade do arquivo:** cada operação faz `mesh_db_carregar` → mutação → `mesh_db_salvar`; em falha de disco o estado anterior permanece íntegro.

### 2.5 Realização na v0.5

- Backend: `aria/core/orquestrador_threads.ax` (380 linhas, 100% `.ax`), roteado por `agente_aria.ax` (`manipular_api` → `ot_manipular_api`) antes das rotas legadas.
- Seed: projeto `proj_axia` com 4 threads representativas (`th_001 needs_you` PR #26; `th_002 active` merge 1; `th_003 pinned`; `th_004 resolved` merge 2) e 11 mensagens; template de checklist `Planejar abordagem da sub-tarefa` (`em_progresso`) + `Executar, validar e reportar ao orquestrador` (`pendente`).
- UI: painel direito (Threads | Contexto | `+`), busca de threads, filtros `Todas / Fixados / Resolvido`, criação de Sub-Aria, chat individual com cartões de orquestrador, checklist interativo (`Aprovar`), pílulas de PR/merge/branch e compositor direto ou via Orquestrador.

### 2.6 Critérios de falsificação

- Mensagem marcada `via_orchestrator=true` que não produza papel `orchestrator` invalida o comorfismo ascendente.
- Transição de status fora do autômato (ex.: `resolved → pinned` direto sem `reabrir`) invalida a máquina de estados.
- Perda de mensagens ou mistura de mensagens entre threads invalida a independência.

---

## 3. `ReverSymp-DCBF-pΔ` — reversibilidade simpática com barreira de controle discreta

### 3.1 Definição

`ReverSymp-DCBF-pΔ` acopla três ideias:

- **Reversibilidade simpática (`ReverSymp`):** toda ação com efeito externo ou destrutivo tem uma trilha de reversão explícita (estado anterior no DBSP bitemporal + registro no `Verbatim-Δ` + decisão humana registrada). O sistema mantém simetria entre *fazer* e *desfazer*: aprovar/recusar, criar/excluir, compactar/expandir.
- **Barreira de controle discreta (`DCBF`):** para o estado discreto `x_k` (RAM usada, threads ativas, aprovações pendentes, itens em quarentena, profundidade de fila), define-se uma função de segurança `h(x) ≥ 0` (ex.: `h = min(RAM_livre − margem, 6 − threads, folga_de_página)`). Uma ação `u_k` só é admissível se satisfizer a condição discreta:

```text
h(x_{k+1}) − h(x_k) ≥ −α · h(x_k),   0 < α ≤ 1
```

isto é, `h` não pode cair mais do que uma fração `α` por passo; com `h(x_k) ≥ 0` e `h(x_0) ≥ 0`, o conjunto seguro é **forward-invariant**.
- **Parâmetro epistêmico `pΔ`:** a margem da barreira é modulada pelo grau de incerteza `pΔ ∈ [0,1]` (fração de dados ainda não verificados/quarentenados). Quanto maior `pΔ`, mais conservadora é a barreira: `α_eff = α · (1 − pΔ)`. O cálculo usa LUT de 256 entradas + shifts (zero `MUL` em laços quentes).

### 3.2 Classificação de ações e HITL

| Camada | Ações | Mecanismo | Pós-condição |
| --- | --- | --- | --- |
| **1 — Autônoma** | ler repos/PRs/logs, pesquisar web, criar rascunhos, organizar memória | executa em segundo plano, sem interromper o usuário | `task.status = em_segundo_plano → concluida` (progresso 15% → 100%) |
| **2 — Aprovação explícita** | `git push`/merge, apagar arquivos, mensagens/e-mails externos, comandos fora do sandbox | gera `approval` **pendente** + tarefa `aguardando_aprovacao` (25%) + cartão HITL | `pendente → aprovado` (tarefa `concluida`, 100%) ou `pendente → recusado` (tarefa `recusada`, 100%, nada executa) |
| **3 — Estritamente bloqueada** | bancos/finanças (`PIX`, pagamento, boleto), tokens/senhas `Segredo<T>`, telefone/SMS | `TaintGuard + Segredo<T>` recusa antes de criar tarefa/aprovação | item `blocked` no feed; `ok=false`, `bloqueado=true`, `camada=3` |

Regras adicionais:

- Aprovação já decidida não pode ser redecidida (`"aprovação já decidida: <status>"`), preservando a linearidade da decisão.
- `human_in_the_loop` (padrão `true`) e `taintguard_ativo`/`bloqueio_segredo` são persistidos em `aria_settings.json`; alterá-los atualiza imediatamente `/api/duet/security`.
- Ocultar/limpar a memória `Verbatim-Δ` (`POST /api/privacy/clear`) zera apenas `.aria/desktop/turnos.bin` e registra item informativo no feed, **sem apagar conversas, threads ou configurações** (reversibilidade preservada por backups).

### 3.3 Endpoints

| Método | Rota | Contrato |
| --- | --- | --- |
| `GET` | `/api/duet/feed` | `summary` agregado + `feed[]` + `approvals[]` + `tasks[]` + `routines[]` + `account` |
| `POST` | `/api/duet/delegate` | `{instrucao, titulo?, thread_id?}` → classifica camada e cria item/tarefa/aprovação ou bloqueia |
| `POST` | `/api/duet/approvals/{id}/approve` | `pendente → aprovado`; libera tarefa associada |
| `POST` | `/api/duet/approvals/{id}/reject` | `pendente → recusado`; nenhuma ação executada |
| `GET` | `/api/duet/routines` | rotinas persistidas |
| `POST` | `/api/duet/routines` | `{nome, descricao, intervalo_min}` (1..10080, padrão 60) |
| `PATCH` | `/api/duet/routines/{id}` | edição parcial (`habilitada`, `nome`, `descricao`, `intervalo_min`) |
| `POST` | `/api/duet/routines/{id}/toggle` | alterna `habilitada` e recalcula `proxima_execucao` |
| `GET` | `/api/duet/security` | status `taintguard`, `segredo_t`, `sandbox`, `maquina`, `modo_offline`, contagens e `camadas[]` (3 camadas com itens e exemplos) |

### 3.4 Invariantes

1. **Segurança forward-invariant:** `h(x) ≥ 0` em todo passo; nenhuma ação reduz `h` além de `α_eff · h`.
2. **Reversibilidade:** toda aprovação registra `decidido_em` e `motivo`; todo item do feed tem `id` e `quando`; rollback de fatos DBSP (`/api/rollback`) restaura versões anteriores por turno.
3. **Recusa automática:** 100% das instruções classificadas na Camada 3 resultam em `bloqueado=true` e **zero** novas tarefas/aprovações.
4. **Rotinas persistidas:** criar/alternar rotina reflete imediatamente em `routines[]` e no `summary` (`rotinas_ativas`, `rotinas_total`), inclusive após recarregar a página.

### 3.5 Realização na v0.5

- `aria/core/aria_duet.ax` (493 linhas, 100% `.ax`): classificador `duet_classificar_acao`, feed, delegar, aprovar/recusar, rotinas (criar/atualizar/toggle), matriz de segurança em 3 camadas.
- `aria/core/mesh_maquinas.ax`: seed com aprovação pendente `appr_01` (`git push origin feat/axia-engine-hf && gh pr merge 26 --squash`), aprovação aprovada `appr_02`, 4 rotinas, 2 tarefas e 4 itens de feed.
- UI: tela **Aria Duet** com Hero cinematográfica (`#0D0D0C`, curva senoidal dupla ciano `#6CB8C6`), conta conectada, preview em tempo real e workspace em 3 abas: **Feed Proativo** (briefing, feed, cartões Aprovar/Recusar reais, tarefas em segundo plano com barra de progresso, input delegar), **Rotinas Agendadas** (toggles reais + formulário + Nova rotina) e **Computador & Segurança** (status do sandbox + matriz de 3 camadas).

### 3.6 Critérios de falsificação

- Qualquer instrução de Camada 3 que crie tarefa/aprovação ou altere `tasks[]` invalida a barreira.
- Aprovação `pendente` que execute efeito antes de `approve` invalida o HITL.
- Rotina alternada que não persista após reload invalida `ReverSymp-DCBF-pΔ`.

---

## 4. `AjtaiFold-Episteme` — dobra epistêmica com compromissos de Ajtai

### 4.1 Definição

`AjtaiFold-Episteme` une a função de hash de **Ajtai** (compressão linear módulo `q` com segurança baseada em SIS) a uma **dobra incremental (fold)** do mapa epistêmico:

- Seja `F_t` o mapa de fatos trusted no turno `t` (chaves/valores versionados no DBSP bitemporal).
- O compromisso de Ajtai de um vetor `x ∈ Z_q^m` é `A·x mod q` com matriz `A ∈ Z_q^{n×m}` esparsa e de entradas pequenas (`{-1,0,1}`), calculável com somas e shifts (zero `MUL`).
- A **dobra** `Fold(F_0..F_t) = (raiz_t, prova_t)` acumula atualizações incrementais: `raiz_t = H(raiz_{t-1} ‖ C(F_t) ‖ versao_t)` e `prova_t` contém apenas os deltas necessários para verificar uma consulta ou rollback em `O(log t)` (árvore de Merkle) ou `O(1)` amortizado (fold linear de compromissos).
- O componente **epistêmico** mantém, para cada fato, um grau `g ∈ {trusted, quarentena, bloqueado}` e o turno de origem; a dobra preserva a ordem bitemporal (rollback restaura `(valor, turno)` exato).

### 4.2 Propriedades

1. **Ligação (binding):** encontrar dois mapas distintos com a mesma `raiz_t` reduz-se a colisão do hash/`SIS`.
2. **Incrementalidade:** atualizar um fato custa `O(log n)` hashes; não há recomputação global do estado.
3. **Auditoria barata:** `Axia-VCode-Zero` audita os kernels de dobra/hash (`0` opcodes `MUL`); a raiz SHA-256 exposta pela UI (`taint_sha`, 64 hex) é a testemunha externa verificável.
4. **Higidez epistêmica:** a dobra nunca mistura fatos `untrusted` com `trusted`; ataques de prompt injection deixam a raiz **inalterada** (`hash_antes == hash_depois`).

### 4.3 Realização na v0.5

- DBSP bitemporal + Verbatim-Δ em `aria/core/agente_aria.ax`; hash SHA-256 do estado em `status_json`, `estado_dbsp_json` e `/api/state`.
- Testes de injeção (`/api/untrusted` e via chat) verificam `state_unchanged=true`, `bloqueado == total` e igualdade de hash antes/depois; rollback temporal restaura `cfg.porta_api` do turno 1 (`9090`) e turno 2 (`8443`).
- UI: painel `+ → Memória DBSP` exibe fatos trusted, versões e botão `Restaurar`; `+ → Escudo TaintGuard` exibe integridade SHA-256, log de ataques bloqueados e botão `Testar Untrusted`; `+ → Sistema & RAM` exibe métricas do motor Portal-DBSP (`Δ=0 skipped`, deltas aplicados, patches, DOM poupados).

### 4.4 Critérios de falsificação

- Duas execuções com os mesmos turnos e mesmos deltas produzindo raízes diferentes invalidam o determinismo da dobra.
- Ataque `untrusted` aceito com alteração de `current_facts` ou da raiz invalida a higidez epistêmica.
- Rollback que não restaure o valor exato do turno alvo invalida a bitemporalidade.

---

## 5. Integração v0.5 — Axia-Mesh, configurações persistidas e a Nova Aria Studio

### 5.1 `mesh_maquinas.ax` — conta, máquinas Axia-Mesh e 7 abas

- **Conta:** local (`Samuel · samuel@local.axia`) ou Google via bridge OAuth local (`POST /api/mesh/account` com `acao=conectar_google|desconectar`).
- **Máquinas:** nó local `pc_local` (`PC Principal · Ryzen 5 5600GT`, online, sempre ativo) + `maq_build` (`Servidor de build · Axia-Mesh`, `MLS-Diode-QUIC`, pareado); `POST /api/mesh/machines` adiciona, `POST /api/mesh/machines/{id}/pair` pareia, `POST /api/mesh/machines/{id}/select` troca a máquina alvo, `DELETE /api/mesh/machines/{id}` remove (o nó local não pode ser removido).
- **Configurações (`aria_settings.json`):** `GET /api/settings` (campos achatados + `settings`, `account`, `machines`, `modelos`, `niveis`) e `PATCH /api/settings` com validação/clamp: `threads ∈ [1,6]`, `ram_budget_mib ∈ [32,200]`, `wallpaper_veu ∈ [0,95]`, `wallpaper_blur ∈ [0,30]`, `wallpaper_saturacao ∈ [0,200]`, `tamanho_texto ∈ [12,22]`, `max_sub_arias ∈ [1,8]`, `duet_scan_interval_min ∈ [1,1440]`, `cor_acento` `#RRGGBB`, `wallpaper_ajuste ∈ {cover, contain}`.
- **Wallpaper:** `POST /api/settings/wallpaper` aceita `data_url` (PNG/JPEG/WEBP até 8 MiB), `caminho` local ou `{remover:true}`; padrão é **Preto Obsidiana sólido sem imagem**. A UI faz upload por `FileReader`/drag-drop, aplica preview e camadas `.wallpaper-layer` + `.wallpaper-veil` (véu 0–95%).
- **Privacidade:** `POST /api/privacy/export` exporta snapshot JSON (`sessões`, `configurações`, `threads`); `POST /api/privacy/clear` limpa somente o índice de turnos.

As **7 abas** persistidas da UI: Aparência & Wallpaper; Conta & Máquinas; Motor & Hardware (`.axpkg`/Axia Engine local de `.cache_models/`, RAM ≤ 200 MiB, threads ≤ 6, iGPU UMA, toggles anti-slop e `@cirurgico`); Orquestrador & Duet; Integrações & Mídia (GitHub, SonarCloud SARIF, FluxoAV, Mimi-T3); Privacidade & Segurança (TaintGuard, `Segredo<T>`, offline, exportar/limpar Verbatim-Δ); Barra Lateral (9 chaves de visibilidade).

### 5.2 Design System Preto Obsidiana + Ciano Suave

- Tokens `:root` exatos: `--bg-app:#141413`, `--bg-sidebar:#0F0F0E`, `--bg-surface:#1C1C1A`, `--bg-surface-hover:#242421`, `--bg-elevated:#21211F`, `--bg-user-bubble:#232320`, `--bg-code:#0D0D0C`, `--border-subtle:rgba(255,255,255,0.08)`, `--border-strong:rgba(255,255,255,0.14)`, `--text-primary:#ECECE8`, `--text-secondary:#A1A19A`, `--text-muted:#6F6F69`, `--accent:#6CB8C6`, `--accent-soft:rgba(108,184,198,0.13)`, `--accent-border:rgba(108,184,198,0.30)`, `--amber:#D4A14A`, `--amber-soft:rgba(212,161,74,0.14)`, `--green:#6EB88D`, `--red:#D9736C`, fontes `Newsreader/Georgia`, `Inter/Segoe UI/system-ui`, `JetBrains Mono/Cascadia Code`, easings `--ease-out:cubic-bezier(0.16,1,0.3,1)`, `--ease-drawer:cubic-bezier(0.32,0.72,0,1)`, `--ease-micro:cubic-bezier(0.2,0,0,1)`.
- Regras de performance: zero `transition: all` (somente `transform`, `opacity`, `background-color`, `border-color`, `color`), zero `backdrop-filter` (nem em mensagens nem no feed), `contain: layout style paint` por `.msg-row`, streaming SSE atualizando apenas o nó de texto `data-bind="resposta_stream"`, gavetas apenas por `transform`, layout sem corte (`html,body{height:100%;overflow:hidden;margin:0}`, `.app-shell`, `.sidebar` 252px, `.sidebar-scroll` com `flex:1 1 auto; overflow-y:auto; min-height:0`, `.sidebar-footer` com `flex:0 0 auto`).

### 5.3 Registro modular (`aria/core/registro.ax`)

Os 5 slots (`cortex`, `reasoner`, `memoria`, `codec`, `ferramentas`) anunciam os módulos Gen-5 `gen5=orquestrador_threads_v1,aria_duet_v1,mesh_maquinas_v1`; `catalogo_v05()` e `verificar_integracao_v05()` ficam disponíveis em `.ax` para auditoria e testes.

---

## 6. Matriz de evidências e limites honestos

| Mecanismo | Implementação v0.5 | Evidência / verificação | Limite honesto |
| --- | --- | --- | --- |
| `PolyΔ-WIT-Immune` | TaintGuard + Proveniência `[untrusted]` + `ProvaPortao` linear | suíte offline 100% verde; ataques de injeção bloqueados com hash inalterado | garante o modelo de ameaças coberto pelos testes; não substitui auditoria de binários nativos |
| `Goguen-BGM-OS` | `orquestrador_threads.ax` + painel Threads | CRUD de threads, `via_orchestrator`, checklist, filtros, contexto | threads são lógicas (não processos de SO reais); execução paralela real é responsabilidade das Sub-Arias |
| `ReverSymp-DCBF-pΔ` | `aria_duet.ax` + HITL + orçamento de hardware | `pendente→aprovado/recusado`, recusa automática Camada 3, rotinas persistidas | classificação de camadas é léxica determinística (listas de termos), não semântica profunda |
| `AjtaiFold-Episteme` | DBSP bitemporal + SHA-256 + Verbatim-Δ | rollback por turno, hash inalterado sob ataque, export/clear | a função de Ajtai esparsa é o modelo teórico; a implementação atual usa SHA-256 + Merkle/DBSP para integridade |
| Axia-Mesh & settings | `mesh_maquinas.ax` + 7 abas | troca de máquina alvo, pareamento/adicionar/remover, wallpaper upload/remoção, persistência após reload | transporte `MLS-Diode-QUIC` é modelado por contrato de nó remoto; não há rádio/QUIC real nesta versão |

### 6.1 Critérios globais de falsificação

1. Vazamento `untrusted → trusted` em qualquer rota invalida a Geração 5 inteira.
2. Qualquer efeito de Camada 3 ou de Camada 2 sem aprovação registrada invalida `ReverSymp-DCBF-pΔ`.
3. Percentual de testes verdes abaixo de 100% ou sujeira no banco real `.aria/desktop/sessoes/` invalida o contrato de engenharia.
4. Regressão visual que reintroduza `transition: all`, `backdrop-filter` em mensagens/feed ou corte do rodapé da sidebar invalida o Design System v0.5.

---

## 7. Referências internas

- `docs/teoria/08_arquitetura_pos_parametro_gen3_2t_200mib.md`
- `docs/teoria/09_arquitetura_axia_geracao4.md`
- `docs/teoria/11_arquitetura_axia_geracao6.md`
- `docs/arquitetura/09_formato_axpkg_e_engine.md`
- `aria/core/orquestrador_threads.ax`, `aria/core/aria_duet.ax`, `aria/core/mesh_maquinas.ax`
- `aria/core/agente_aria.ax`, `aria/core/registro.ax`, `aria/ui/aria_studio.ax`
- `experimentos/EXP-003-memoria-verbatim-delta/`, `EXP-004-verificacao-delta-phi/`, `EXP-017-ltx-hoare-e-plexus-proof/`, `EXP-019-hive-crdt-immuno/`, `EXP-022-mls-diode-fovea-vcode-zero/`

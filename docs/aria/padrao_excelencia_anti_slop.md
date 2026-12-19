# Padrão de Excelência Anti-Slop — `aria/core/padrao_excelencia.ax`

> Módulo permanente 100% `.ax` da Aria (v0.4.1-alpha). Transforma comandos simples em
> entregas completas, executáveis e com acabamento profissional — sem vazar notas
> internas de auditoria, crítica ou referências de arquivos no texto final.

## 1. Problema que resolve

Pedidos curtos do tipo “crie uma landing page”, “implemente um sistema em Python” ou
“faça um plano de arquitetura” costumavam receber respostas parciais: esqueletos com
`TODO`, `pass`, `Lorem ipsum`, `...resto`, `implemente aqui`, código truncado ou
`transition: all` em CSS. O módulo **Padrão de Excelência** atua em três frentes
determinísticas, sem depender de prompt gigante:

1. **Briefing silencioso por domínio** — expande o pedido em requisitos de excelência
   injetados apenas no system prompt do LLM (nunca aparecem na resposta).
2. **Auditoria anti-slop determinística** — varre a saída procurando marcadores de
   rascunho/placeholder e código truncado.
3. **Um refinamento silencioso** — nos níveis **Médio, Alto, Extremamente Alto e Máximo**,
   se a auditoria apontar problemas, a Aria faz **no máximo 1 passada extra** de LLM para
   corrigir a entrega e registra uma etapa discreta na Linha do Tempo:
   `Refino de Excelência · OK`.

## 2. API pública (`.ax`)

Arquivo: `aria/core/padrao_excelencia.ax` (importado por `aria/core/agente_aria.ax`).

| Função | Assinatura | Papel |
| --- | --- | --- |
| `detectar_pedido_construcao` | `(mensagem: Texto) -> Texto` | Retorna `"ui"`, `"codigo"`, `"arquitetura"` ou `""` (casual/inativo). |
| `eh_pedido_construcao` | `(mensagem: Texto) -> Booleano` | Atalho booleano para `detectar_pedido_construcao != ""`. |
| `rotulo_dominio` | `(dominio: Texto) -> Texto` | Rótulo legível do domínio. |
| `expandir_briefing_dominio` | `(dominio: Texto) -> Texto` | Briefing silencioso do domínio (vazio para casual). |
| `expandir_briefing_excelencia` | `(mensagem: Texto) -> Texto` | Detecta o domínio e devolve o briefing correspondente. |
| `auditar_qualidade_saida` | `(texto: Texto) -> Texto` | JSON com `nivel`, `score`, `problemas`, `lista`, `precisa_refino`, `truncado`. |
| `instrucao_refino_excelencia` | `(dominio: Texto) -> Texto` | Instrução de sistema do refinamento silencioso. |
| `prompt_refino_excelencia` | `(mensagem, rascunho, dominio, problemas) -> Texto` | Prompt do refinamento único (sem citar auditoria/crítica). |

### 2.1 Detecção de pedido de construção

`detectar_pedido_construcao` exige **verbo de construção** (criar, fazer, montar,
desenvolver, construir, gerar, escrever, implementar, programar, desenhar, projetar,
planejar, elaborar, preparar, redigir, produzir, refatorar, corrigir, otimizar, analisar,
pesquisar, avaliar, auditar, revisar, documentar, atualizar, melhorar, redesenhar) ou
frase de pedido forte (`quero um/uma…`, `preciso de um/uma…`, `me dá um/uma…`) **mais**
um alvo do domínio. Perguntas abertas iniciadas por “como…”, “o que…”, “qual…”,
“me explica…”, “explica…” não disparam construção.

- **UI/Web/HTML/CSS/.ax (`ui`)**: landing page, página, site, website, web app, interface,
  UI/UX, tela, dashboard, painel visual, componente, layout, formulário, HTML, CSS,
  Tailwind, frontend, portfólio, e-commerce, navbar, hero, design system, tema visual,
  menu, modal, card/cartão.
- **Código/Sistemas/Apps (`codigo`)**: código, script, função, classe, algoritmo, API,
  backend, servidor, CLI, biblioteca, pacote, app, aplicativo, programa, sistema,
  ferramenta, bot, extensão, plugin, automação, jogo, CRUD, banco de dados, SQL, parser,
  compilador, módulo, software, microsserviço, pipeline, ETL, scraper, webhook, SDK,
  linguagens/arquivos (`.ax`, `.py`, `.js`, `.ts`, Python, JavaScript, TypeScript, Rust,
  Java, C++, C#), refatoração, bug, erro, teste/testes.
- **Arquitetura/Planos/Pesquisa (`arquitetura`)**: arquitetura, plano, planejamento,
  roadmap, pesquisa, relatório, estratégia, proposta, documento, documentação,
  especificação, design doc, RFC, estudo, benchmark, comparativo, comparação,
  diagnóstico, blueprint, manual, guia, roteiro, protótipo.
- **Casual (`""`)**: saudações, opinião, piada, agradecimento, conversa geral e perguntas
  conceituais sem alvo de construção — briefing inativo, nenhuma etapa extra.

### 2.2 Briefings silenciosos

Injetados no system prompt como `"PADRÃO DE EXCELÊNCIA — …"` (o modelo é instruído a
nunca mencionar o briefing).

- **UI/Web/HTML/CSS/.ax**: identidade visual autoral e coerente; contraste WCAG AA/AAA;
  hierarquia tipográfica clara; grid 4/8px; conteúdo realista (zero Lorem ipsum/placeholder);
  responsivo de verdade; micro-interações GPU-puras (`transform`, `opacity`,
  `background-color`, `border-color`, 60–120 FPS, `prefers-reduced-motion`), **zero
  `transition: all`**, zero blur pesado em scroll; estados hover, focus-visible, active,
  disabled, empty, loading, erro e sucesso; acessibilidade; entrega completa e autocontida
  (HTML/CSS/JS ou `.ax`), executável e pronta para Artifacts.
- **Código/Sistemas/Apps**: código completo, executável e funcional de ponta a ponta, sem
  `TODO`, `FIXME`, `pass`, esqueleto, `implemente aqui`, Lorem ipsum, `...resto` ou código
  truncado; modular; tipagem explícita quando disponível; edge cases e validação de
  entrada; tratamento de erros; dependências e comandos explícitos; exemplo de uso/testes;
  blocos de código fechados e prontos para Artifacts.
- **Arquitetura/Planos/Pesquisa**: concreto e acionável; métricas mensuráveis, números,
  orçamentos e critérios de aceite; trade-offs, riscos, dependências e alternativas
  descartadas; fases com entregáveis; evidências/hipóteses explícitas; recomendação
  objetiva e próximos passos.

### 2.3 Auditoria anti-slop (`auditar_qualidade_saida`)

Detecta, fora de contexto de código saudável, os marcadores:

| Marcador | Peso |
| --- | --- |
| `TODO` (maiúsculo, `todo:`, `[TODO`, `// TODO`, `# TODO`) | 25 |
| `FIXME` | 25 |
| `Lorem ipsum` | 30 |
| `...resto` / `…resto` / `... resto` | 25 |
| `implemente aqui` / `implementar aqui` | 30 |
| `transition: all` (com ou sem espaço) | 20 |
| Código truncado: cerca ``` ímpar, final `...`/`…`, `código truncado`, `resto do código`, `[truncado]`, `(continua...)` | 30 |

O JSON retornado traz `nivel` (`ok`, `medio`, `alto`, `extremo`, `maximo`), `score`
(100 − pesos, mínimo 0), `problemas` (contagem), `lista` (marcadores separados por
vírgula), `precisa_refino` (booleano) e `truncado` (booleano).

### 2.4 Refinamento silencioso e etapa discreta

Em `aria/core/agente_aria.ax`, `refinar_com_excelencia(...)`:

- só age quando `detectar_pedido_construcao(mensagem) != ""`;
- roda nos níveis **Médio, Alto, Extremamente Alto e Máximo**;
- se `precisa_refino` e o LLM está disponível, faz **exatamente 1** chamada silenciosa
  com `instrucao_refino_excelencia` + `prompt_refino_excelencia`, usando o mesmo
  histórico estruturado;
- salva a etapa na Linha do Tempo com nome **`Refino de Excelência · OK`** e detalhe
  discreto (`verificação anti-slop sem pendências`, `1 refinamento silencioso (nível →
  nível)`, ou `modo offline sem LLM`), sempre com `domínio=...`;
- **nunca** grava `Auditoria:`, `Crítica:` ou notas internas no texto final — a resposta
  ainda passa por `sanitizar_resposta_final` em `finalizar_chat`.

O nível automático (`resolver_nivel_auto`) eleva pedidos de construção de `baixo` para
`medio` no mínimo, garantindo briefing + refinamento no modo Padrão/Auto. No nível
Baixo manual o briefing é injetado, mas não há refinamento (resposta curta).

## 3. Higiene de conversa (Bloco 2)

### 3.1 Histórico estruturado de roles

- `montar_historico_n(caixa, n)` em `agente_aria.ax` monta um **array JSON** de
  `{"role": "user"|"assistant", "content": ...}` a partir de `caixa.ultimos("mensagens")`,
  limitado a **6 turnos / 12 mensagens**, alternado, começando em `user` e terminando em
  `assistant`, com conteúdo sanitizado (máx. 2000 chars por mensagem). Nunca usa o bloco
  achatado `"Operador: … Aria: …"`.
- Todas as chamadas `llm.chat(..., historico=hist_llm)` usam esse array. O backend
  `AriaLLMRuntime.chat` (`axia_lang/stdlib/llm_driver.py`) monta `messages` no formato
  OpenAI com `system` + histórico `user/assistant` + `user` atual.
- `_historico_para_mensagens` (`axia_lang/runtime.py`) aceita lista Python, string JSON
  ou texto legado `Operador:/Aria:`; sanitiza conteúdo legado e limita aos últimos 6
  turnos.

### 3.2 Sanitização de histórico legado

`_sanitizar_conteudo_historico` (Python) e `sanitizar_historico_conteudo` (`.ax`) removem,
fora de blocos de código:

- `Referências de código` / `Referências de código (repositório)`;
- `Auditoria Sheaf…` e `Conclusão Sheaf…`;
- bloco `Crítica:` e seus itens;
- marcadores de citação `[1]`…`[6]`;
- prefixos repetidos `Aria:`.

Sessões antigas carregadas por `carregar_sessao_em_caixa` também passam pelo sanitizador
e ganham `code_refs: []` quando ausente.

### 3.3 `code_refs` estruturado (Linha do Tempo)

- Referências de código **nunca** são coladas no texto da resposta (`anexar_referencias`
  é no-op e `sanitizar_resposta_final` corta vazamentos).
- `finalizar_chat` inclui `code_refs` (array JSON de `"arquivo:linha"`) na mensagem salva
  e no JSON de resposta; a UI `aria/ui/aria_studio.ax` exibe os chips dentro da Linha do
  Tempo (`code-refs`, `code-refs-chip`) somente quando `msg.code_refs.length > 0`.
- `tema_repositorio` só retorna verdadeiro com **pedido explícito de inspeção de
  código/arquivos do projeto**: caminho/arquivo/módulo real do repositório (ex.:
  `portal_compiler`, `aria/core/`, `agente_aria.ax`), ou verbo de inspeção + objeto de
  código + escopo de projeto (`olha o código do projeto`, `inspeciona os arquivos do
  projeto`), ou comandos diretos equivalentes. Saudações e conversa geral como
  `"opa aria, eai? aprimorei ainda mais, testa ai"` retornam `code_refs == []` e nenhuma
  etapa de recuperação em qualquer profundidade.

## 4. Registro modular

`aria/core/registro.ax` mantém os 5 slots evolutivos e registra o contrato
`anti_slop=padrao_excelencia_v1` nos contratos de `reasoner` e `ferramentas`, além do
catálogo `[excelencia] padrao_excelencia.ax` e da função
`verificar_integracao_excelencia()`.

## 5. Integração no pipeline (`responder_mensagem`)

1. Antes de montar o prompt: `hist_llm = montar_historico_n(caixa, 12)`,
   `dominio_exc = detectar_pedido_construcao(mensagem)`, reset de
   `code_refs_ultima`/`refino_passo`.
2. `resolver_nivel_auto`: pedido de construção nunca fica em `baixo` (mínimo `medio`).
3. `sys_base += expandir_briefing_excelencia(mensagem)` quando `dominio_exc != ""`.
4. Nos níveis Médio/Alto/Extremo/Máximo, após a resposta principal:
   `refinar_com_excelencia(...)` → no máximo 1 chamada LLM extra; o passo retornado é
   anexado à Linha do Tempo (`Refino de Excelência · OK`).
5. `finalizar_chat`: sanitiza resposta, persiste `code_refs` estruturado e limpa
   `code_refs_ultima`.

## 6. Testes

- `aria/tests/test_padrao_excelencia.py` — detecção de domínio, briefings, auditoria de
  cada marcador, refinamento único com LLM fake (briefing no system, 1 refinamento,
  etapa `Refino de Excelência · OK`, zero vazamento de `Auditoria:`/`Crítica:`), casual
  inativo e registro.
- `aria/tests/test_aria_clean_conversation.py` — histórico como array de roles, payload
  `system/user/assistant` real, sanitização de legado (`Referências de código`,
  `Auditoria Sheaf`, `Conclusão Sheaf`, `Crítica:`, `[1]..[6]`, últimos 6 turnos),
  `code_refs` estruturado e `code_refs == []` para saudação/conversa geral; UI da Linha
  do Tempo.

Execução:

```bash
python scripts/run_all_tests.py
python -m pytest aria/tests/test_padrao_excelencia.py aria/tests/test_aria_clean_conversation.py -q
```

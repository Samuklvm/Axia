# Axia v0.2.0-alpha — Mako Studio autônoma, 6 níveis de pensamento e Portal-Atmos MUL=0

Segunda release pública da **Axia (`.ax`, Cálculo ΔΦ)** e da **Mako Studio**, o aplicativo desktop escrito 100% em Axia. Esta versão entrega a Mako realmente autônoma, uma interface editorial anti-slop com fundo vivo declarativo em `.ax`, documentação multilíngue sincronizada e a consolidação dos codecs cognitivos `EXP-007..012`.

## Destaques

### 1. Mako autônoma e contextual
- **Roteamento natural sem comandos obrigatórios:** conversa, memória trusted, busca web, ferramentas locais e LLM local são escolhidos autonomamente em `.ax`; `/comandos` continuam opcionais.
- **Reescrita contextual de busca:** continuações herdam o tópico real da conversa (ex.: após "Claude Opus 5.5", "todos ai sao confiaveis kkkkk pode prosseguir" pesquisa o tópico correto), com merge restrito a consultas curtas (≤ 2 termos) e limpeza de tópico/fontes em nova sessão.
- **Memória natural trusted:** "lembre que...", "esqueça...", correções e rollback em linguagem natural viram fatos DBSP nas chaves corretas (`cfg.porta_api`, `cfg.timeout_api`, `sys.policy`, `pessoa.*`, `nota.*`).
- **Retrieval apenas quando faz sentido:** contexto de repositório/código só entra em conversa sobre o repo/Axia; README e código nunca são injetados em conversa comum.
- **Telemetria real de LLM:** `llm_dormindo` e `llm_ram_mb` atualizam a pílula da topbar e `/api/status` com RAM real do `llama-server` (Soneca ↔ Ativo).
- **6 níveis de profundidade de pensamento:** Padrão (auto-adaptativo), Baixo, Médio, Alto, Extremamente Alto e Máximo, com passadas reais (1/1/2/2/4), auditoria determinística `Sheaf-⊢` em `.ax` e timeline transparente.
- **Ferramentas autônomas com guarda:** leitura de arquivos do workspace, comandos locais seguros (≤ 60 s), leitura de páginas `http(s)` em quarentena `untrusted`, abertura de URLs e listagem de módulos; TaintGuard bloqueia injeções antes de qualquer ferramenta.

### 2. Redesign editorial anti-slop da Mako Studio
- **Seleção de texto liberada:** `user-select: text` no palco, mensagens, markdown, código, fontes, timeline e hashes + `text_select=True` no WebView2.
- **Envio otimista com estágios reais:** primitiva declarativa `otimista=true ao_vivo=true campo="entrada" lista="mensagens"` no compilador Portal; a mensagem do usuário aparece na hora e a bolha "Pensando..." exibe etapa/detalhe reais via polling `/api/progress` (160 ms) alimentado por `sistema.progresso(...)` no runtime.
- **Copiar em respostas e blocos de código:** botão `.copy-answer` e `.md-copy` com fallback de cópia.
- **Visual limpo:** sidebar enxuta sem "Modos Rápidos", inspetor em gaveta de vidro recolhido por padrão, topbar minimalista com pílula RAM/LLM clicável, mensagens em coluna de leitura de `740 px` com `line-height: 1.68`, timeline ultra-discreta (`✦ resumo ▾`) e composer em pílula com Profundidade / Web / Atmosfera / enviar.

### 3. Portal-Atmos ΔΦ — fundo vivo 100% declarativo em `.ax`
- Bloco `atmosfera CampoNoturno { ... }` no dialeto Portal (AST, lexer, parser, typechecker e compiler), compilado para **Canvas2D + CSS GPU, zero WebGL**.
- Arte padrão [`mako/assets/biome-flowers.jpg`](../mako/assets/biome-flowers.jpg) (1376×768, JPEG) servida por rota segura `/assets/<nome>`.
- **Física inteira em ponto fixo com bit-shifts (`mul0_ponto_fixo`, `MUL=0`):** `mul0PhysicsStep` sem operador de multiplicação no corpo; 26 partículas, 52 estrelas, parallax de 3 px e fallback de gradiente estelar.
- **Hibernação zero-delta:** `visibilitychange`, `blur` e `focus` pausam/retomam o `requestAnimationFrame` com `cancelAnimationFrame` (0 quadros enquanto oculto, `hiddenPauses` auditável via `window.__atmos.stats()`).
- **Reatividade cognitiva:** `thinking`, profundidade (`setDepth`), pulso de busca web (`pulseWeb`) e ripple do TaintGuard (`shieldRipple` ao subir `taint_total`).
- **Modos:** Viva, Estático e Pergaminho (tema claro editorial), com toggle "Atmosfera" sincronizado a `atmosfera_ativa`/`atmosfera_modo`.

### 4. Documentação, codecs e ciência
- 4 READMEs sincronizados (PT-BR, EN, ZH-CN, JA) com botões de idioma no topo, seção da Mako renovada e placar real dos codecs cognitivos `EXP-007`, `EXP-009`, `EXP-010`, `EXP-011` e `EXP-012` (todos com `0` instruções de multiplicação no assembly auditado).
- `docs/diario_pesquisa.md` e `docs/relatorio_auditoria_completa_axia.md` atualizados com as Sessões #21–#22 e as seções 11–13.
- Versão promovida para **`0.2.0-alpha`** em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py` e runtime (`axia_lang/stdlib/sistema.py`), mantendo o verificador de updates coerente com a release.

## Validação e integridade

- **Suíte completa:** `python scripts/run_all_tests.py` → **191 passed, 0 failed, 6 skipped, 0 errors em 36 arquivos** (skips são testes live opcionais documentados).
- **Live validations:** `MAKO_TEST_LIVE_AUTO=1` (roteamento/busca contextual/memória), `MAKO_TEST_LIVE_DEPTH=1` (passadas 1/1/2/2/4, `-t 6`), `MAKO_TEST_LIVE_WEB=1` (busca e leitura reais) e validação ao vivo da UI via WebView2/CDP (atmosfera MUL=0, hibernação em blur, modos, envio otimista com estágios reais, cópia, gaveta do inspetor, ripple do TaintGuard).
- **Integridade histórica SHA-256:** `71` arquivos em `experimentos/EXP-*/resultados/run_01/**`, hash agregado `dda5e523ef00f0306ccd977b5b46d256aaa0d3f17b6643dae8a013de60b1007b`, `0` alterados vs. HEAD; nenhum `.gguf` rastreado.
- **Links:** `python scripts/check_readme_links.py` → **4 READMEs, 224 links relativos verificados, 0 quebrados, 0 erros estruturais** (botões de idioma e Mermaid OK).
- **Axias checks:** `mako/app/mako_desktop.ax` (91 funções) e `mako/ui/mako_studio.ax` (Portal: 2 temas, 41 estados, 35 ações, 1 atmosfera, 302 nós) aprovados; `node --check` no `portal.js`/`portal_delta.js` gerados.

## Commits

- `c33ea7f` — `feat(mako): roteamento 100% autonomo, reescrita contextual de busca e 6 niveis de profundidade de pensamento`
- `ee9c0b5` — `feat(portal+ui): redesign editorial anti-slop da Mako Studio com wallpaper vivo Portal-Atmos MUL=0, envio otimista e selecao de texto`
- commit de release — `release: v0.2.0-alpha - Mako Studio autonoma, 6 niveis de pensamento e Portal-Atmos MUL=0`

## Atualizar

```powershell
git pull --ff-only
pip install -e ".[desktop]"
mako app
```

**Diff completo:** https://github.com/Samuklvm/Axia/compare/v0.1.0...v0.2.0-alpha

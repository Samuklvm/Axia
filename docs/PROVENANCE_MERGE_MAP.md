# Mako Studio — Mapa de Proveniência e Fusão Real (`PROVENANCE_MERGE_MAP`)

Este documento rastreia **100% dos arquivos, componentes, hooks e utilitários reais** reutilizados e fundidos dos 4 repositórios open-source de origem para construir a nova interface oficial do **Mako Studio** (`mako/studio_web/`). Nenhum módulo foi reescrito do zero como protótipo descartável: a aplicação é uma fusão estrutural real sobre **Vite 5 + React 18 + TypeScript/JSX + Tailwind CSS**.

---

## 1. Resumo dos 4 Repositórios Upstream Auditados

| Origem | Repositório | Commit Auditado | Licença | Papel na Fusão |
| :--- | :--- | :---: | :---: | :--- |
| **Base A — Open-claude** | `https://github.com/Damienchakma/Open-claude` | `13200a1` | MIT | **Host estrutural principal** (Vite 5 + React 18 + Tailwind v4): shell editorial, sidebar, composer, fluxo de leitura de mensagens, thinking display, menu/dialog, contextos e CSS base. |
| **Base B — LibreChat** | `https://github.com/danny-avila/LibreChat` | `f88d259` | MIT | **Poder funcional transplantado:** sistema de árvore/ramificação de mensagens (`branchMemory` + `SiblingSwitch`), presets e parâmetros avançados de modelo (`presets.ts` + `ParameterDrawer`), normalização de artefatos/MIME/Mermaid (`artifacts.ts`), busca global e atalhos de teclado. |
| **Módulo C — Open Artifacts** | `https://github.com/code/app-open-artifacts` | `c032aeb` | MIT | **Motor real de Artefatos:** parser de stream `<artifact>`/`<antArtifact>`/`<thinking>` (`parseMessage`), painel `ArtifactPanel`, `HTMLArtifact` (iframe `srcDoc` ao vivo), `ReactArtifact` (renderização React/JSX ao vivo) e hook `useCopyToClipboard`. |
| **Módulo D — E2B Fragments** | `https://github.com/e2b-dev/fragments` | `3b11c7f` | Apache-2.0 | **Motor real de Fragments / Live Sandbox:** `Preview`, `FragmentCode` (multi-arquivo + download), `FragmentWeb` (iframe + reload + URL), `FragmentInterpreter` (`stdout`/`stderr`/`runtimeError`/imagens base64), `FragmentPreview`, `CodeView` + `code-theme.css`, `templates.ts`, `types.ts` e `schema.ts`. |

---

## 2. Escolha do Host Estrutural Principal

**Host escolhido:** `Open-claude` (`mako/studio_web/`) evoluído para suportar `.jsx` + `.tsx`/`.ts` (via TypeScript + Vite 5).

**Justificativa técnica objetiva:**
1. **`LibreChat/client`** depende de pacotes de monorepo interno (`librechat-data-provider`, `@librechat/client`, `@librechat/chat`) acoplados a MongoDB/Redis/Express. Transplantar seus módulos funcionais desacoplados (`branch.ts`, `presets.ts`, `artifacts.ts`, `SiblingSwitch`, `ParameterDrawer`, busca global e atalhos) dentro do host Vite enxuto do `Open-claude` preserva **100% da capacidade funcional** sem arrastar dependências de banco/SaaS que não existem no Mako local-first.
2. **`Open-claude`** já roda nativamente em **Vite 5 + React 18.2 + Tailwind v4**, gerando um bundle estático limpo (`mako/studio_web/dist/`) servido diretamente pelo servidor nativo da Axia (`axia_lang/stdlib/portal_server.py`) dentro da janela desktop WebView2 ou navegador.
3. **`Open Artifacts`** e **`E2B Fragments`** compartilham exatamente **React 18 + Tailwind + Lucide + Radix/Prism**, permitindo o transplante direto de seus componentes reais removendo apenas imports exclusivos de `next/*` (`next/image` → `<img>` padrão, `process.env.NEXT_PUBLIC_*` → `import.meta.env.*` / runtime local).

---

## 3. Mapa Exato Arquivo-a-Arquivo da Fusão

### 3.1 Arquivos Transplantados de `Open-claude` (`13200a1`) → `mako/studio_web/`

| Arquivo Original (`_upstream_sources/open-claude/`) | Destino em `mako/studio_web/` | Adaptação Aplicada |
| :--- | :--- | :--- |
| `vite.config.js`, `postcss.config.cjs`, `tailwind.config.js`, `index.html`, `package.json` | `mako/studio_web/*` | Adicionado suporte TypeScript (`tsconfig.json`), proxy dev `/api` → backend Mako, novo ícone/favicon Mako, dependências fundidas (`zod`, `mermaid`, `prismjs`). |
| `src/App.jsx`, `src/main.jsx` | `src/App.jsx`, `src/main.jsx` | Unificado com `MakoStudio` + `ThemeProvider` (tema escuro Mako `#111214` padrão) + `ChatProvider` conectado ao `makoAdapter`. |
| `src/chat-ui.css`, `src/index.css` | `src/chat-ui.css`, `src/index.css` | Tokens reconciliados para o Design System derivado do novo ícone Mako (`#111214`, `#0E0F12`, `#181A1F`, `#07214C`, `#7B88FF`, `#F3F4F8`, `#9CA3B8`), preservando tema claro opcional. |
| `src/context/ChatContext.jsx`, `src/context/ThemeContext.jsx` | `src/context/*` | Conectado ao backend real do Mako (`makoAdapter`), adicionando histórico persistente do servidor, árvore de branching do LibreChat e estado unificado de `Artifacts` + `Fragments` (descartados modos legados não presentes nos 4 upstreams). |
| `src/components/ChatWorkspace.jsx` | `src/components/ChatWorkspace.jsx` | Fundido com busca global + presets/parâmetros LibreChat + `MakoWorkbench` split-view redimensionável (Artifacts + Fragments) + telas preservadas de **Exploração do Chrome** (`ChromeExploreView.tsx`) e **Modo de Estudos & Mako Lab** (`StudyModeView.tsx`) + identidade Mako + ícone novo. |
| `src/components/Sidebar.jsx` | `src/components/Sidebar.jsx` | Fundido com novo ícone Mako, busca rápida, fixar/renomear/exportar/excluir conversas sincronizado com o backend Mako, e acesso a Artifacts, Fragments, **Chrome** e **Estudos**. |
| `src/components/ChatComposer.jsx` | `src/components/ChatComposer.jsx` | Fundido com seletor real de modelos/motores do Mako (`Mako obl 1.0`, modelos locais `.axpkg` e `Mako Core`), botão de parâmetros avançados/presets (LibreChat), upload de anexos, toggles Web/Estudo Profundo/Artifacts. |
| `src/components/ChatMessage.jsx` | `src/components/ChatMessage.jsx` | Fundido com avatar oficial Mako (`/mako-icon.png`), `SiblingSwitch` de branching (LibreChat), cartões inline clicáveis de `Open Artifacts` e `E2B Fragments`, botão **Executar** em blocos de código, edição-como-ramificação, regeneração-como-ramificação e salvar na memória (`Verbatim-Δ`). |
| `src/components/ThinkingDisplay.jsx`, `src/components/CitationDisplay.jsx`, `src/components/Dialog.jsx`, `src/components/Menu.jsx` | `src/components/*` | Reestilizados no tema Mako (sem dependência de `framer-motion`) e conectados ao stream SSE real do Mako (`stage`, `delta`, `sources`). |
| `src/components/SettingsModal.jsx` | `src/components/SettingsModal.jsx` | Conectado 100% às configurações reais do Mako (`/api/settings`, `/api/modules`, `/api/cerebro/ativar`, `/api/state`, `/api/save_memory`, `/api/sleep`/`/api/wake`, `/api/update/check`, `/api/update/apply`, `/api/privacy/*`) — zero controle mock. |
| `src/lib/chat-ui.js` | `src/lib/chat-ui.js` | Preservado e estendido para arquivos `.ax`, exportação Markdown Mako e extração de blocos de artefato. |

### 3.2 Arquivos Transplantados de `LibreChat` (`f88d259`) → `mako/studio_web/src/librechat/`

| Arquivo Original (`_upstream_sources/librechat/client/src/`) | Destino em `mako/studio_web/src/librechat/` | Adaptação Aplicada |
| :--- | :--- | :--- |
| `utils/branch.ts` | `src/librechat/branch.ts` | Preservado `branchMemory` (`localStorage` de ramos por conversa) + helpers de árvore de mensagens (`buildMessageBranches`, `getActiveBranchPath`, `switchBranchSibling`) desacoplados de `@librechat/chat`. |
| `utils/presets.ts` | `src/librechat/presets.ts` | Preservada tabela `CLEARABLE_PRESET_FIELDS`, `buildPresetUpdate`, `getPresetTitle` e armazenamento local de presets Mako (`temperature`, `top_p`, `max_tokens`, `effort`, `systemPrompt`, `web_search`, `artifacts`). |
| `utils/artifacts.ts` | `src/librechat/artifacts.ts` | Preservados mapas `artifactFilename`, normalização de tipos MIME (`text/html`, `application/vnd.react`, `image/svg+xml`, `application/vnd.mermaid`, `text/markdown`) e `getArtifactFilename`. |
| `components/Nav/KeyboardShortcutsDialog.tsx` + `components/Nav/SearchBar.tsx` + controles de parâmetros de `components/Endpoints/Settings/` | `src/librechat/SiblingSwitch.tsx`, `src/librechat/ParameterDrawer.tsx`, `src/librechat/KeyboardShortcutsModal.tsx` | Adaptados ao sistema de diálogos/tokens do Mako Studio com navegação real de ramos (`1 / N`), painel de parâmetros/presets e modal de atalhos. |

### 3.3 Arquivos Transplantados de `Open Artifacts` (`c032aeb`) → `mako/studio_web/src/open-artifacts/`

| Arquivo Original (`_upstream_sources/open-artifacts/`) | Destino em `mako/studio_web/src/open-artifacts/` | Adaptação Aplicada |
| :--- | :--- | :--- |
| `lib/utils.ts` | `src/open-artifacts/lib/parseArtifactMessage.ts` | Preservado `parseMessage`, `combineTextParts`, `ArtifactMessagePartData`, `MessagePart`, `cn` e `convertFileToBase64`; estendido para reconhecer também `<antArtifact>`, `<think>` e `◁think▷` além de `<artifact>` e `<thinking>`. |
| `lib/hooks/use-copy-to-clipboard.ts` | `src/open-artifacts/lib/useCopyToClipboard.ts` | Transplantado integralmente. |
| `components/artifact/index.tsx` | `src/open-artifacts/components/ArtifactPanel.tsx` | Preservada estrutura `ArtifactPanel` (`Preview` / `Code`, Copy, Close), adicionando renderização nativa de **SVG** e **Mermaid**, botão **Download**, **Tela Cheia**, histórico/versões e ação **"Abrir no Fragments"** no tema Mako. |
| `components/artifact/html.tsx` | `src/open-artifacts/components/HTMLArtifact.tsx` | Preservada renderização `iframe srcDoc` + `SyntaxHighlighter` (`oneDark`), removendo injeção externa opcional desnecessária. |
| `components/artifact/react.tsx` | `src/open-artifacts/components/ReactArtifact.tsx` | Preservado fluxo de preview/code de componentes React; substituído iframe externo `NEXT_PUBLIC_ARTIFACT_RENDERER_URL` por gerador `srcDoc` autocontido local (React 18 + Babel/fallback seguro) para funcionar 100% offline/local. |

### 3.4 Arquivos Transplantados de `E2B Fragments` (`3b11c7f`) → `mako/studio_web/src/fragments/`

| Arquivo Original (`_upstream_sources/e2b-fragments/`) | Destino em `mako/studio_web/src/fragments/` | Adaptação Aplicada |
| :--- | :--- | :--- |
| `lib/templates.ts` | `src/fragments/lib/templates.ts` | Preservados todos os templates reais (`code-interpreter-v1`, `nextjs-developer`, `vue-developer`, `streamlit-developer`, `gradio-developer`) + templates locais `axia-local` e `html-sandbox`; adaptado `process.env.NODE_ENV` para Vite. |
| `lib/types.ts` | `src/fragments/lib/types.ts` | Preservados `ExecutionResult`, `ExecutionResultWeb`, `ExecutionResultInterpreter` com suporte adicional a `srcDoc` local e `mode: 'e2b' | 'local'`. |
| `lib/schema.ts` | `src/fragments/lib/schema.ts` | Preservado `fragmentSchema` (Zod) + parser de fragmentos `<fragment>` / JSON / blocos executáveis gerados pelo Mako. |
| `components/preview.tsx` | `src/fragments/components/Preview.tsx` | Preservado painel `Preview` com abas `Code` / `Preview`, seletor de template, botão **Executar**, status de sandbox (`E2B` vs `Mako Local`) e logs. |
| `components/fragment-code.tsx` | `src/fragments/components/FragmentCode.tsx` | Preservado multi-arquivo com seletor de abas de arquivo, copiar e download. |
| `components/fragment-web.tsx` | `src/fragments/components/FragmentWeb.tsx` | Preservado iframe com `RotateCw` reload, barra de URL e copiar URL, suportando tanto `result.url` (E2B remoto) quanto `result.srcDoc` (preview local seguro). |
| `components/fragment-interpreter.tsx` | `src/fragments/components/FragmentInterpreter.tsx` | Preservado `LogsOutput` (`stdout`/`stderr`), alerta de `runtimeError` (traceback) e visualização de imagens base64 (`cellResults`), substituindo `next/image` por `<img>` nativo. |
| `components/fragment-preview.tsx` | `src/fragments/components/FragmentPreview.tsx` | Preservado roteamento `code-interpreter-v1` → `FragmentInterpreter` vs templates web → `FragmentWeb`. |
| `components/code-view.tsx`, `components/code-theme.css` | `src/fragments/components/CodeView.tsx`, `src/fragments/components/code-theme.css` | Preservado highlight PrismJS (JS/JSX/TS/TSX/Python/HTML/CSS) reestilizado para a paleta Mako `#111214` / `#7B88FF`. |

---

## 4. Camada Adaptadora Real do Mako (`src/services/makoAdapter/`)

| Módulo | Endpoints Reais do Mako Conectados |
| :--- | :--- |
| `src/services/makoAdapter/client.ts` | Wrapper tipado HTTP/JSON + SSE streaming com `AbortController`, headers e tratamento de erro sem mocks. |
| `src/services/makoAdapter/chat.ts` | `POST /api/chat/stream` (SSE `stage`, `delta`, `sources`, `artifact`, `done`) e `POST /api/chat/cancel`. |
| `src/services/makoAdapter/workspace.ts` | `GET /api/status`, `GET/PATCH /api/settings`, `GET /api/modules`, `POST /api/cerebro/ativar`, `POST /api/depth`, `POST /api/save_memory`, `GET /api/state`, `POST /api/sleep`, `POST /api/wake`, `GET /api/conversations`, `POST /api/new_session`, `POST /api/session`, `POST /api/session/{rename,pin,delete}`, `GET/POST /api/chrome/{status,connect,pause,shortcut}`, `GET /api/research/status`, `POST /api/lab/start`, `GET/POST /api/knowledge/{dossiers,playbooks,query}`, `GET /api/update/check`, `POST /api/update/apply`, `POST /api/privacy/{export,clear}`. |
| `src/services/makoAdapter/fragments.ts` | `POST /api/fragments/execute` (implementado em `axia_lang/stdlib/fragments_sandbox.py`: usa **E2B SDK** quando `E2B_API_KEY` está configurado, ou executa no **sandbox local do Mako** para Python/Axia/Web HTML/React com `stdout`/`stderr`/`srcDoc`). |

---

## 5. Resolução de Conflitos de Dependências

- **React 18.2 / 18.3:** unificado em `react@^18.3.1` + `react-dom@^18.3.1` (100% compatível com Open-claude, LibreChat, Open Artifacts e E2B Fragments).
- **Tailwind CSS:** unificado no Tailwind v4 (`@tailwindcss/postcss@^4.1.17`) já usado no `Open-claude` e `LibreChat`, com variáveis CSS do Design System Mako mapeadas para as classes utilitárias usadas por `Open Artifacts` e `E2B Fragments`.
- **Ícones:** `lucide-react@^0.460.0` (superset compatível com todos os 4 repositórios).
- **Syntax Highlighting:** `prismjs` (E2B Fragments + Open-claude) + `react-syntax-highlighter` (Open Artifacts + Open-claude) + `mermaid` (LibreChat + Artifacts).
- **Next.js → Vite:** removidas diretivas de servidor Next (`next/image`, `process.env.NEXT_PUBLIC_*`) substituindo por primitivas React/Vite padrão sem alterar a lógica dos componentes originais.

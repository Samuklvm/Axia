<div align="center">

<p align="center">
  <a href="../README.md"><img src="https://img.shields.io/badge/%E2%86%90%20Voltar%20ao%20README-141413?style=for-the-badge" alt="Voltar ao README"></a>
  <a href="AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/Ver%20Novidades%20da%20Axia%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Novidades da Axia"></a>
</p>

# 🌊 Mako Studio — A IA Mako & `Omni-Evolution G3.5`

**Tudo o que há de novo no Mako Studio: 29/29 achados da auditoria UI zerados, 10 domínios cognitivos `.axed75` + `EEVEE`, Zero-Zig em runtime, Chrome Companion, GameSense e autonomia local-first.**

</div>

---

## 🚀 Novidades Recentes do Mako Studio

| Release | Marco | Evidência Científica | Notas |
| :---: | :--- | :--- | :--- |
| **`v0.7.5`** | **Auditoria UI/Backend 29/29 Zerada + Empacotamento Zero-Zig + `Mako Omni-Evolution G3.5` (`EXP-078..081`):** todas as 14 DLLs nativas pré-compiladas e estampadas (`native_dll_manifest.json`, sem exigir `ziglang` em runtime); bloqueio definitivo de shell-injection por fallback (`A01`); Modo Anônimo real com `0` gravações em disco (`C04`); auto-seed de `proj_axia` + Orchestrator multi-projeto (`C02`); slider RAM UMA calibrado até `1536 MiB` (`A03`); feedback 👍 funcional, modais de confirmação, mover para projeto, exportação `.md`/`.html` e responsividade completa (`390×844` / `768×1024`); aba **Ciência** conectada ao [`omni_orchestrator_g35.py`](../mako_lab/omni_orchestrator_g35.py) (`/api/lab/omni`) com **10 cartuchos `.axed75`**, roteador Top-4 `0-MUL` e portão `EEVEE`. | Headless Chromium CDP (`has_ziglang=false`): **`0` `pageerror`**, **`0` HTTP 500**, `13/13` seções OK · [`EXP-078..081`](../experimentos/EXP-081-g35-omni-integration-eevee/resultados/run_01/resultado_exp081_run_01.json): **4/4 PASS** · **`446 passed / 0 failed`** em 111 arquivos | [`RELEASE_NOTES_v0.7.5.md`](RELEASE_NOTES_v0.7.5.md) |
| **`v0.7.4`** | **Atualização Automática em 1 Clique na Interface & Migração 100% Mako:** verificação silenciosa no boot, badge **Atualização disponível** no rodapé, modal multilíngue de novidades e botão **Atualizar agora (1 clique)** (`SHA-256`, instalação silenciosa sem CMD piscando e reinício automático); 100% das pastas, arquivos, módulos, testes e identificadores unificados sob `mako/`; `Mako obl 1.0` respondendo desde a 1ª mensagem. | `axia check` `0` erros · `node --check` `0` erros · `test_v040_update_screen.py` + `test_v073_mako_obl_unlimited_study.py` PASS | [`RELEASE_NOTES_v0.7.4.md`](RELEASE_NOTES_v0.7.4.md) |
| **`v0.7.3`** | **Paridade Completa Claude.ai + `Mako obl 1.0` + Sem Limite de Tokens + Modo Estudo Reforçado:** tela **Agendados**, **Sua biblioteca** (4 abas), **Projetos** ordenáveis com `•••`, paleta `Ctrl+K`, **Esforço** com `Recomendado`, modo anônimo `Ctrl+Shift+I`, busca em **Configurações**, **Horário de silêncio** e modelo **`Mako obl 1.0`** automático com saída/raciocínio/arquivos sem limites artificiais. | `test_forge_fast_zero_loss.py` (`min_logit_cos = 1.00000000`) · `test_v073_mako_obl_unlimited_study.py` PASS | [`RELEASE_NOTES_v0.7.3.md`](RELEASE_NOTES_v0.7.3.md) |
| **`v0.7.2`** | **Interface & Mecânicas estilo Claude Desktop + CRUD de Projetos & Zero CMD Piscando:** barra lateral `#191919`/`#1F1F1F`/`#303030`, alternador `Chat \| Código`, hover suave, `•••` e clique direito com atalhos `P`/`R`/`A`/`⌫`/`Ctrl+B`, Markdown completo, CRUD completo de projetos/threads e `CREATE_NO_WINDOW` global. | `axia check` `0` erros · CRUD Projetos & Threads validados | [`RELEASE_NOTES_v0.7.2.md`](RELEASE_NOTES_v0.7.2.md) |
| **`v0.7.1`** | **Mako Lab Cronometrado + Amplificador Criativo Pragmático + `Self-Upgrade` Governado:** missões em 4 fases com micro-experimentos reais, diário JSONL e anti-zumbi; expansão de prompts com Portão Anti-Slop; evolução em `git worktree` isolado com Portão Duplo (Código + Olhos visual) e rollback `ChronoBoot` BLAKE3. | [`EXP-039`](../experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md): **3/3 PASS** · `3/3` slop rejeitado · `0` JS/HTTP erros | [`RELEASE_NOTES_v0.7.1.md`](RELEASE_NOTES_v0.7.1.md) |
| **`v0.7.0`** | **Mako Browser Study + Extensão Chrome Companion & HUD + `GameSense` + Memória Procedimental:** 3 modos de navegador, extensão Manifest V3 anti-travamento com pausa em 1 clique, governador 3 marchas (`Turbo` / `Moderado` / `Modo Jogo < 350 MiB`), Dossiês + Playbooks em `Verbatim-Δ`/`DBSP` e `@excelencia v2`. | [`EXP-038`](../experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md): **3/3 PASS** · WS **`< 1 ms`** · RSS Jogo **`~42 MiB`** · `5/5` injeções bloqueadas | [`RELEASE_NOTES_v0.7.0.md`](RELEASE_NOTES_v0.7.0.md) |
| **`v0.5.0`–`v0.6.4`** | **Portal DBSP 100% `.ax`, Cofre DPAPI & `RepoEngineer`:** WebView2 sem Electron/Node, Orquestrador de Threads, Mako Duet, `@excelencia` WCAG 2.1 AA, `Segredo<T>` DPAPI (`0/10` vazamentos) e `ChronoBoot`. | [`EXP-034`](../experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md): **12/12** ataques bloqueados | [`RELEASE_NOTES_v0.6.4.md`](RELEASE_NOTES_v0.6.4.md) |

---

## 🌐 Como Usar a Mako no Seu Google Chrome (Com Seus Logins, Sem Travar)

A extensão **`Mako Research HUD & Chrome Companion`** ([`axia_research/hud_extension/`](../axia_research/hud_extension/)) foi desenhada para **nunca congelar abas nem SPAs pesadas**:
- `all_frames: false` (nunca injeta peso em iframes de anúncios/trackers);
- Timeout rígido (`<= 4 s`) por comando (`list_tabs`, `open_tab`, `navigate`, `read_page`, `click`, `type`, `scroll`);
- Corte seguro de texto (`<= 48 KiB`) + quarentena `TaintGuard` (`untrusted @ io.web`) no backend;
- Botão **`Pausar Mako`** no popup da extensão trava qualquer ação instantaneamente em 1 clique.

### Conexão em 1 Clique Direto no Mako Studio (Recomendado)
1. **Botão 1-Clique em `Configurações → Integrações` → `Conectar ao meu Chrome (1 clique)`:**
   - Sobe automaticamente o servidor WebSocket local (`127.0.0.1`), sincroniza `hud_config.json` e abre o Google Chrome com a extensão **`Mako Chrome Companion & HUD`** já carregada (`--load-extension`, `--disable-gpu`, `--remote-debugging-port=9222` e perfil persistente) — **zero passos manuais em `chrome://extensions`**.
   - Inclui botões de 1 clique para **Criar atalho `Mako Chrome` na Área de Trabalho** e **Pausar/Retomar Mako no Chrome**.
2. **Extensão manual no seu Chrome já aberto (opcional):** carregue [`axia_research/hud_extension/`](../axia_research/hud_extension/) em `chrome://extensions`.
3. **Modo Isolado (`isolated`):** usado por padrão em pesquisas limpas, testes automatizados e `EXP-038` (`0` cookies pessoais, `--disable-gpu`, `MAX_TABS = 2`).

```powershell
# Abrir Mako Studio v0.7.5
mako app

# Ver comando/atalho pronto para o seu Google Chrome
mako chrome-info
```

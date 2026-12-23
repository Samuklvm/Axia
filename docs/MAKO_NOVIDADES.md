<div align="center">

<p align="center">
  <a href="../README.md"><img src="https://img.shields.io/badge/%E2%86%90%20Voltar%20ao%20README-141413?style=for-the-badge" alt="Voltar ao README"></a>
  <a href="AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/Ver%20Novidades%20da%20Axia%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Novidades da Axia"></a>
</p>

# 🌊 Mako Studio — A IA Mako Studio

**Tudo o que há de novo na IA Mako: navegação visível no seu Chrome, extensão anti-travamento, GameSense, Memória Procedimental e autonomia local-first.**

</div>

---

## 🚀 Novidades Recentes do Mako Studio

| Release | Marco | Evidência Científica | Notas |
| :---: | :--- | :--- | :--- |
| **`v0.7.4`** | **Atualização Automática em 1 Clique na Interface & Migração 100% Mako:** verificação silenciosa no boot, badge **Atualização disponível** no rodapé, modal multilíngue de novidades e card em *Configurações → Geral* com botão **Atualizar agora (1 clique)** (download oficial, `SHA-256`, instalação silenciosa sem CMD piscando e reinício automático); 100% das pastas, arquivos, módulos, testes e identificadores unificados sob `mako/` (preservando `Axia` como linguagem e `EXP-001..036/resultados/`). | `axia check` `0` erros · `node --check` `0` erros · `0` pastas/arquivos `aria` restantes · `test_v040_update_screen.py` + `test_v073_mako_obl_unlimited_study.py` PASS | [`RELEASE_NOTES_v0.7.4.md`](RELEASE_NOTES_v0.7.4.md) |
| **`v0.7.3`** | **Paridade Completa Claude.ai + `Mako obl 1.0` + Sem Limite de Tokens + Modo Estudo Reforçado + Forja C99 AVX2 (`~18–20×`):** tela **Agendados** (2×2 templates), **Sua biblioteca** (4 abas + tiles *"Crie algo novo"*), **Projetos** ordenáveis com `•••`, paleta `Ctrl+K` (`672px`, 6 filtros), **Projeto ⌄** pesquisável, **Esforço** com `Recomendado`, modo anônimo `Ctrl+Shift+I`, busca em **Configurações**, prévia `Mako Dark` e **Horário de silêncio**; modelo **`Mako obl 1.0`** automático no seletor com saída/raciocínio/arquivos **sem limite de tokens**; Modo Estudo com verificação cruzada de fontes, relatórios `report.md` integrais e artefatos ilimitados BLAKE3. | `axia check` `0` erros · `node --check` `0` erros · `test_forge_fast_zero_loss.py` (`min_logit_cos = 1.00000000`) · `test_v073_mako_obl_unlimited_study.py` PASS | [`RELEASE_NOTES_v0.7.3.md`](RELEASE_NOTES_v0.7.3.md) |
| **`v0.7.2`** | **Interface & Mecânicas estilo Claude Desktop + CRUD de Projetos & Zero CMD Piscando:** barra lateral `#191919`/`#1F1F1F`/`#303030` com alternador `Chat \| Código`, hover com fade suave de `22px`, botão `•••` e clique direito em `Fixados`, `Projeto` e `Recentes` (com atalhos `P`/`R`/`A`/`⌫` e `Ctrl+B`), compositor limpo com Modelo+Esforço combinados, Markdown completo (tabelas, citações e `Copiar` em blocos de código), CRUD completo de projetos e threads, `CREATE_NO_WINDOW` global e endurecimento térmico OpenBLAS na forja local. | `axia check` `0` erros · `node --check` `0` erros · CRUD Projetos & Threads validados | [`RELEASE_NOTES_v0.7.2.md`](RELEASE_NOTES_v0.7.2.md) |
| **`v0.7.1`** | **Mako Lab Cronometrado + Amplificador Criativo Pragmático + `Self-Upgrade` Governado:** missões com prazo exato em 4 fases (`0–35 / 35–75 / 75–90 / 90–100%`) com micro-experimentos reais em sandbox, diário JSONL e proteção anti-zumbi; expansão de prompts de 1 linha com Portão Anti-Slop; evolução autônoma em `git worktree` isolado com Portão Duplo (Código + Olhos visual real com auto-correção e screenshots) e rollback `ChronoBoot` BLAKE3. | [`EXP-039`](../experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md): **3/3 PASS** · 4/4 fases + anti-zumbi · `3/3` slop rejeitado · `0` JS/HTTP erros + rollback OK | [`RELEASE_NOTES_v0.7.1.md`](RELEASE_NOTES_v0.7.1.md) |
| **`v0.7.0`** | **Mako Browser Study + Extensão Chrome Companion & HUD + `GameSense` + Memória Procedimental:** 3 modos de navegador (conectar direto ao seu Chrome real com seus logins, perfil persistente Chrome ou modo isolado), extensão Manifest V3 anti-travamento com pausa em 1 clique, governador 3 marchas (`Turbo` / `Moderado` / `Modo Jogo < 350 MiB`), Dossiês + Playbooks em `Verbatim-Δ`/`DBSP` e regras dinâmicas `@excelencia v2`. | [`EXP-038`](../experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md): **3/3 PASS** · WS **`< 1 ms`** · RSS Jogo **`~42 MiB`** · `5/5` injeções bloqueadas | [`RELEASE_NOTES_v0.7.0.md`](RELEASE_NOTES_v0.7.0.md) |
| **`v0.6.4`** | **Cofre DPAPI + `RepoEngineer` + Radar Proativo:** `Segredo<T>` vinculado ao usuário Windows (`0/10` vazamentos), engenharia Manual/Automática com `Unico<MandatoUsuario>` + `ChronoBoot` (`voltar_tempo`). | [`EXP-034`](../experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md): **12/12** ataques bloqueados | [`RELEASE_NOTES_v0.6.4.md`](RELEASE_NOTES_v0.6.4.md) |
| **`v0.5.0`–`v0.6.0`** | **Interface Editorial 100% `.ax`:** Portal DBSP sem Electron/Node, Orquestrador de Threads, Mako Duet, `@excelencia` WCAG 2.1 AA e streaming SSE. | Suíte E2E `Portal DBSP` + `@excelencia` | [`RELEASE_NOTES_v0.6.0-alpha.md`](RELEASE_NOTES_v0.6.0-alpha.md) |

---

## 🌐 Como Usar a Mako no Seu Google Chrome (Com Seus Logins, Sem Travar)

A extensão **`Mako Research HUD & Chrome Companion`** ([`axia_research/hud_extension/`](../axia_research/hud_extension/)) foi desenhada para **nunca congelar abas nem SPAs pesadas**:
- `all_frames: false` (nunca injeta peso em iframes de anúncios/trackers);
- Timeout rígido (`<= 4 s`) por comando (`list_tabs`, `open_tab`, `navigate`, `read_page`, `click`, `type`, `scroll`);
- Corte seguro de texto (`<= 48 KiB`) + quarentena `TaintGuard` (`untrusted @ io.web`) no backend;
- Botão **`Pausar Mako`** no popup da extensão trava qualquer ação instantaneamente em 1 clique.

### Conexão em 1 Clique Direto no Mako Studio (Recomendado)
1. **Botão 1-Clique em `Configurações → Integrações` → `Conectar ao meu Chrome (1 clique)`:**
   - Sobe automaticamente o servidor WebSocket local (`127.0.0.1`), sincroniza `hud_config.json` e abre o Google Chrome com a extensão **`Mako Chrome Companion & HUD`** já carregada automaticamente (`--load-extension`, `--disable-gpu`, `--remote-debugging-port=9222` e perfil persistente para seus logins ficarem salvos) — **zero passos manuais em `chrome://extensions`**.
   - Também oferece botões de 1 clique para **Criar atalho `Mako Chrome` na Área de Trabalho** e **Pausar/Retomar Mako no Chrome**.
2. **Extensão manual no seu Chrome já aberto (opcional):**
   - Caso prefira injetar no perfil pessoal já aberto, carregue [`axia_research/hud_extension/`](../axia_research/hud_extension/) em `chrome://extensions`.
3. **Modo Isolado (`isolated`):**
   - Usado por padrão em pesquisas limpas, testes automatizados e `EXP-038` (`0` cookies pessoais, `--disable-gpu`, `MAX_TABS = 2`).

```powershell
# Abrir Mako Studio
mako app

# Ver comando/atalho pronto para o seu Google Chrome
mako chrome-info
```

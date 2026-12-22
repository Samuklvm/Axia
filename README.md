<div align="center">

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-ATIVO-D97757?style=for-the-badge&labelColor=141413" alt="Português (Brasil)"></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413" alt="English"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/%E4%B8%AD%E6%96%87%20(%E7%AE%80%E4%BD%93)-%E5%88%87%E6%8D%A2-262624?style=for-the-badge&labelColor=141413" alt="中文 (简体)"></a>
  <a href="README.ja.md"><img src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-%E5%88%87%E3%82%8A%E6%9B%BF%E3%81%88-262624?style=for-the-badge&labelColor=141413" alt="日本語"></a>
</p>

<br/>

# Axia `.ax` · Mako Studio

**Linguagem de computação cognitiva 0-MUL com proveniência formal e UI declarativa — e o Mako Studio (ex-Aria Studio), ecossistema desktop autônomo local-first escrito 100% em Axia.**

<p align="center">
  <a href="docs/RELEASE_NOTES_v0.7.1.md"><img src="https://img.shields.io/badge/Release-v0.7.1-D97757?style=flat-square&labelColor=141413" alt="Release v0.7.1"></a>
  <a href="experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--039-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-039 3/3 PASS"></a>
  <a href="experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--038-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-038 3/3 PASS"></a>
  <a href="experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md"><img src="https://img.shields.io/badge/EXP--037-3%2F3%20PASS-22c55e?style=flat-square&labelColor=141413" alt="EXP-037 3/3 PASS"></a>
  <img src="https://img.shields.io/badge/Kernels-0--MUL%20%C2%B7%200--DIV-6CB8C6?style=flat-square&labelColor=141413" alt="0-MUL 0-DIV">
</p>

<p align="center">
  <a href="docs/AXIA_NOVIDADES.md"><img src="https://img.shields.io/badge/%E2%9A%A1%20Novidades%20da%20Axia-Linguagem%20%26%20Motor%20%E2%86%92-6CB8C6?style=for-the-badge&labelColor=141413" alt="Novidades da Axia"></a>
  &nbsp;
  <a href="docs/MAKO_NOVIDADES.md"><img src="https://img.shields.io/badge/%F0%9F%8C%8A%20Novidades%20do%20Mako-Mako%20Studio%20%26%20Chrome%20%E2%86%92-D97757?style=for-the-badge&labelColor=141413" alt="Novidades do Mako"></a>
</p>

[Visão Geral](#-o-ecossistema) · [Novidades v0.7.0](#-destaque--v070-mako-browser-study-hud-editorial--gamesense) · [Arquitetura](#-arquitetura) · [Quickstart](#-quickstart) · [Placar Científico](#-placar-científico-auditado) · [Mapa do Repo](#-mapa-do-repositório)

</div>

---

## ✦ O Ecossistema

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>⚡ Linguagem Axia (<code>.ax</code> · Cálculo ΔΦ)</h3>
      <p>Construída de primeiros princípios para segurança verificável e eficiência extrema em silício doméstico:</p>
      <ul>
        <li><b>Aritmética 0-MUL / 0-DIV:</b> kernels C/AVX2 e WGSL (Vega 7) auditados no assembly sem multiplicação na inferência.</li>
        <li><b>Proveniência na tipagem:</b> fluxo <code>[untrusted] @ io.web</code> bloqueado em tempo de compilação antes de tocar estado <code>[trusted]</code> ou DOM (anti-XSS).</li>
        <li><b>Capacidades lineares:</b> mutações exigem <code>ProvaPortao</code> de uso único e <code>Segredo&lt;T&gt;</code> protegido via Windows DPAPI.</li>
        <li><b>Portal DBSP:</b> UI declarativa compilada em HTML+CSS+JS limpos com atualização incremental (<code>Δ == 0</code> não re-renderiza).</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🖥️ Mako Studio (100% em <code>.ax</code>)</h3>
      <p>O ecossistema desktop da IA <b>Mako</b> escrito em Axia, rodando sobre WebView2 sem Electron nem Node:</p>
      <ul>
        <li><b>Mako Browser Study + HUD:</b> navegador visível 100% isolado (<code>--disable-gpu</code>, <code>MAX_TABS=2</code>, zero foco roubado) com overlay editorial via WebSocket local.</li>
        <li><b>GameSense 3 Marchas:</b> alterna sozinho entre <code>Turbo</code>, <code>Moderado</code> e <code>Modo Jogo (&lt; 350 MiB)</code> com pausa cooperativa e retomada em 30 s.</li>
        <li><b>Motor Híbrido Local:</b> alterna entre <code>kimi_k31_axpkg65</code> (Split 72 GiB), <code>axia_mx4_0mul</code> e <code>llama_gguf</code> (<code>≤ 200 MiB</code> RSS).</li>
        <li><b>Memória Procedimental + <code>@excelencia v2</code>:</b> Dossiês e Playbooks em <code>Verbatim-Δ</code>/<code>DBSP</code> que evoluem as regras estáticas automaticamente.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🚀 Destaque — v0.7.1: Mako Lab Cronometrado, Criatividade Pragmática & Self-Upgrade (`EXP-039`)

> **Notas completas em 4 idiomas:** [`docs/RELEASE_NOTES_v0.7.1.md`](docs/RELEASE_NOTES_v0.7.1.md) · **Auditoria científica:** [`EXP-039 run_01`](experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md)

| Pilar | Implementação v0.7.1 | Evidência Auditada (`EXP-039`) |
| :--- | :--- | :--- |
| **Mako Lab Cronometrado** | [`TimedMissionRunner`](axia_research/mission_runner.py): 4 fases (`0–35 / 35–75 / 75–90 / 90–100%`), micro-experimentos reais em sandbox, diário JSONL, checkpoint `90%` (`+1h/+3h/+6h/Encerrar`) e proteção anti-zumbi | `23h` parseado · `4/4` fases · PASS + FAIL honestos · anti-zumbi + DBSP OK |
| **Amplificador Criativo** | [`IntentAmplifier`](mako/core/intent_amplifier.py): expansão em 4 etapas consultando Playbooks + Portão de Utilidade e Elegância (Uso Real + Atrito Zero + Anti-Slop + Viabilidade UMA) | `2/2` ideias pragmáticas aprovadas · `3/3` gimmicks/slop rejeitados |
| **Self-Upgrade Governado** | [`SelfUpgradeOrchestrator`](mako/core/self_upgrade.py): `git worktree` isolado, Portão Duplo (Código + Olhos visual real com screenshot e auto-correção), `preview_pr` / `direct_release` sob mandato e rollback `ChronoBoot` | `0` erros JS · `0` HTTP 404 · auto-correção visual + rollback `digest_confere=True` |

---

## 🌐 Base v0.7.0 — Mako Browser Study, Chrome Companion HUD & GameSense (`EXP-038`)

> **Notas completas em 4 idiomas:** [`docs/RELEASE_NOTES_v0.7.0.md`](docs/RELEASE_NOTES_v0.7.0.md) · **Auditoria científica:** [`EXP-038 run_01`](experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md)

| Pilar | Implementação v0.7.0 | Evidência Auditada (`EXP-038`) |
| :--- | :--- | :--- |
| **Browser Visível Isolado** | [`AriaBrowserAgent`](axia_research/browser_agent.py) sobre CDP: perfil dedicado `browser_profile_aria`, `--disable-gpu`, `SW_SHOWNOACTIVATE`, zero `bring_to_front`, `MAX_TABS = 2`, quarentena `TaintGuard` e inspeção *Clean-Room* de UI | `max_observed_tabs = 2` · `0` cookies pessoais · `5/5` injeções bloqueadas · `source_code_copied = False` |
| **Mako Research HUD** | [`hud_extension/`](axia_research/hud_extension/) (Manifest V3) + [`HudWebSocketServer`](axia_research/hud_ws_server.py) em `127.0.0.1` com paleta editorial `#141413` / `#F5F2EB` / `#D97757` | Latência WS máx **`< 1 ms`** (`< 250 ms`) · `hud.css` 100% aprovado no `@excelencia` |
| **Governador `GameSense`** | [`GameSenseGovernor`](axia_engine/gamesense_governor.py): `Turbo` (`>10 min` ocioso, `4T`, `<=70%` RAM) · `Moderado` (`2-3T`, `<=55%` RAM) · `Modo Jogo` (`1-2T`, `IDLE`, `<350 MiB`, pausa cooperativa + cooldown `30 s`) | RSS Modo Jogo **`~42 MiB`** (`< 350 MiB`) · pausa cooperativa + retomada pós-cooldown validados |
| **Dossiês, Playbooks &amp; `@excelencia v2`** | [`KnowledgeStore`](axia_research/knowledge_store.py) + [`excelencia_audit.py`](axia_engine/excelencia_audit.py): `dossiers/` e `playbooks/` indexados em `Verbatim-Δ` + `DBSP` BLAKE3 com novas regras verificáveis | Cadeia DBSP BLAKE3 íntegra · regra aprendida bloqueia slop e aprova UI limpa |

---

## 🧭 Arquitetura

```mermaid
flowchart LR
    subgraph STUDIO["Mako Studio · 100% Axia (.ax)"]
        UI["aria_studio.ax<br/>Portal DBSP · 2 Temas · SSE"]
        CORE["agente_aria.ax + registro.ax<br/>Threads · Duet · Mesh · Connectors"]
        UI <--> CORE
    end

    subgraph RESEARCH["Mako Browser Study & GameSense (v0.7.0)"]
        BR["Navegador Visível Isolado<br/>--disable-gpu · MAX_TABS=2 · TaintGuard"]
        HUD["Mako Research HUD<br/>WS 127.0.0.1 &lt; 250 ms"]
        GS["GameSense Governor<br/>Turbo · Moderado · Modo Jogo"]
        KS["KnowledgeStore<br/>Dossiês · Playbooks · DBSP · @excelencia v2"]
        BR <--> HUD
        GS --> HUD
        BR --> KS
    end

    subgraph FORGE["LocalForge Anti-Crash (v0.6.7)"]
        STREAM["seek() + readinto() · 0 mmap<br/>RAMWatchdog ≤ 75% · ≤ 4T"]
        SPLIT[".axpkg-v6.5 Split<br/>Hot NVMe + Cold SATA"]
        STREAM --> SPLIT
    end

    subgraph ENGINE["Motores Híbridos (RSS ≤ 200 MiB)"]
        KIMI["kimi_k31_axpkg65<br/>KDA 6 MiB · GatedDSA 0-MUL"]
        MX4["axia_mx4_0mul<br/>AVX2 + Vega 7 WGSL"]
        GGUF["llama_gguf<br/>Lazy System 2"]
    end

    CORE <--> KS
    CORE <--> GS
    SPLIT --> KIMI
    CORE <--> KIMI
    CORE <--> MX4
    CORE <--> GGUF
```

---

## ⚡ Quickstart

```powershell
# 1. Instalar em modo editável (Python 3.10+; Windows x64 para AVX2 + WebView2)
pip install -e ".[desktop]"

# 2. Abrir o App Desktop Mako Studio (100% .ax; alias legado `aria app` preservado)
mako app

# 3. Planejar ou executar a Forja Anti-Crash Split NVMe+SATA (72 GiB, --ablate off)
python -m axia_lang forge-local-k31 --plan --profile 72gib --storage-mode split
python -m axia_lang forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 --ablate off --max-ram-pct 75 --source-index <model.safetensors.index.json>

# 4. Verificar contratos estáticos .ax e rodar toda a suíte isolada
axia check aria/app/aria_desktop.ax
python scripts/run_all_tests.py
```

---

## 📊 Placar Científico Auditado

> **Honestidade epistêmica:** todos os artefatos brutos (`JSON`/`CSV`/`PNG`) vivem em [`experimentos/`](experimentos/README.md). Resultados parciais ou negativos são publicados com o mesmo rigor dos confirmados.

| Experimento | Release | Escopo | Resultado Auditado | Relatório |
| :--- | :---: | :--- | :--- | :--- |
| **`EXP-039`** | `v0.7.1` | Mako Lab Cronometrado (`4` fases + anti-zumbi), `IntentAmplifier` Anti-Slop, `Self-Upgrade` Worktree + Olhos Visual + `ChronoBoot` | **3/3 PASS** · `3/3` slop rejeitado · `0` JS/HTTP erros · rollback OK | [`conclusao.md`](experimentos/EXP-039-mako-lab-self-upgrade-v071/resultados/run_01/conclusao.md) |
| **`EXP-038`** | `v0.7.0` | Browser Visível Isolado (`<=2` abas, `--disable-gpu`), HUD `< 250 ms`, `GameSense`, `KnowledgeStore` + `@excelencia v2` | **3/3 PASS** · WS **`< 1 ms`** · RSS Jogo **`~42 MiB`** · DBSP BLAKE3 OK | [`conclusao.md`](experimentos/EXP-038-browser-hud-gamesense-v070/resultados/run_01/conclusao.md) |
| **`EXP-037`** | `v0.6.7` | Forja Anti-Crash (`seek/readinto`, RAM Watchdog `75%`, FP16, `≤4T`) + `kimi_k31_axpkg65` | **3/3 PASS** · RSS **`50,86 MiB`** · Tier-0 `cos ≥ 0,9931` · `896` experts | [`conclusao.md`](experimentos/EXP-037-forja-anticrash-kimi-v067/resultados/run_01/conclusao.md) |
| **`EXP-036`** | `v0.6.6` | Endurecimento Total: forja streaming real, `MX4Engine ≤ 200 MiB`, `/api/status < 50 ms`, DBSP, Mesh | **3/3 PASS** · `0` fallback sintético · CIM real | [`conclusao.md`](experimentos/EXP-036-hardening-real-forge-v066/resultados/run_01/conclusao.md) |
| **`EXP-035`** | `v0.6.5` | LocalForge Split `72 GiB`, `MXFP6/T-CSD` 0-MUL AVX2+WGSL, `SC-SLBF-Delta`, Storage Livre | **8/8 PASS** · `0` bits divergentes no resume · `0-MUL` | [`conclusao.md`](experimentos/EXP-035-localforge-k31-split/resultados/run_01/conclusao.md) |
| **`EXP-034`** | `v0.6.4` | Cofre DPAPI + `Segredo<T>` + GitHub/SonarCloud + `RepoEngineer` + Radar Proativo | **12/12** ataques bloqueados · **0/10** vazamentos | [`conclusao.md`](experimentos/EXP-034-connectors-repo-engineer/resultados/run_01/conclusao.md) |
| **`EXP-002..006`** | Base | Portões 1–7 (`Q16.16` 0-MUL AVX2 `41,94M q/s`, `Verbatim-Δ` `100%`, `0,00%` alucinação silenciosa, `1,35 GB` RAM) | **5/7 CONFIRMADOS** · Portões 1–2 em pesquisa | [`experimentos/`](experimentos/README.md) |

---

## 📁 Mapa do Repositório

| Diretório | Responsabilidade |
| :--- | :--- |
| [`axia_research/`](axia_research/) | **Mako Browser Study &amp; Knowledge (v0.7.0):** `browser_agent.py` (CDP isolado), `hud_ws_server.py`, `hud_extension/` (Manifest V3), `knowledge_store.py` (Dossiês + Playbooks DBSP) e `research_api.py`. |
| [`axia_engine/`](axia_engine/) | **Motores &amp; Governança:** `gamesense_governor.py` (3 marchas), `kimi_v65_engine.py`, `MX4Engine`, kernels 0-MUL AVX2/WGSL, `StorageLayout`, `ChronoBoot`, `@excelencia v2`. |
| [`axia_forge/`](axia_forge/) | **LocalForge Anti-Crash:** `StreamingSafetensorsReader` (`seek/readinto`), `SystemRAMWatchdog`, `SC-SLBF-Delta` FP16, `SurgicalTier0` 0-MUL, `Full-NullAblate-CoT`. |
| [`axia_lang/`](axia_lang/) | Compilador `.ax`, verificador estático (`typechecker`, proveniência, capacidades lineares), compilador `Portal DBSP`, runtime e CLI (`axia`). |
| [`aria/`](aria/) | **Mako Studio (100% `.ax`):** [`aria_desktop.ax`](aria/app/aria_desktop.ax), [`aria_studio.ax`](aria/ui/aria_studio.ax), [`agente_aria.ax`](aria/core/agente_aria.ax), Threads, Duet, Mesh, `RepoEngineer`, plugins e testes. |
| [`axia_connectors/`](axia_connectors/) · [`axia_mesh/`](axia_mesh/) · [`axia_native/`](axia_native/) | Cofre Windows DPAPI (`Segredo<T>`), GitHub/SonarCloud, `MLS-Diode`, Self-Hosting DDC (`EXP-030`) e `PolyΔ` Q24.8 (`EXP-031`). |
| [`experimentos/`](experimentos/README.md) · [`docs/`](docs/manifesto.md) · [`scripts/`](scripts/) | Acervo científico (`EXP-001`–`EXP-038`), teoria formal, Release Notes, [`run_all_tests.py`](scripts/run_all_tests.py) e [`check_readme_links.py`](scripts/check_readme_links.py). |

---

## 📜 Histórico de Releases

<details>
<summary><b>v0.6.7 — Forja Anti-Crash + Ponte Híbrida Kimi (<code>EXP-037</code>) · <code>docs/RELEASE_NOTES_v0.6.7.md</code></b></summary>

- `StreamingSafetensorsReader` em `seek()` + `readinto()` (`mmap_used=False`), `SystemRAMWatchdog` global (`<= 75%` RAM), bases FP16 + cap `<= 4` threads, 896 especialistas U8 MXFP4, e motor híbrido `kimi_k31_axpkg65` (`50,86 MiB` RSS em subprocesso). Notas: [`docs/RELEASE_NOTES_v0.6.7.md`](docs/RELEASE_NOTES_v0.6.7.md).

</details>

<details>
<summary><b>v0.6.6 — Operação Endurecimento Total (<code>EXP-036</code>) · <code>docs/RELEASE_NOTES_v0.6.6.md</code></b></summary>

- Forja streaming real `Safetensors`, `MX4Engine` integrado (`<= 200 MiB`), `/api/status < 50 ms`, DBSP persistente, `ChronoBoot` real, CIM NVMe/SATA real, Mesh rate-limit. `forge-local-k31` compatível com `--layers 19-23` e `--storage-mode split`. Notas: [`docs/RELEASE_NOTES_v0.6.6.md`](docs/RELEASE_NOTES_v0.6.6.md).

</details>

<details>
<summary><b>v0.6.5 → v0.4.0-alpha — Marcos Anteriores</b></summary>

- **`v0.6.5`** ([notas](docs/RELEASE_NOTES_v0.6.5.md)): LocalForge Split 72 GiB, `MXFP6/T-CSD` 0-MUL, Storage Livre (`EXP-035` 8/8).
- **`v0.6.4`** ([notas](docs/RELEASE_NOTES_v0.6.4.md)): DPAPI Vault, GitHub/SonarCloud, `RepoEngineer`, Radar Proativo (`EXP-034`).
- **`v0.6.3`** ([notas](docs/RELEASE_NOTES_v0.6.3.md)): `G_rms`, `DFlash2` (`EXP-032`), `Axia-Mesh` MLS-Diode (`EXP-033`).
- **`v0.6.2`** ([notas](docs/RELEASE_NOTES_v0.6.2.md)), **`v0.6.1`** ([notas](docs/RELEASE_NOTES_v0.6.1.md)), **`v0.6.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.6.0-alpha.md)), **`v0.5.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.5.0-alpha.md)), **`v0.4.1-alpha`** ([notas](docs/RELEASE_NOTES_v0.4.1-alpha.md)), **`v0.4.0-alpha`** ([notas](docs/RELEASE_NOTES_v0.4.0-alpha.md)).

</details>

<p align="center">
  <sub>Axia · Mako Studio · Cálculo ΔΦ — 0-MUL, proveniência formal, engenharia local-first e ciência reproduzível.</sub>
</p>

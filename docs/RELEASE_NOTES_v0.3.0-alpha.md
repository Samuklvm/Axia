# Axia v0.3.0-alpha — Aria Studio nível plataforma + fix `rcWork` + Axia Gen-3 AVX2 0-MUL

Release maior da **Axia (`.ax`, Cálculo ΔΦ)** e da **Aria Studio**. A Aria deixa de ser um chat experimental e passa a operar como plataforma completa de trabalho (streaming SSE com Stop real, edições/regeneração, gestão de sessões, anexos, Artifacts `.ax`, paleta Ctrl+K e UI editorial refinada); a janela frameless passa a maximizar respeitando a barra de tarefas (`rcWork`) em qualquer monitor; a arquitetura **Axia Gen-3** é formalizada e suas quatro primitivas `0-MUL` são medidas em silício AVX2 local (`EXP-013`, `EXP-014`, `EXP-015`) e integradas ao `registro.ax` e ao controlador automático dos 6 níveis. Tudo acompanhado por um **instalador Windows único `.exe` para Axia + Aria**.

---

## Destaques

### 1. Aria Studio nível plataforma (`5273eba`)

- **UI editorial refinada (100% `.ax`):** tipografia `Plus Jakarta Sans` / `Instrument Sans` / `Segoe UI Variable Display` para títulos e `Inter` / `Geist` / `Segoe UI Variable Text` para leitura, com `JetBrains Mono` / `Cascadia Code` em código; corpo 15px, `line-height: 1.72`, coluna de leitura `max-width: 760px`; respostas em vidro `rgba(11, 16, 28, 0.72)` + `blur(20px)`, bolha do usuário azul-noite acetinada, chips compactos de fontes (máx. 4 visíveis), rodapé segmentado (`Claro` / `Viva` / `Estático` / `Axia v0.3.0-alpha · .ax`), `2 temas · 77 estados · 55 ações · 1 atmosfera · 484 nós · 66 tokens de design` no portal compilado.
- **Streaming SSE + Stop real:** novo endpoint `POST /api/chat/stream` em `axia_lang/stdlib/portal_server.py` emitindo eventos `stage` (progresso real via `Runtime.get_progress`), `delta` (chunks de palavras), `artifact` (blocos de código ≥ 40 chars), `sources` (dedup ≤ 4) e `done`. No cliente, `AbortController`/`window.__ariaAbort`/`window.__stopStreaming()`, botão `■ Parar` e tecla `Esc` interrompem a renderização incremental sem congelar a interface.
- **Ações por mensagem:** copiar, **editar & reenviar** (`/api/edit_resend`), **regenerar** (`/api/regenerate`), **salvar memória trusted** com diff e chave (`/api/save_memory`, `nota.*`), **desfazer** (`/api/undo_last`), abrir bloco de código como **Artifact**.
- **Sessões completas:** sidebar agrupada em **Hoje / Ontem / Anteriores**, busca, fixar no topo, renomear, exportar `.md`/`.json` e excluir (`/api/session/rename|pin|export|delete`), com persistência JSONL preservada (`.aria/desktop/sessoes/`).
- **Anexos:** botão `+`, drag-and-drop e chips removíveis (`/api/attach`, `/api/attach/remove`) para `.ax`, `.py`, `.c`, `.md`, `.txt`, `.json`, `.csv`, `.pdf` e imagens, com conteúdo textual/Verbatim-Δ injetado no contexto.
- **Artifacts `.ax`:** painel lateral com abas **Código** (syntax highlighting nativo + numeração de linhas), **Preview** em iframe `sandbox` (`srcdoc`) e **Executar** (`/api/artifacts/run-ax` roda de verdade `python -m axia_lang check|run` em arquivo temporário apagado ao final), além de copiar/baixar.
- **Paleta Ctrl+K e atalhos:** `/api/palette` busca conversas, fatos DBSP, módulos, arquivos do repositório e ações; autocomplete de `/` e `@`; `Ctrl+N` (nova conversa), `Ctrl+K` (paleta), `Ctrl+B` (sidebar), `Esc` (fecha overlays/aborta stream).
- **Aria natural sem telemetria na conversa:** `classificar_rota` deixou de devolver `conversa_natural` para sociais (tudo vai ao `auto_wake_system2`), templates e fallback sem RAM/MB/GB/soneca/`System 1/2`/DBSP/TaintGuard; `montar_contexto_nivel` sem telemetria; `limpar_fontes_legadas` + JS `sanitizeLegacySources`/`cleanSourceChips` removem e deduplicam blocos `Fontes web consultadas` de respostas antigas.

### 2. Fix Win32 de maximizar em `rcWork` (`5273eba`)

- **`MonitorFromWindow` + `GetMonitorInfoW` (`rcWork`) + `SetWindowPos`:** a janela maximizada ocupa exatamente a área de trabalho do monitor atual (respeitando a barra de tarefas, inclusive em monitores secundários e com taskbar em qualquer borda), em vez de `1920×1080` em tela cheia.
- **Restauração fiel + DWM:** o rect anterior é salvo e restaurado ao desmaximizar; `DwmSetWindowAttribute(DWMWA_WINDOW_CORNER_PREFERENCE)` alterna cantos arredondados (`DWMWCP_ROUND` restaurada / `DWMWCP_DONOTROUND` maximizada) com fallback silencioso em Windows antigo.
- **Duplo clique na topbar:** `#topbar` chama `window.janela.alternar_maximizar()` via JS (além dos botões `— □ ×` já existentes).
- **Validação:** teste unitário com Win32 mockado (`test_maximizar_win32_respeita_rcwork_e_restaura_e_dwm_corners`) + live WebView2/CDP.

### 3. Teoria formal Gen-3 (`ac69217`)

- **`docs/teoria/08_arquitetura_pos_parametro_gen3_2t_200mib.md`:** formaliza a arquitetura pós-parâmetro `2T` em `200 MiB` fixos (Embrião `44 MiB` + Cache Quente `96 MiB` + Runtime/KV/L2-Morph `60 MiB`), a fatoração de escala `358,10× × 76,09× = 27.248×` → `0,000587 bpw` efetivos, as 4 primitivas Gen-3 `MUL = 0` (`QCM-Morph`, `SFO-J3`, `DEMS-TRS`, `BT-Morse-VCM`), a lei dos 6 níveis nativos de profundidade de pensamento e a matriz Red-Team de critérios de falsificação.
- **Honestidade explícita:** o `27.248×` / `0,000587 bpw` é uma **projeção analítica** ancorada em medidas de síntese offline e paginação local; os experimentos `EXP-013..015` medem as primitivas isoladas em AVX2 local — não um modelo treinado de 2 trilhões de parâmetros.

### 4. Experimentos Gen-3 AVX2 0-MUL e integração na Aria (`a7d1a53`)

Kernels C/AVX2 compilados com `ziglang cc -O3 -march=native`, auditoria do `.s` com **`mul_instructions_total == 0`** (`imul/mul/pmul*/vpmul*/vfmadd* = 0`), artefatos JSON/CSV/PNG em `resultados/run_01/`:

| Exp | Primitiva | Resultado medido (`run_01`) |
| --- | --- | --- |
| [`EXP-013`](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-013-qcm-morph-e-sfo-j3) | **QCM-Morph** (Ammann-Beenker 32 B Q0.32 + EP-Δ Q4.12) + **SFO-J3** (Singer/Fano/Coxeter/Catalan/J3(O)) | posto `128/128`, queda de MSE `100%` em 2 passos, red-team 5/20/40% com SNR `16,9/9,8/7,0 dB` aprovado; Singer `PG(2,32)` (`v=1057`, `k=33`) exato com `A^T A = qI + J` e `45,4 B` (`0,000325 bpw`); Fano 64 B; 240 raízes de Coxeter; 5/5 árvores de Catalan separadas sem posição; identidade de Jordan em `J3(O)` com resíduo inteiro `0` |
| [`EXP-014`](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-014-dems-trs-hopfield-sobol) | **DEMS-TRS** (Hopfield denso 2^Δ + Sobol 256 vias + redutor BCKW) | DEMS `16.384×64b` recall **`100%`** com 10% de ruído; balde `1024×256b` em **`1,62 µs`** (`≤2 µs`); Sobol 3D: `RMSE 0,001925` em `L=256` (`≤0,011`), ganho **`18,43×`** vs PRNG (`6,85×` em `L=32` a `32,07×` em `L=512`); auto-especulação `0%` de erro e speedup **`1,712×`** em `1.000` consultas |
| [`EXP-015`](https://github.com/Samuklvm/Axia/tree/main/experimentos/EXP-015-bt-morse-vcm-e-6-niveis) | **BT-Morse-VCM** (Bruhat-Tits `T2` + Morse de Forman + fibrado `B8` + paginação 256 KiB + 6 níveis) | `200.000` triplas em `Q2^4` com **`0` violações** ultramétricas (latência `0,196 ns/v2`); Morse de Forman em `T²` (`2400` simplexos) → **`4` células críticas** (redução `600×`), Betti `(1,2,1)`, `χ=0`, casamento acíclico; `B8` (128 B, 4 B/aresta) `100/100` ciclos com holonomia `0` e `100%` de detecção das `100` contradições injetadas; paginação real `256 KiB` em 600 leituras: p50 `0,028 ms`, p95 `0,062 ms`, stall `0%` (limiar 1 ms); controlador dos 6 níveis em `1.000` consultas: `0` violações de monotonicidade/segurança (`L0=4, L1=352, L2=376, L3=43, L4=97, L5=128`) |

- **Integração `.ax`:** `aria/core/registro.ax` mantém os 5 slots evolutivos e amplia os contratos com `gen3=qcm_morph_v1` (cortex), `gen3=dems_trs_v1` (memoria), `gen3=bt_morse_vcm_v1;auditor=b8_holonomy_guard` (codec), além de `gen3_catalogo()`, auditor de holonomia `B8` em `.ax` (`b8_mul_ax`/`b8_holonomia_texto`/`auditar_holonomia_b8`) e `verificar_integracao_gen3()`.
- **Controlador automático `Padrão`:** `resolver_nivel_auto` em `aria/core/agente_aria.ax` combina complexidade lexical, escore `Sheaf-⊢`, holonomia `B8` (contradição detectada eleva a `Alto`), cobertura DEMS-TRS e marcadores explícitos para escalar entre os 6 níveis (`Baixo`, `Médio`, `Alto`, `Extremamente Alto`, `Máximo`), exibindo `Gen-3 QCM=128/128 · DEMS=<n>% · B8=<ok|contradicao>` na linha do tempo.
- **Testes:** novos `experimentos/EXP-013..015/src/test_exp*.py` e `aria/tests/test_gen3_integration.py` (registro/B8, `/api/modules`, controlador de 6 níveis com sinais Gen-3).

### 5. Instalador único `.exe` Windows para Axia + Aria

- **Arquivo:** `Axia-Aria-Setup-v0.3.0-alpha.exe` (anexado a esta Release), **~31,3 MiB**, gerado por `scripts/build_installer.ps1` com o **IExpress** nativo do Windows (sem Inno/NSIS/PyInstaller/7z).
- **Conteúdo offline:** Python `3.12.10` embeddable x64 + `numpy`, `psutil`, `requests`, `pywebview 6.2.1` (e dependências) em `Lib/site-packages`, mais `axia_lang`, `aria` (100% `.ax`), docs, READMEs, scripts, os módulos de runtime `EXP-003`/`EXP-005` e `EXP-002c` com DLLs AVX2 pré-compiladas (`axia_q16_v6.dll`, `euc_fp32.dll`) e `model_params_v4.npz` — o app funciona sem Python ou `ziglang` instalados na máquina.
- **Launchers nativos:** `bin/axia.exe` (console, encaminha `python -m axia_lang <args>`) e `bin/aria.exe` (GUI, abre `pythonw -m axia_lang run app\aria\app\aria_desktop.ax --workdir app`), compilados em C com `zig cc` (`-municode`, subsistema Windows para a GUI).
- **Instalação:** por usuário em `%LOCALAPPDATA%\Programs\Axia` (sem admin); cria atalhos `Aria Studio` (Desktop + Menu Iniciar) e `Axia (CLI)`/`Desinstalar Axia` no Menu Iniciar, adiciona `%LOCALAPPDATA%\Programs\Axia\bin` ao `PATH` do usuário e inclui desinstalador (`scripts/uninstall_axia.ps1`).
- **Validação em sandbox:** instalação real via SFX, `axia.exe check aria\app\aria_desktop.ax` OK, `aria.exe` headless servindo `/api/status` e HTML `Axia v0.3.0-alpha`, e execução GUI ao vivo via WebView2/CDP com título `Aria Studio - Axia v0.3.0-alpha`, `window.janela`/`__portalStore`/`btn-parar` presentes, fechamento limpo por `win-close` e zero processos órfãos.
- **SHA-256 do instalador:** `51633b21461aa7a3f12543e9e3d40ae9e881426dd6a51b532f4d953e64ba943d`.

### 6. Versão, documentação e validação

- **Versão `0.3.0-alpha`:** `pyproject.toml`, `axia_lang/__init__.py`, `aria/__init__.py`, `axia_lang/stdlib/sistema.py`, `aria/web_ui.py` (fallback), título da janela (`aria_desktop.ax`) e rodapé da UI (`Axia v0.3.0-alpha · .ax`).
- **4 READMEs (PT/EN/ZH-CN/JA):** seção v0.3.0-alpha, contagens `77 estados · 55 ações`, teoria Gen-3, tabela de codecs em 3 gerações separando silício local de projeção `2T`, instalador único e links para a Release.
- **Documentação:** `docs/RELEASE_NOTES_v0.3.0-alpha.md` (este arquivo), `docs/diario_pesquisa.md` (Sessão #24), `docs/relatorio_auditoria_completa_axia.md` (Seção 15), `docs/teoria/08_arquitetura_pos_parametro_gen3_2t_200mib.md` atualizado com os números medidos.
- **Suíte completa:** `python scripts/run_all_tests.py` → **215 passed, 0 failed, 6 skipped, 0 errors em 43 arquivos** (100% verde offline).
- **Links:** `python scripts/check_readme_links.py` → **4 READMEs, 264 links relativos verificados, 0 quebrados, 0 erros estruturais**.
- **Integridade SHA-256:** 71 arquivos históricos `EXP-001..EXP-012` em `resultados/run_01` intactos (agregado `dda5e523ef00f0306ccd977b5b46d256aaa0d3f17b6643dae8a013de60b1007b`); com os 9 novos artefatos `EXP-013..015` são **80 arquivos** em `resultados/run_01` (agregado `96f3197d4eff6b6c2b7e160c452f710fcbeed11129019ffd0f439782353a45f5`, 0 alterados vs HEAD); **zero `.gguf` rastreado** e zero temporários `.ax_vcm`.

---

## Commits

- `5273eba` — `feat(studio): fix maximizar rcWork, Aria natural sem citar RAM, UI editorial refinada, SSE+Stop, Artifacts .ax e Ctrl+K`
- `ac69217` — `docs(theory): formaliza arquitetura pos-parametro Axia Gen-3 (2T em 200 MiB, 4 primitivas MUL=0 e 6 niveis)`
- `a7d1a53` — `feat(gen3): provas AVX2 0-MUL de QCM-Morph, SFO-J3, DEMS-TRS e BT-Morse-VCM (EXP-013..015) integrados na Aria`
- commit de release — `release: v0.3.0-alpha - Aria Studio nivel plataforma + fix rcWork + Axia Gen-3 AVX2 0-MUL`

## Instalar no Windows

```powershell
# Opção A — instalador único (recomendado): baixe o .exe desta Release e execute
#   Axia-Aria-Setup-v0.3.0-alpha.exe
# Depois abra o atalho "Aria Studio" (Desktop/Menu Iniciar) ou use em um terminal:
axia --help
aria app

# Opção B — a partir do código-fonte
git pull --ff-only
pip install -e ".[desktop]"
aria app
```

## Atualizar

```powershell
git pull --ff-only
pip install -e ".[desktop]"
aria app
```

**Diff completo:** https://github.com/Samuklvm/Axia/compare/v0.2.1-alpha...v0.3.0-alpha

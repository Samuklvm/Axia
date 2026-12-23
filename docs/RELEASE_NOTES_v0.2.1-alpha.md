# Axia v0.2.1-alpha — barra frameless estilo Nexo, ícone Win32, Mako autônoma sem loop e Portal-Atmos v2

Release de correção e polimento da **Axia (`.ax`, Cálculo ΔΦ)** e da **Mako Studio**. Esta versão elimina a barra de janela dupla, aplica o ícone real na barra de tarefas/Alt+Tab, remove o loop de geração do LLM, liga a pesquisa web autônoma por padrão com deduplicação e reescreve o motor de fundo vivo `Portal-Atmos ΔΦ v2` com física MUL=0 estável em LUT Q8.8.

## Destaques

### 1. Janela frameless estilo Nexo + ícone Win32 real (`538fd20`)
- **Windows 11 / taskbar / Alt+Tab:** `SetCurrentProcessExplicitAppUserModelID("Axia.MakoStudio.App")` antes da janela; no evento `shown`, `LoadImageW(..., IMAGE_ICON, ...)` + `SendMessageW(hwnd, WM_SETICON, ICON_SMALL/ICON_BIG, ...)` + `SetClassLongPtrW` (`GCLP_HICON`/`GCLP_HICONSM`) com `mako/assets/mako_icon.ico` (16, 32, 48, 64, 128 e 256 px em PNG 32-bit, cantos transparentes).
- **Janela frameless:** `frameless=True, easy_drag=False` com fallback seguro; bridge nativa `minimizar`, `alternar_maximizar` e `fechar` exposta em `window.pywebview.api` e em `window.janela.*` no template Portal.
- **Barra superior única de 44px:** é a própria barra da janela (`pywebview-drag-region` nas áreas vazias, `no-drag` nos botões): ícone brilhante da Mako + `• Mako Studio` + título curto da sessão ativa + recolher/expandir sidebar à esquerda; à direita, pílula viva clicável (`• Core 120 MB · LLM Dormindo` / `• LLM Ativo · 1,1 GB` com ponto luminoso pulsando quando ativo), atalho `Ctrl K` (foca o composer; `⌘K`/`Ctrl K`), botão do Inspetor Axia e controles nativos `—`, `□`, `×` (hover coral no fechar).
- **Sidebar enxuta em vidro escuro** e **legibilidade editorial:** véu cinematográfico sobre `biome-flowers.jpg` (central `rgba(8, 12, 22, 0.70)`, bordas translúcidas), respostas da Mako em superfícies de vidro `backdrop-filter: blur(16px)`, borda `1px solid rgba(148, 163, 184, 0.14)` e contraste AA/AAA.

### 2. Fim do loop, pesquisa web 100% autônoma e fontes limpas (`39dde9d`)
- **Amostragem anti-loop no `llama-server`:** `repeat_penalty: 1.18`, `repeat_last_n: 128`, `frequency_penalty: 0.25`, `presence_penalty: 0.15`, `temperature: 0.45`, `top_p: 0.90`; `max_tokens` por profundidade: Baixo `220`, Médio `420`, Alto `650`, Extremo/Máximo `950`.
- **Guarda determinístico pós-geração:** detector de n-gramas repetidos consecutivamente ≥ 4× (`"aprender, aprender, aprender..."`) que corta no último período coerente (ou preserva a primeira ocorrência e fecha a frase); roda em `.ax` (`cortar_loop_repeticao`/`limpar_resposta_llm`/`finalizar_chat`) com helper de runtime em `llm_driver`/`sistema`.
- **`Web: Auto` ativo por padrão:** o Decisor Autônomo de Pesquisa Web aciona busca `[untrusted]` para entidades externas, modelos/softwares/jogos/empresas/pessoas, versões recentes, preços, notícias, comparações, dúvidas enciclopédicas e perguntas factuais fora do DBSP/repositório — sem `/comando` e sem a palavra "pesquise". Não pesquisa para cumprimentos (`"oi"`, `"tudo bem?"`), memória local (`"lembra que..."`) ou perguntas exclusivamente sobre o código interno da Axia; o usuário pode desligar para modo 100% offline.
- **Dedup + contexto enxuto:** fontes deduplicadas por URL canônica (esquema/`www.`/fragmento/tracking removidos, query relevante preservada) e título normalizado; no máximo **4 fontes distintas**, com evidência compacta no contexto do LLM limitada a **≤ 1.200 caracteres** (orçamento de linhas ≤ 800 + instrução enxuta). **Nunca** anexa `"Fontes web consultadas"` ou listas cruas no corpo da resposta: as fontes aparecem apenas nos cartões/chips da interface.
- **Bloqueio estrito de código do repositório:** `tema_repositorio` só dispara com termos explícitos do projeto (`axia`, `mako`, `.ax`, `repositório`, `experimento`, `exp-`, `código do projeto`, `seu código`, `dbsp`, `taintguard`, `portal`). Perguntas externas (ex.: Claude Opus 5.5, Nvidia) têm **zero** referências de código no prompt e na resposta.
- **Reasoner plugável (`registro.ax` + aba Módulos):** seletor discreto entre `Compacto (1.5B · ~1,2 GB)` e `Inteligente (3B/4B Q4 · ~2,3–2,8 GB)`; se o `.gguf` 3B/4B existir em `.cache_models/` o perfil é ativado (reinício limpo do runtime, `-t 6`), senão a UI explica e mostra o comando exato de 1 linha para download opcional via `huggingface_hub`; API `GET/POST /api/reasoner` e contrato atualizado em `mako/core/registro.ax`.

### 3. Portal-Atmos ΔΦ v2 — suave, sem flicker/esticamento e < 1% CPU (`65c8934`)
- **Canvas sincronizado:** `ResizeObserver` no container de fundo, `dpr = Math.min(window.devicePixelRatio || 1, 1.5)`, `canvas.width = Math.floor(w * dpr)`, `canvas.height = Math.floor(h * dpr)`, `ctx.setTransform(dpr, 0, 0, dpr, 0, 0)`; `dt = Math.min(now - last, 33)` ms.
- **Física MUL=0 estável:** `SIN_LUT` como `Int16Array(256)` em Q8.8 (`-256..+256`), fase inteira `& 255`, deslocamentos aritméticos `>> 8`; `mul0PhysicsStep` sem operador `*` no corpo; `clearRect` limpo a cada quadro.
- **Efeitos cinematográficos:** **18 vaga-lumes** dourado/ciano com halo radial pré-renderizado em 2 sprites offscreen `32×32` (`drawImage`, zero gradiente por frame); **28 estrelas** discretas cintilando lentamente nos `42%` superiores; micro-paralaxe suavizada por lerp `<= 3px` com `scale(1.02)` na imagem base (sem borda preta nos cantos).
- **Hibernação Δ=0:** `visibilitychange`/`blur` cancelam imediatamente o `requestAnimationFrame` e escondem o canvas (0 quadros, 0% CPU; `hiddenPauses` auditável em `window.__atmos.stats()`), com retomada limpa em `focus`; CSS sem animações rodando em segundo plano; modos Viva/Estático/Pergaminho preservados.

### 4. Versão, documentação e validação
- Versão **`0.2.1-alpha`** em `pyproject.toml`, `axia_lang/__init__.py`, `mako/__init__.py`, `axia_lang/stdlib/sistema.py`; título da janela e rodapé da UI corrigidos para **`Axia v0.2.1-alpha`**.
- 4 READMEs (PT/EN/ZH-CN/JA) atualizados com a release, contagens `48 estados · 38 ações · 1 atmosfera`, novidades v0.2.1 e link para estas notas.
- **Suíte completa:** `python scripts/run_all_tests.py` → **200 passed, 0 failed, 6 skipped, 0 errors em 38 arquivos** (100% verde offline; skips são testes live opcionais documentados).
- **Links:** 4 READMEs, **224 links relativos verificados, 0 quebrados, 0 erros estruturais**.
- **Integridade SHA-256:** 71 arquivos em `experimentos/EXP-*/resultados/run_01/**`, agregado `dda5e523ef00f0306ccd977b5b46d256aaa0d3f17b6643dae8a013de60b1007b`, **0 alterados**; nenhum `.gguf` rastreado.
- **Validação ao vivo WebView2/CDP:** janela frameless com barra única de 44px, `window.pywebview.api` com `minimizar`/`alternar_maximizar`/`fechar`, `WM_GETICON`/ícones de classe não nulos no Win32, canvas `1264×781` sincronizado com CSS/DPR, `18` vaga-lumes/`28` estrelas, `avgFrameMs ≈ 0.08 ms`, paralaxe `2.88 px` com `scale(1.02)`, `blur` pausando com `hiddenPauses` incrementando sem quadros novos (`225 → 225`) e `focus` retomando; fechamento nativo via `win-close` sem processos órfãos.
- **Smoke live LLM:** `llama-server` aceitou o payload com os novos parâmetros anti-loop, `-t 6`, resposta `OK` e encerramento limpo (`0` órfãos).

## Commits

- `538fd20` — `feat(ui+win32): janela frameless com barra superior estilo Nexo, icone real Win32 na taskbar e contraste editorial`
- `39dde9d` — `fix(mako): elimina loop de geracao, ativa pesquisa web 100% autonoma, dedup de fontes e bloqueia vazamento de codigo do repo`
- `65c8934` — `fix(portal-atmos): motor de fundo vivo v2 sem bugs (LUT Q8.8 MUL=0, sprites offscreen, anti-borda e ResizeObserver)`
- commit de release — `release: v0.2.1-alpha - barra frameless estilo Nexo, icone Win32, Mako autonoma sem loop e Portal-Atmos v2`

## Atualizar

```powershell
git pull --ff-only
pip install -e ".[desktop]"
mako app
```

**Diff completo:** https://github.com/Samuklvm/Axia/compare/v0.2.0-alpha...v0.2.1-alpha

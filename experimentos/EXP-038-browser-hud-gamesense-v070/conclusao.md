# EXP-038 (`run_01`) — Mako Browser Study Visível, Overlay HUD & GameSense (`v0.7.0`)

- **Resultado:** `PASS` (**3/3 portões**) em `4.06 s`
- **G1 (Browser Visível Isolado):** `max_observed_tabs = 2 <= 2`, `--disable-gpu = True`, `personal_profile_touched = False`, `bring_to_front = 0`, `TaintGuard` bloqueou `5` injeções, inspeção Clean-Room sem cópia de código.
- **G2 (Overlay HUD & GameSense):** latência WebSocket máx **`0.239 ms < 250 ms`**, `hud.css` aprovado no `@excelencia`, transição `Turbo -> Moderado -> Modo Jogo` com RSS **`41.5 MiB < 350 MiB`**, pausa cooperativa + cooldown 30 s + retomada automática validados.
- **G3 (Memória Procedimental & `@excelencia`):** Dossiê + Playbook persistidos com cadeia DBSP BLAKE3 íntegra (`ops=2`), consulta `Verbatim-Δ` ativa e nova regra de Playbook bloqueando slop no `@excelencia`.

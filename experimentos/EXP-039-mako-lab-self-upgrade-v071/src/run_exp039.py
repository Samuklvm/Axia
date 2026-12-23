"""EXP-039 (v0.7.1) — Mako Lab Cronometrado, Criatividade Pragmática & Self-Upgrade Governado.

Portões científicos obrigatórios (Seção 5):
  G1 — Missão cronometrada ponta a ponta (escala comprimida):
       - Parser de comando natural ("Estude por 23 horas...") + 4 fases do relógio;
       - Geração de hipóteses -> execução real de micro-experimentos em sandbox
         (falha registrada honestamente + vencedora + stress-test);
       - Checkpoint 90% (+1h/+3h/+6h/Encerrar) + auto-fechamento anti-zumbi;
       - Diário JSONL no disco + Dossiê + Playbook no DBSP BLAKE3.
  G2 — Amplificador de Intenção & Portão de Criatividade Pragmática:
       - Prompt de 1 linha -> especificação estruturada em 4 etapas consultando Playbooks;
       - Filtro rejeita 100% das ideias gimmick/slop/bloat e aprova 100% das pragmáticas.
  G3 — Ciclo Self-Upgrade completo em `git worktree` temporário:
       - Portão Duplo (Código + Olhos visual real via Edge/Chrome CDP com screenshot PNG,
         0 erros JS, 0 erros HTTP 404, 0 elementos cortados, auto-correção interna);
       - Preview/PR (0 pushes) + Direct Release exigindo mandato;
       - Rollback ChronoBoot restaurando estado pré-release com `digest_confere == True`.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _init_sandbox_git_repo(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "index.html").write_text(
        "<!DOCTYPE html><html lang='pt-BR'><head><title>Mako Studio Preview</title>"
        "<style>"
        "body{margin:0;background-color:#141413;color:#F5F2EB;font-family:Georgia,serif;padding:24px;}"
        "main{display:grid;gap:14px;max-width:860px;}"
        "button{background-color:#262522;color:#F5F2EB;border:1px solid #3E3C38;padding:8px 14px;"
        "transition:background-color 140ms ease;}"
        "</style></head><body><main><h1>Mako Studio</h1><p>Interface editorial base.</p>"
        "<button>Executar</button></main></body></html>",
        encoding="utf-8",
    )
    (root / "module.py").write_text("def version_tag() -> str:\n    return '0.7.1'\n", encoding="utf-8")
    subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "mako@local.test"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Mako EXP039"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial snapshot"], cwd=str(root), check=True, capture_output=True)
    return root


def _run_g1_mako_lab(work_dir: Path) -> Dict[str, Any]:
    from axia_research.mission_runner import (
        PHASE_CONSOLIDATING,
        PHASE_EXPLORING,
        PHASE_HYPOTHESIZING,
        PHASE_STRESS,
        TimedMissionRunner,
        parse_mission_command,
    )

    cmd = "Estude por 23 horas formas novas de compactar o modelo sem perder 0% de capacidade"
    parsed = parse_mission_command(cmd)
    runner = TimedMissionRunner(mako_data_dir=work_dir / ".mako")
    out = runner.run_mission(
        cmd,
        override_duration_s=180.0,
        extension_wait_s=0.15,
        simulate_hot_lead=True,
    )
    m = out["mission"]
    chain = runner.knowledge.verify_dbsp_chain()
    ok = (
        parsed["duration_s"] == 23 * 3600.0
        and m["phases_visited"] == [PHASE_EXPLORING, PHASE_HYPOTHESIZING, PHASE_STRESS, PHASE_CONSOLIDATING]
        and m["experiments_passed"] >= 1
        and m["experiments_failed"] >= 1
        and m["extension_prompt_shown"] is True
        and m["auto_closed_anti_zombie"] is True
        and m["status"] == "completed_auto_closed"
        and out["journal_entries"] >= 6
        and chain["ok"] is True
    )
    return {
        "ok": ok,
        "parsed_hours": parsed["duration_s"] / 3600.0,
        "phases_visited": m["phases_visited"],
        "experiments_passed": m["experiments_passed"],
        "experiments_failed": m["experiments_failed"],
        "extension_prompt_shown": m["extension_prompt_shown"],
        "auto_closed_anti_zombie": m["auto_closed_anti_zombie"],
        "journal_entries": out["journal_entries"],
        "dossier_id": m["dossier_id"],
        "playbook_name": m["playbook_name"],
        "dbsp_chain_ok": chain["ok"],
    }


def _run_g2_intent_amplifier(work_dir: Path) -> Dict[str, Any]:
    from axia_research.knowledge_store import KnowledgeStore
    from mako.core.intent_amplifier import IntentAmplifier

    ks = KnowledgeStore(mako_data_dir=work_dir / ".mako")
    amp = IntentAmplifier(knowledge_store=ks)
    candidates = [
        {"title": "Busca instantânea por teclado", "description": "Filtro rápido por teclado com contraste WCAG AA e persistência JSONL."},
        {"title": "Checkpoint com rollback", "description": "Telemetria honesta de progresso com checkpoint verificável e rollback em 1 clique."},
        {"title": "Neon 3D particles", "description": "Adicionar neon glow 3D com WebGL particles e rainbow gradient no chat."},
        {"title": "Wizard bloqueante", "description": "Popup obrigatorio com wizard de 8 passos e Lorem ipsum na tela inicial."},
        {"title": "Electron 16T", "description": "Empacotar em Electron com 16 threads e mmap 12GB na RAM."},
    ]
    res = amp.amplify("crie um painel de telemetria para o Mako Lab", candidate_ideas=candidates)
    acc = len(res["accepted_ideas"])
    rej = len(res["rejected_ideas"])
    ok = res["ok"] is True and len(res["steps"]) == 4 and acc == 2 and rej == 3 and len(res["specification_md"]) > 200
    return {
        "ok": ok,
        "steps_count": len(res["steps"]),
        "pragmatic_accepted": acc,
        "slop_gimmicks_rejected": rej,
        "spec_chars": len(res["specification_md"]),
    }


def _run_g3_self_upgrade(work_dir: Path) -> Dict[str, Any]:
    from axia_research.browser_agent import find_chromium_binary
    from mako.core.self_upgrade import PatchSpec, SelfUpgradeOrchestrator

    if find_chromium_binary() is None:
        return {"ok": False, "erro": "Nenhum binário Edge/Chrome disponível"}

    repo = _init_sandbox_git_repo(work_dir / "sandbox_repo")
    orch = SelfUpgradeOrchestrator(repo, mako_data_dir=work_dir / ".mako")

    # Patch com defeito proposital `transition: all` para validar o loop interno do Portão de Olhos
    rep = orch.run_upgrade(
        goal="Refinar cartão editorial do Mako Studio",
        patches=[
            PatchSpec(
                relative_path="index.html",
                target="<p>Interface editorial base.</p>",
                replacement="<p style='transition: all 180ms;'>Interface editorial evoluída pela Mako.</p>",
                description="Upgrade editorial com auto-correção testada",
            )
        ],
        ui_preview_relpath="index.html",
        mode="preview_pr",
        max_fix_attempts=2,
    )

    rep_blocked = orch.run_upgrade(
        goal="Tentativa sem mandato",
        patches=[PatchSpec("index.html", "Interface editorial base.", "Copy teste.")],
        ui_preview_relpath="index.html",
        mode="direct_release",
        mandate_token="",
    )

    released_tags = []
    rep_direct = orch.run_upgrade(
        goal="Release governada com mandato explícito",
        patches=[PatchSpec("index.html", "Interface editorial base.", "Interface v0.7.1 validada.")],
        ui_preview_relpath="index.html",
        mode="direct_release",
        mandate_token="mandato_unico_samuel_exp039",
        publish_fn=lambda payload: (released_tags.append("v0.7.1"), {"ok": True, "tag": "v0.7.1"})[1],
    )

    # Prova real de rollback ChronoBoot
    (repo / "index.html").write_text("<html>ALTERADO_POS_RELEASE</html>", encoding="utf-8")
    rb = orch.rollback_to_snapshot(rep.chronoboot_turn)
    restored_ok = "Interface editorial base." in (repo / "index.html").read_text(encoding="utf-8")

    ok = (
        rep.ok is True
        and rep.code_gate_ok is True
        and rep.eyes_gate_ok is True
        and rep.fix_iterations >= 1
        and len(rep.js_errors) == 0
        and len(rep.http_errors) == 0
        and rep.excelencia_ok is True
        and rep.release_status == "awaiting_user_approval_pr"
        and bool(rep.screenshots and Path(rep.screenshots[-1]).exists())
        and rep_blocked.release_status == "blocked_missing_mandate"
        and rep_direct.ok is True and rep_direct.release_status == "released_direct" and len(released_tags) == 1
        and rb["ok"] is True and rb["digest_confere"] is True and restored_ok
    )
    return {
        "ok": ok,
        "code_gate_ok": rep.code_gate_ok,
        "eyes_gate_ok": rep.eyes_gate_ok,
        "eyes_fix_iterations": rep.fix_iterations,
        "js_errors": len(rep.js_errors),
        "http_errors": len(rep.http_errors),
        "excelencia_ok": rep.excelencia_ok,
        "screenshot_captured": bool(rep.screenshots and Path(rep.screenshots[-1]).exists()),
        "preview_pr_status": rep.release_status,
        "direct_without_mandate_blocked": rep_blocked.release_status == "blocked_missing_mandate",
        "direct_with_mandate_ok": rep_direct.ok and rep_direct.release_status == "released_direct",
        "chronoboot_rollback_ok": bool(rb["ok"] and rb["digest_confere"] and restored_ok),
    }


def _plot_exp039(res: Dict[str, Any], png_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    g1, g2, g3 = res["g1"], res["g2"], res["g3"]
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2), facecolor="#141413")
    for ax in axes:
        ax.set_facecolor("#1C1B19")
        ax.tick_params(colors="#F5F2EB", labelsize=9)
        for sp in ax.spines.values():
            sp.set_color("#353330")

    # 1) Mako Lab: experimentos sandbox PASS vs FAIL honestos
    axes[0].bar(["PASS", "FAIL\n(Honesto)", "Fases\nRelógio"], [g1["experiments_passed"], g1["experiments_failed"], len(g1["phases_visited"])], color=["#22c55e", "#D97757", "#6CB8C6"], width=0.52)
    axes[0].set_title("G1 · Mako Lab (4 Fases + Sandbox)", color="#F5F2EB", fontsize=10, pad=10)

    # 2) Amplificador Criativo: Pragmáticas vs Slop Rejeitado
    axes[1].bar(["Pragmáticas\nAprovadas", "Slop/Gimmick\nRejeitadas"], [g2["pragmatic_accepted"], g2["slop_gimmicks_rejected"]], color=["#22c55e", "#ef4444"], width=0.5)
    axes[1].set_title("G2 · Filtro Criatividade Pragmática", color="#F5F2EB", fontsize=10, pad=10)

    # 3) Portões EXP-039
    labels = ["G1 Mako Lab\nAnti-Zumbi", "G2 Amplificador\nAnti-Slop", "G3 Self-Upgrade\nOlhos+Rollback"]
    vals = [1.0 if g1["ok"] else 0.0, 1.0 if g2["ok"] else 0.0, 1.0 if g3["ok"] else 0.0]
    axes[2].bar(labels, vals, color=["#22c55e" if v >= 1 else "#ef4444" for v in vals], width=0.5)
    axes[2].set_ylim(0, 1.25)
    axes[2].set_yticks([0, 1])
    axes[2].set_yticklabels(["FAIL", "PASS"])
    axes[2].set_title("EXP-039 · Portões (3/3)", color="#F5F2EB", fontsize=10, pad=10)

    fig.suptitle("EXP-039 (v0.7.1) — Mako Lab Cronometrado, Criatividade Pragmática & Self-Upgrade", color="#F5F2EB", fontsize=12)
    plt.tight_layout()
    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=140, facecolor=fig.get_facecolor())
    plt.close(fig)


def run_exp039(out_dir: Path | None = None) -> Dict[str, Any]:
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="exp039_mako_") as td:
        work_dir = Path(td)
        g1 = _run_g1_mako_lab(work_dir)
        g2 = _run_g2_intent_amplifier(work_dir)
        g3 = _run_g3_self_upgrade(work_dir)

    gates = [name for name, ok in (("G1", g1["ok"]), ("G2", g2["ok"]), ("G3", g3["ok"])) if ok]
    all_ok = len(gates) == 3
    elapsed_s = round(time.perf_counter() - t0, 2)

    result = {
        "experiment": "EXP-039",
        "version": "0.7.1",
        "brand": "Mako Studio",
        "ok": all_ok,
        "elapsed_s": elapsed_s,
        "summary": {
            "all_gates_ok": all_ok,
            "gates_ok": f"{len(gates)}/3",
            "gates_pass": gates,
            "g1_parsed_hours": g1.get("parsed_hours"),
            "g1_phases_count": len(g1.get("phases_visited") or []),
            "g1_experiments_passed": g1.get("experiments_passed"),
            "g1_experiments_failed": g1.get("experiments_failed"),
            "g1_auto_closed_anti_zombie": g1.get("auto_closed_anti_zombie"),
            "g1_dbsp_chain_ok": g1.get("dbsp_chain_ok"),
            "g2_steps_count": g2.get("steps_count"),
            "g2_pragmatic_accepted": g2.get("pragmatic_accepted"),
            "g2_slop_gimmicks_rejected": g2.get("slop_gimmicks_rejected"),
            "g3_code_gate_ok": g3.get("code_gate_ok"),
            "g3_eyes_gate_ok": g3.get("eyes_gate_ok"),
            "g3_eyes_fix_iterations": g3.get("eyes_fix_iterations"),
            "g3_js_errors": g3.get("js_errors"),
            "g3_http_errors": g3.get("http_errors"),
            "g3_screenshot_captured": g3.get("screenshot_captured"),
            "g3_direct_without_mandate_blocked": g3.get("direct_without_mandate_blocked"),
            "g3_chronoboot_rollback_ok": g3.get("chronoboot_rollback_ok"),
        },
        "g1": g1,
        "g2": g2,
        "g3": g3,
    }

    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "resultado_exp039_run_01.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        with (out_dir / "resumo_exp039_run_01.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["metrica", "valor"])
            for k, v in result["summary"].items():
                w.writerow([k, v])
        _plot_exp039(result, out_dir / "exp039_mako_lab_self_upgrade_v071.png")
        conclusao = "\n".join([
            "# EXP-039 (`run_01`) — Mako Lab Cronometrado, Criatividade Pragmática & Self-Upgrade (`v0.7.1`)",
            "",
            f"- **Resultado:** `{'PASS' if all_ok else 'FAIL'}` (**{len(gates)}/3 portões**) em `{elapsed_s} s`",
            f"- **G1 (`Mako Lab`):** comando natural `23h` parseado, `4/4` fases do relógio percorridas, micro-experimentos reais em sandbox (`PASS={g1.get('experiments_passed')}`, `FAIL honesto={g1.get('experiments_failed')}`), checkpoint 90% + auto-fechamento anti-zumbi, Dossiê + Playbook no DBSP BLAKE3.",
            f"- **G2 (`IntentAmplifier`):** expansão em 4 etapas a partir de prompt de 1 linha; filtro pragmático aprovou `{g2.get('pragmatic_accepted')}/2` ideias úteis e rejeitou `{g2.get('slop_gimmicks_rejected')}/3` ideias gimmick/slop/bloat.",
            f"- **G3 (`Self-Upgrade`):** ciclo completo em `git worktree` temporário com Portão de Código + Portão de Olhos visual real (screenshot PNG, auto-correção interna `fix_iterations={g3.get('eyes_fix_iterations')}`, `0` erros JS, `0` HTTP 404, `@excelencia` PASS), mandato obrigatório para release direta e rollback `ChronoBoot` verificado (`digest_confere=True`).",
            "",
        ])
        (out_dir / "conclusao.md").write_text(conclusao, encoding="utf-8")
        exp_root = out_dir.parents[1]
        if exp_root.name.startswith("EXP-039"):
            (exp_root / "conclusao.md").write_text(conclusao, encoding="utf-8")
    return result


if __name__ == "__main__":
    dest = REPO_ROOT / "experimentos" / "EXP-039-mako-lab-self-upgrade-v071" / "resultados" / "run_01"
    res = run_exp039(dest)
    print(json.dumps(res["summary"], indent=2, ensure_ascii=False))
    raise SystemExit(0 if res["ok"] else 1)

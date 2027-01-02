#!/usr/bin/env python3
"""Regenerate the barrier progress sections in all READMEs from the ledger."""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LEDGER = REPO / "axia_barriers" / "ledger" / "barriers_master.json"
METRICS = REPO / "axia_barriers" / "ledger" / "global_metrics.json"


def esc(text: str) -> str:
    return text.replace("|", "\\|")


def barrier_rows(ledger: dict, lang: str):
    verified = [
        it for it in ledger["items"]
        if str(it["status"]).startswith("VERIFIED_")
    ]
    rows = []
    for it in verified:
        bid = it["id"]
        base_dir = f"axia_barriers/barriers/{bid}"
        anchor = {"pt": "", "en": "#axia-en", "zh": "#axia-zh", "ja": "#axia-ja"}[lang]
        proof = (
            f"[`proof_report.json`]({base_dir}/proof_report.json) · "
            f"[`REPORT.md`]({base_dir}/REPORT.md{anchor})"
        )
        rows.append(f"| `{bid}` — {esc(it['text'])} | **{it['status']} (7/7 PASS)** | {proof} |")
    return rows


def section(lang: str, ledger: dict, metrics: dict) -> str:
    counts = metrics["counts"]
    total = metrics["total"]
    vtotal = metrics["verified_total"]
    pct = f"{metrics['percent_verified']:.4f}".rstrip("0").rstrip(".")
    pend = counts.get("PENDING", 0)
    rows = barrier_rows(ledger, lang)
    if not rows:
        rows = ["| — | — | — |"]
    if lang == "pt":
        head = (
            "## 🧱 Barreiras — Controle e Verificação\n\n"
            "[`axia_barriers/`](axia_barriers/README.md) acompanha os **811** itens de "
            "`Barreiras_Axia_Filtradas.txt` (`B-0001`…`B-0811`) em 8 seções e 7 prioridades "
            "(P1 Seções 1–2 → P2 Seção 5 → P3 Seção 6 → P4 Seção 3 → P5 Seção 4 → P6 Seção 8 → P7 Seção 7). "
            "Cada item só muda para `VERIFIED_BROKEN`, `VERIFIED_PARADIGM_SHIFT` ou "
            "`VERIFIED_FRONTIER_LIMIT` quando `audit_barrier.py` executa e aprova as **7 camadas** "
            "com evidência bruta em disco (L1 especificação, L2 simbólica SymPy/Z3, L3 mpmath 100 dps + "
            "intervalo + dupla via, L4 adversarial ≥1.000 casos com seed, L5 implementação real no núcleo "
            "Axia, L6 benchmark Tipo A/B, L7 regressão global). Regras oficiais em "
            "[`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md) e [`AGENTS.md`](AGENTS.md).\n\n"
            "| Barreira | Status | Prova |\n| :--- | :--- | :--- |\n"
            + "\n".join(rows)
            + "\n\n"
            f"- **Progresso:** `{vtotal} / {total}` ({pct}%). {counts.get('VERIFIED_BROKEN',0)} `VERIFIED_BROKEN`, "
            f"{counts.get('VERIFIED_PARADIGM_SHIFT',0)} `VERIFIED_PARADIGM_SHIFT`, "
            f"{counts.get('VERIFIED_FRONTIER_LIMIT',0)} `VERIFIED_FRONTIER_LIMIT`, {pend} `PENDING`.\n"
            "- **Seções:** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32. "
            "**Prioridades:** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25.\n"
            "- **Benchmarks Tipo B** (dependem de tempo de parede/hardware) ficam em "
            "[`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) quando o PC "
            "está em uso; Tipo A (contadores exatos determinísticos) roda sempre.\n"
        )
        return head
    if lang == "en":
        head = (
            "## 🧱 Barriers — Control & Verification\n\n"
            "[`axia_barriers/`](axia_barriers/README.md#axia-en) tracks the **811** items of "
            "`Barreiras_Axia_Filtradas.txt` (`B-0001`…`B-0811`) across 8 sections and 7 priorities "
            "(P1 Sections 1–2 → P2 Section 5 → P3 Section 6 → P4 Section 3 → P5 Section 4 → P6 Section 8 → P7 Section 7). "
            "An item only becomes `VERIFIED_BROKEN`, `VERIFIED_PARADIGM_SHIFT` or `VERIFIED_FRONTIER_LIMIT` "
            "after `audit_barrier.py` runs and approves all **7 layers** with raw evidence on disk "
            "(L1 spec, L2 symbolic SymPy/Z3, L3 100-digit mpmath + interval + dual path, L4 adversarial "
            "≥1,000 seeded cases, L5 real Axia core implementation, L6 Type A/B benchmark, L7 global regression). "
            "Official rules in [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md) and [`AGENTS.md`](AGENTS.md).\n\n"
            "| Barrier | Status | Proof |\n| :--- | :--- | :--- |\n"
            + "\n".join(rows)
            + "\n\n"
            f"- **Progress:** `{vtotal} / {total}` ({pct}%). {counts.get('VERIFIED_BROKEN',0)} `VERIFIED_BROKEN`, "
            f"{counts.get('VERIFIED_PARADIGM_SHIFT',0)} `VERIFIED_PARADIGM_SHIFT`, "
            f"{counts.get('VERIFIED_FRONTIER_LIMIT',0)} `VERIFIED_FRONTIER_LIMIT`, {pend} `PENDING`.\n"
            "- **Sections:** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32. "
            "**Priorities:** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25.\n"
            "- **Type B benchmarks** (wall-clock/hardware sensitive) are queued in "
            "[`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) when the PC "
            "is busy; Type A (exact deterministic counters) always runs.\n"
        )
        return head
    if lang == "zh":
        head = (
            "## 🧱 障碍 —— 控制与验证\n\n"
            "[`axia_barriers/`](axia_barriers/README.md#axia-zh) 管理 `Barreiras_Axia_Filtradas.txt` 的全部 **811** 项"
            "（`B-0001`…`B-0811`），分为 8 个章节和 7 个优先级（P1 第 1–2 节 → P2 第 5 节 → P3 第 6 节 → "
            "P4 第 3 节 → P5 第 4 节 → P6 第 8 节 → P7 第 7 节）。只有 `audit_barrier.py` 运行并通过全部 "
            "**7 层**且原始证据保存在磁盘后，条目才会变为 `VERIFIED_BROKEN`、`VERIFIED_PARADIGM_SHIFT` 或 "
            "`VERIFIED_FRONTIER_LIMIT`（L1 规格、L2 符号 SymPy/Z3、L3 100 位 mpmath + 区间 + 双路径、"
            "L4 对抗 ≥1,000 个固定种子用例、L5 真实 Axia 核心实现、L6 A/B 类基准、L7 全局回归）。"
            "官方规则见 [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md) 和 [`AGENTS.md`](AGENTS.md)。\n\n"
            "| 障碍 | 状态 | 证明 |\n| :--- | :--- | :--- |\n"
            + "\n".join(rows)
            + "\n\n"
            f"- **进度：** `{vtotal} / {total}`（{pct}%）。{counts.get('VERIFIED_BROKEN',0)} 个 `VERIFIED_BROKEN`、"
            f"{counts.get('VERIFIED_PARADIGM_SHIFT',0)} 个 `VERIFIED_PARADIGM_SHIFT`、"
            f"{counts.get('VERIFIED_FRONTIER_LIMIT',0)} 个 `VERIFIED_FRONTIER_LIMIT`、{pend} 个 `PENDING`。\n"
            "- **章节：** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32。"
            "**优先级：** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25。\n"
            "- **B 类基准**（依赖实际耗时/硬件）在电脑繁忙时进入 "
            "[`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) 队列；"
            "A 类（精确确定性计数器）始终运行。\n"
        )
        return head
    head = (
        "## 🧱 障壁 —— 管理と検証\n\n"
        "[`axia_barriers/`](axia_barriers/README.md#axia-ja) は `Barreiras_Axia_Filtradas.txt` の全 **811** 項目"
        "（`B-0001`…`B-0811`）を 8 セクション・7 優先度で追跡します（P1 第 1–2 節 → P2 第 5 節 → P3 第 6 節 → "
        "P4 第 3 節 → P5 第 4 節 → P6 第 8 節 → P7 第 7 節）。`audit_barrier.py` が **7 層**すべてを実行・承認し、"
        "生の証拠をディスクに保存した場合にのみ `VERIFIED_BROKEN`、`VERIFIED_PARADIGM_SHIFT`、"
        "`VERIFIED_FRONTIER_LIMIT` になります（L1 仕様、L2 記号 SymPy/Z3、L3 100 桁 mpmath + 区間 + 二経路、"
        "L4 敵対的 ≥1,000 固定シード、L5 実 Axia コア実装、L6 A/B 種ベンチマーク、L7 全体回帰）。"
        "公式ルールは [`axia_barriers/DIRECTIVES.md`](axia_barriers/DIRECTIVES.md) と [`AGENTS.md`](AGENTS.md) を参照。\n\n"
        "| 障壁 | 状態 | 証明 |\n| :--- | :--- | :--- |\n"
        + "\n".join(rows)
        + "\n\n"
        f"- **進捗：** `{vtotal} / {total}`（{pct}%）。`VERIFIED_BROKEN` {counts.get('VERIFIED_BROKEN',0)} 件、"
        f"`VERIFIED_PARADIGM_SHIFT` {counts.get('VERIFIED_PARADIGM_SHIFT',0)} 件、"
        f"`VERIFIED_FRONTIER_LIMIT` {counts.get('VERIFIED_FRONTIER_LIMIT',0)} 件、"
        f"`PENDING` {pend} 件。\n"
        "- **セクション：** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32。"
        "**優先度：** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25。\n"
        "- **B 種ベンチマーク**（実時間・ハードウェア依存）は PC 使用中には "
        "[`pending_idle_benchmarks.json`](axia_barriers/ledger/pending_idle_benchmarks.json) に保留されます。"
        "A 種（厳密な決定論的カウンタ）は常に実行されます。\n"
    )
    return head


def replace_section(path: Path, header_prefix: str, new_section: str):
    txt = path.read_text(encoding="utf-8")
    start = txt.find(header_prefix)
    if start < 0:
        raise SystemExit(f"{path}: header not found: {header_prefix!r}")
    end = txt.find("\n---\n", start)
    if end < 0:
        end = len(txt)
    txt = txt[:start] + new_section.rstrip("\n") + "\n" + txt[end:]
    path.write_text(txt, encoding="utf-8", newline="")


def rebuild_hub(ledger: dict, metrics: dict):
    counts = metrics["counts"]
    verified = [it for it in ledger["items"] if str(it["status"]).startswith("VERIFIED_")]
    rows = "\n".join(
        f"| `{it['id']}` — {esc(it['text'])} | {it['status']} | "
        f"[`proof_report.json`](barriers/{it['id']}/proof_report.json) · "
        f"[`REPORT.md`](barriers/{it['id']}/REPORT.md) |"
        for it in verified
    ) or "| — | — | — |"
    hub = f"""<p align="center">
  <a href="#axia-pt"><img alt="Português (BR)" src="https://img.shields.io/badge/Portugu%C3%AAs%20(BR)-D97757?style=for-the-badge&labelColor=141413"></a>
  <a href="#axia-en"><img alt="English" src="https://img.shields.io/badge/English-switch-262624?style=for-the-badge&labelColor=141413"></a>
  <a href="#axia-zh"><img alt="简体中文" src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-switch-262624?style=for-the-badge&labelColor=141413"></a>
  <a href="#axia-ja"><img alt="日本語" src="https://img.shields.io/badge/%E6%97%A5%E6%9C%AC%E8%AA%9E-switch-262624?style=for-the-badge&labelColor=141413"></a>
</p>

<a id="axia-pt"></a>

# Axia Barriers — 811 barreiras filtradas, 7 camadas, escopo 100% real

Fonte única da verdade: [`Barreiras_Axia_Filtradas.txt`](../Barreiras_Axia_Filtradas.txt)
(811 itens, SHA-256 `40c04fc497a2f3adc7a32b1a12879985394f9224cb3404d284bd99fa95815254`).
Regras oficiais: [`DIRECTIVES.md`](DIRECTIVES.md). Regras do agente: [`AGENTS.md`](../AGENTS.md).

| Métrica | Valor |
|---|---:|
| Itens totais | {metrics['total']} |
| `VERIFIED_BROKEN` | {counts.get('VERIFIED_BROKEN', 0)} |
| `VERIFIED_PARADIGM_SHIFT` | {counts.get('VERIFIED_PARADIGM_SHIFT', 0)} |
| `VERIFIED_FRONTIER_LIMIT` | {counts.get('VERIFIED_FRONTIER_LIMIT', 0)} |
| `AWAITING_IDLE_BENCHMARK` | {counts.get('AWAITING_IDLE_BENCHMARK', 0)} |
| `PENDING` | {counts.get('PENDING', 0)} |

**Progresso:** `{metrics['verified_total']} / {metrics['total']}` ({metrics['percent_verified']:.4f}%).
**Seções:** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32.
**Prioridades:** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25.

| Barreira | Status | Prova |
| :--- | :--- | :--- |
{rows}

- Ledger: [`ledger/barriers_master.json`](ledger/barriers_master.json) · [`ledger/global_metrics.json`](ledger/global_metrics.json) · [`ledger/pending_idle_benchmarks.json`](ledger/pending_idle_benchmarks.json).
- Ferramentas: [`tools/parse_barriers.py`](tools/parse_barriers.py) · [`tools/audit_barrier.py`](tools/audit_barrier.py) · [`tools/safe_runner.py`](tools/safe_runner.py) · [`tools/system_telemetry.py`](tools/system_telemetry.py) · [`tools/math_verifier.py`](tools/math_verifier.py).
- Cada barreira verificada tem `spec.md`, scripts L2–L7, `manifest.json`, `attempts.log`, `raw_outputs/`, `proof_report.json` e `REPORT.md` em `barriers/B-XXXX/`.

<a id="axia-en"></a>

# Axia Barriers — 811 filtered barriers, 7 layers, 100% real scope

Single source of truth: [`Barreiras_Axia_Filtradas.txt`](../Barreiras_Axia_Filtradas.txt)
(811 items, SHA-256 `40c04fc497a2f3adc7a32b1a12879985394f9224cb3404d284bd99fa95815254`).
Official rules: [`DIRECTIVES.md`](DIRECTIVES.md). Agent rules: [`AGENTS.md`](../AGENTS.md).

| Metric | Value |
|---|---:|
| Total items | {metrics['total']} |
| `VERIFIED_BROKEN` | {counts.get('VERIFIED_BROKEN', 0)} |
| `VERIFIED_PARADIGM_SHIFT` | {counts.get('VERIFIED_PARADIGM_SHIFT', 0)} |
| `VERIFIED_FRONTIER_LIMIT` | {counts.get('VERIFIED_FRONTIER_LIMIT', 0)} |
| `AWAITING_IDLE_BENCHMARK` | {counts.get('AWAITING_IDLE_BENCHMARK', 0)} |
| `PENDING` | {counts.get('PENDING', 0)} |

**Progress:** `{metrics['verified_total']} / {metrics['total']}` ({metrics['percent_verified']:.4f}%).
**Sections:** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32.
**Priorities:** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25.

<a id="axia-zh"></a>

# Axia Barriers —— 811 个筛选障碍，7 层验证，100% 真实范围

唯一真相来源：[`Barreiras_Axia_Filtradas.txt`](../Barreiras_Axia_Filtradas.txt)
（811 项，SHA-256 `40c04fc497a2f3adc7a32b1a12879985394f9224cb3404d284bd99fa95815254`）。
官方规则：[`DIRECTIVES.md`](DIRECTIVES.md)。代理规则：[`AGENTS.md`](../AGENTS.md)。

| 指标 | 数值 |
|---|---:|
| 总条目 | {metrics['total']} |
| `VERIFIED_BROKEN` | {counts.get('VERIFIED_BROKEN', 0)} |
| `VERIFIED_PARADIGM_SHIFT` | {counts.get('VERIFIED_PARADIGM_SHIFT', 0)} |
| `VERIFIED_FRONTIER_LIMIT` | {counts.get('VERIFIED_FRONTIER_LIMIT', 0)} |
| `AWAITING_IDLE_BENCHMARK` | {counts.get('AWAITING_IDLE_BENCHMARK', 0)} |
| `PENDING` | {counts.get('PENDING', 0)} |

**进度：** `{metrics['verified_total']} / {metrics['total']}`（{metrics['percent_verified']:.4f}%）。
**章节：** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32。
**优先级：** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25。

<a id="axia-ja"></a>

# Axia Barriers —— 811 のフィルタ済み障壁、7 層検証、100% 実スコープ

唯一の真実の源：[`Barreiras_Axia_Filtradas.txt`](../Barreiras_Axia_Filtradas.txt)
（811 項目、SHA-256 `40c04fc497a2f3adc7a32b1a12879985394f9224cb3404d284bd99fa95815254`）。
公式ルール：[`DIRECTIVES.md`](DIRECTIVES.md)。エージェント規則：[`AGENTS.md`](../AGENTS.md)。

| 指標 | 値 |
|---|---:|
| 総項目数 | {metrics['total']} |
| `VERIFIED_BROKEN` | {counts.get('VERIFIED_BROKEN', 0)} |
| `VERIFIED_PARADIGM_SHIFT` | {counts.get('VERIFIED_PARADIGM_SHIFT', 0)} |
| `VERIFIED_FRONTIER_LIMIT` | {counts.get('VERIFIED_FRONTIER_LIMIT', 0)} |
| `AWAITING_IDLE_BENCHMARK` | {counts.get('AWAITING_IDLE_BENCHMARK', 0)} |
| `PENDING` | {counts.get('PENDING', 0)} |

**進捗：** `{metrics['verified_total']} / {metrics['total']}`（{metrics['percent_verified']:.4f}%）。
**セクション：** 1=15 · 2=103 · 3=265 · 4=121 · 5=223 · 6=27 · 7=25 · 8=32。
**優先度：** P1=118 · P2=223 · P3=27 · P4=265 · P5=121 · P6=32 · P7=25。
"""
    (REPO / "axia_barriers" / "README.md").write_text(hub, encoding="utf-8", newline="\n")


def main():
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    replace_section(REPO / "README.md", "## 🧱 Barreiras — Controle e Verificação", section("pt", ledger, metrics))
    replace_section(REPO / "README.en.md", "## 🧱 Barriers — Control & Verification", section("en", ledger, metrics))
    replace_section(REPO / "README.zh-CN.md", "## 🧱 障碍 —— 控制与验证", section("zh", ledger, metrics))
    replace_section(REPO / "README.ja.md", "## 🧱 障壁 —— 管理と検証", section("ja", ledger, metrics))
    rebuild_hub(ledger, metrics)
    print(f"READMEs updated: {metrics['verified_total']}/{metrics['total']} verified")


if __name__ == "__main__":
    main()

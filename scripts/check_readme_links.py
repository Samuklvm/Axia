"""Valida 100% dos links relativos dos 4 READMEs oficiais (PT/EN/ZH/JA).

Uso:
    python scripts/check_readme_links.py
    python scripts/check_readme_links.py --verbose

Verifica:
  - links Markdown [texto](destino) e atributos HTML href/src (ignora http(s),
    mailto, ancoras # e data:);
  - destino relativo existe no repositorio (URL-decoded, sem ?query/#anchor);
  - os 4 READMEs existem, tem barra de idiomas com os 4 links e diagrama Mermaid.
Saida: codigo 0 somente se 0 links quebrados.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Tuple
from urllib.parse import unquote

REPO_ROOT = Path(__file__).resolve().parents[1]
READMES = ["README.md", "README.en.md", "README.zh-CN.md", "README.ja.md"]
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_LINK_RE = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""", re.I)
CODE_FENCE_RE = re.compile(r"```.*?```", re.S)


def _is_external(target: str) -> bool:
    t = target.strip().lower()
    return (
        not t or t.startswith(("#", "http://", "https://", "mailto:", "data:", "javascript:", "tel:"))
    )


def extract_links(text: str) -> List[str]:
    # remove blocos de codigo para nao confundir exemplos
    clean = CODE_FENCE_RE.sub("", text)
    found: List[str] = []
    for m in MD_LINK_RE.finditer(clean):
        found.append(m.group(1))
    for m in HTML_LINK_RE.finditer(clean):
        found.append(m.group(1))
    return found


def check_file(path: Path) -> Tuple[int, List[str], int]:
    text = path.read_text(encoding="utf-8")
    links = extract_links(text)
    broken: List[str] = []
    checked = 0
    for raw in links:
        if _is_external(raw):
            continue
        target = unquote(raw.split("#", 1)[0].split("?", 1)[0]).strip()
        if not target:
            continue
        checked += 1
        if target.startswith("/"):
            # link absoluto do repo (ex.: /docs/...) resolve na raiz
            resolved = REPO_ROOT / target.lstrip("/")
        else:
            resolved = (path.parent / target).resolve()
        try:
            resolved.relative_to(REPO_ROOT.resolve())
        except ValueError:
            broken.append(f"{raw} (fora do repositorio)")
            continue
        if not resolved.exists():
            broken.append(raw)
    return checked, broken, len(links)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validador de links relativos dos READMEs PT/EN/ZH/JA")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    total_checked = 0
    total_broken = 0
    structural_errors: List[str] = []
    for name in READMES:
        p = REPO_ROOT / name
        if not p.exists():
            structural_errors.append(f"{name}: arquivo ausente")
            continue
        text = p.read_text(encoding="utf-8")
        checked, broken, n_links = check_file(p)
        total_checked += checked
        total_broken += len(broken)
        if "<p align=\"center\">" not in text:
            structural_errors.append(f"{name}: barra de idiomas <p align=center> ausente")
        for other in READMES:
            if f'href="{other}"' not in text:
                structural_errors.append(f"{name}: botao de idioma sem link para {other}")
        if "```mermaid" not in text:
            structural_errors.append(f"{name}: diagrama Mermaid ausente")
        status = "OK " if not broken else "ERR"
        print(f"[{status}] {name}: {checked} links relativos verificados, {len(broken)} quebrado(s) ({n_links} links totais)")
        if args.verbose or broken:
            for b in broken:
                print(f"    QUEBRADO: {b}")
    for err in structural_errors:
        print(f"[ERR] estrutura: {err}")
    print("-" * 72)
    print(f"TOTAL: {len(READMES)} READMEs | {total_checked} links relativos | "
          f"{total_broken} quebrados | {len(structural_errors)} erro(s) estruturais")
    return 1 if (total_broken or structural_errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())

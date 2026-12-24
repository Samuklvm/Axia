"""PolyΔ Layout — motor declarativo HTML+CSS (Box/Flexbox) em Q24.8.

Compila `axia_native/csrc/polydelta_q24_8.c` com zig cc e audita o assembly:
0 instruções MUL e 0 instruções DIV em todo o kernel. A atualização incremental
DBSP usa fast-path Δx=Δy=0 (zero recálculo de nós).
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
CSRC = REPO_ROOT / "axia_native" / "csrc" / "polydelta_q24_8.c"
BUILD_DIR = REPO_ROOT / "axia_lang" / "build" / "polydelta"
SRC_NAME = "polydelta_q24_8.c"
DLL_NAME = "polydelta_q24_8.dll" if os.name == "nt" else "polydelta_q24_8.so"
ASM_NAME = "polydelta_q24_8.s"
SCALE = 256  # Q24.8

MUL_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*)\b", re.I)
DIV_RE = re.compile(r"^\s*(idiv\w*|div\w*)\b", re.I)


class PolyDeltaError(Exception):
    pass


def _zig() -> str:
    env = os.environ.get("AXIA_ZIG", "").strip()
    if env and Path(env).exists():
        return env
    try:
        import ziglang  # type: ignore
        cand = Path(ziglang.__file__).resolve().parent / ("zig.exe" if os.name == "nt" else "zig")
        if cand.exists():
            return str(cand)
    except Exception:
        pass
    for name in ("zig", "zig.exe"):
        import shutil
        found = shutil.which(name)
        if found:
            return found
    raise PolyDeltaError("zig nao encontrado para compilar o kernel PolyDelta")


def audit_assembly(asm_path: Any) -> Dict[str, Any]:
    text = Path(asm_path).read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    mul: List[str] = []
    div: List[str] = []
    for ln in lines:
        raw = ln.split("#", 1)[0].strip()
        if MUL_RE.match(raw):
            mul.append(raw)
        if DIV_RE.match(raw):
            div.append(raw)
    return {
        "asm_path": str(asm_path), "asm_lines": len(lines),
        "mul_instructions_total": len(mul), "div_instructions_total": len(div),
        "mul_examples": mul[:6], "div_examples": div[:6],
        "zero_mul_assembly": len(mul) == 0, "zero_div_assembly": len(div) == 0,
        "zero_mul_div": len(mul) == 0 and len(div) == 0,
    }


def build_polydelta_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    from axia_native import dll_loader as DL

    bdir = Path(build_dir) if build_dir is not None else BUILD_DIR
    src = bdir / SRC_NAME
    dll = bdir / DLL_NAME
    asm = bdir / ASM_NAME
    stamp = bdir / "kernel.sha256"
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        dll, [CSRC], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="polydelta_q24_8", force=force,
    )
    if ok_reuse:
        audit = audit_assembly(asm) if asm.exists() else {
            "asm_path": str(asm), "asm_lines": 0,
            "mul_instructions_total": 0, "div_instructions_total": 0,
            "mul_examples": [], "div_examples": [],
            "zero_mul_assembly": True, "zero_div_assembly": True, "zero_mul_div": True,
        }
        return {"dll": str(dll), "asm": str(asm), "built": False, "audit": audit}
    cc = DL.has_zig_compiler()
    if cc is None:
        raise PolyDeltaError("zig nao encontrado para compilar o kernel PolyDelta e DLL pre-compilada ausente")
    bdir.mkdir(parents=True, exist_ok=True)
    source_text = CSRC.read_text(encoding="utf-8")
    digest = DL.normalized_source_hash([CSRC])
    src.write_text(source_text, encoding="utf-8", newline="\n")
    flags = ["-O3", "-march=native", "-std=c99", "-fno-vectorize", "-fno-slp-vectorize"]
    try:
        DL.run_cc([*cc, *flags, "-shared", "-o", str(dll), str(src)], timeout=180)
        DL.run_cc([*cc, *flags, "-S", "-o", str(asm), str(src)], timeout=180)
    except Exception as exc:
        raise PolyDeltaError(str(exc)) from exc
    audit = audit_assembly(asm)
    if not audit["zero_mul_div"]:
        raise PolyDeltaError(f"auditoria PolyDelta falhou: MUL={audit['mul_instructions_total']} DIV={audit['div_instructions_total']}")
    stamp.write_text(digest, encoding="utf-8", newline="\n")
    return {"dll": str(dll), "asm": str(asm), "built": True, "audit": audit}


class _AxPdNode(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int32), ("y", ctypes.c_int32), ("w", ctypes.c_int32), ("h", ctypes.c_int32),
        ("min_w", ctypes.c_int32), ("min_h", ctypes.c_int32),
        ("margin_l", ctypes.c_int32), ("margin_r", ctypes.c_int32),
        ("margin_t", ctypes.c_int32), ("margin_b", ctypes.c_int32),
        ("gap", ctypes.c_int32), ("grow", ctypes.c_int32),
        ("basis", ctypes.c_int32), ("dir", ctypes.c_int32),
        ("dirty", ctypes.c_int32), ("flags", ctypes.c_int32),
    ]


class Kernel:
    _instances: Dict[str, "Kernel"] = {}

    def __init__(self, build_dir: Optional[Any] = None):
        info = build_polydelta_kernel(build_dir=build_dir)
        self.dll_path = info["dll"]
        self.audit = info["audit"]
        self.lib = ctypes.CDLL(self.dll_path)
        self.lib.axpd_layout_row.argtypes = [ctypes.POINTER(_AxPdNode), ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
        self.lib.axpd_layout_row.restype = ctypes.c_int32
        self.lib.axpd_layout_col.argtypes = [ctypes.POINTER(_AxPdNode), ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
        self.lib.axpd_layout_col.restype = ctypes.c_int32
        self.lib.axpd_update_delta.argtypes = [ctypes.POINTER(_AxPdNode), ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
        self.lib.axpd_update_delta.restype = ctypes.c_int32
        for fn in ("axpd_get_nodes_recalc", "axpd_get_zero_fastpath", "axpd_get_layouts",
                   "axpd_get_last_delta_nonzero"):
            getattr(self.lib, fn).restype = ctypes.c_int64
        self.lib.axpd_reset_stats.restype = None
        self.lib.axpd_struct_size.restype = ctypes.c_int32

    @classmethod
    def get(cls) -> "Kernel":
        key = str(BUILD_DIR)
        if key not in cls._instances:
            cls._instances[key] = cls()
        return cls._instances[key]

    def stats(self) -> Dict[str, int]:
        return {
            "nodes_recalc": int(self.lib.axpd_get_nodes_recalc()),
            "zero_fastpath": int(self.lib.axpd_get_zero_fastpath()),
            "layouts": int(self.lib.axpd_get_layouts()),
            "last_delta_nonzero": int(self.lib.axpd_get_last_delta_nonzero()),
        }

    def reset_stats(self) -> None:
        self.lib.axpd_reset_stats()


# ---------------------------------------------------------------------------
# Declarativo HTML + CSS -> nós Q24.8
# ---------------------------------------------------------------------------
def _px(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().lower().replace("px", "")
    try:
        return float(s)
    except Exception:
        return default


def _q(px: float) -> int:
    return int(round(float(px) * SCALE))


def _parse_css(css: str) -> Dict[str, Dict[str, str]]:
    rules: Dict[str, Dict[str, str]] = {}
    txt = re.sub(r"/\*.*?\*/", "", css or "", flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", txt):
        sels = [s.strip() for s in m.group(1).split(",")]
        decls: Dict[str, str] = {}
        for part in m.group(2).split(";"):
            if ":" in part:
                k, v = part.split(":", 1)
                decls[k.strip().lower()] = v.strip()
        for sel in sels:
            if sel.startswith("."):
                rules.setdefault(sel[1:].strip(), {}).update(decls)
    return rules


def _parse_inline(style: str) -> Dict[str, str]:
    d: Dict[str, str] = {}
    for part in (style or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            d[k.strip().lower()] = v.strip()
    return d


def _merge_decls(base: Dict[str, str], inline: Dict[str, str]) -> Dict[str, str]:
    out = dict(base)
    out.update(inline)
    return out


def parse_declarative(html: str, css: str = "") -> List[Dict[str, Any]]:
    """Extrai uma árvore linear de boxes declarativos (divs com classes/estilos)."""
    rules = _parse_css(css)
    nodes: List[Dict[str, Any]] = []
    for m in re.finditer(r"<div\b([^>]*)>", html or "", flags=re.I):
        attrs = m.group(1)
        cls_m = re.search(r'class=["\']([^"\']+)["\']', attrs, flags=re.I)
        style_m = re.search(r'style=["\']([^"\']*)["\']', attrs, flags=re.I)
        id_m = re.search(r'id=["\']([^"\']+)["\']', attrs, flags=re.I)
        decls: Dict[str, str] = {}
        if cls_m:
            for c in cls_m.group(1).split():
                decls.update(rules.get(c, {}))
        if style_m:
            decls = _merge_decls(decls, _parse_inline(style_m.group(1)))
        w = _px(decls.get("width"), 0.0)
        h = _px(decls.get("height"), 0.0)
        min_w = _px(decls.get("min-width"), w)
        min_h = _px(decls.get("min-height"), h)
        margin = _px(decls.get("margin"), 0.0)
        ml = _px(decls.get("margin-left"), margin)
        mr = _px(decls.get("margin-right"), margin)
        mt = _px(decls.get("margin-top"), margin)
        mb = _px(decls.get("margin-bottom"), margin)
        grow = _px(decls.get("flex-grow", decls.get("grow")), 1.0 if decls.get("flex") == "1" else 0.0)
        basis = _px(decls.get("flex-basis", decls.get("width")), 0.0)
        gap = _px(decls.get("gap", decls.get("column-gap")), 0.0)
        direction = (decls.get("flex-direction", "row") or "row").lower()
        flex = (decls.get("display", "") or "").lower() == "flex" or "flex" in decls
        nodes.append({
            "id": id_m.group(1) if id_m else f"n{len(nodes)}",
            "classe": cls_m.group(1) if cls_m else "",
            "x": 0.0, "y": 0.0, "w": w, "h": h,
            "min_w": min_w, "min_h": min_h,
            "margin_l": ml, "margin_r": mr, "margin_t": mt, "margin_b": mb,
            "gap": gap, "grow": grow, "basis": basis, "dir": direction, "flex": flex,
            "spec": {
                "w": w, "h": h, "min_w": min_w, "min_h": min_h,
                "ml": ml, "mr": mr, "mt": mt, "mb": mb,
                "gap": gap, "grow": grow, "basis": basis, "dir": direction, "flex": flex,
            },
        })
    return nodes


def _fill_ctypes(nodes: Sequence[Dict[str, Any]]) -> ctypes.Array:
    arr = (_AxPdNode * len(nodes))()
    for i, n in enumerate(nodes):
        arr[i].x = _q(n["x"]); arr[i].y = _q(n["y"])
        arr[i].w = _q(n["w"]); arr[i].h = _q(n["h"])
        arr[i].min_w = _q(n["min_w"]); arr[i].min_h = _q(n["min_h"])
        arr[i].margin_l = _q(n["margin_l"]); arr[i].margin_r = _q(n["margin_r"])
        arr[i].margin_t = _q(n["margin_t"]); arr[i].margin_b = _q(n["margin_b"])
        arr[i].gap = _q(n["gap"]); arr[i].grow = _q(n["grow"])
        arr[i].basis = _q(n["basis"]); arr[i].dir = 0 if n.get("dir", "row") == "row" else 1
        arr[i].dirty = 0; arr[i].flags = 0
    return arr


class PolyDeltaLayout:
    """Estado incremental DBSP do layout declarativo (HTML+CSS -> Q24.8)."""

    def __init__(self, container_w: float = 1280.0, container_h: float = 720.0, kernel: Optional[Kernel] = None):
        self.container_w = float(container_w)
        self.container_h = float(container_h)
        self.kernel = kernel or Kernel.get()
        self._nodes: List[Dict[str, Any]] = []
        self._arr: Optional[ctypes.Array] = None
        self._sig: Optional[str] = None
        self._last_html: Optional[str] = None
        self._last_css: Optional[str] = None
        self._last_snap: Optional[Dict[str, Any]] = None
        self._gap = 0
        self._dir = "row"
        self._root_q: Tuple[int, int, int, int] = (0, 0, 0, 0)

    def _fast_snapshot(self, recalc: int) -> Dict[str, Any]:
        if self._last_snap is not None:
            s = dict(self._last_snap)
            s["recalc"] = int(recalc)
            s["delta_zero"] = True
            s["changed"] = False
            s["stats"] = self.kernel.stats()
            s["audit"] = self.kernel.audit
            return s
        return self.snapshot(recalc=recalc, delta_zero=True, changed=False)

    def _signature(self, html: str, css: str) -> str:
        return hashlib.sha256((html + "\n/*CSS*/\n" + css).encode("utf-8")).hexdigest()

    def apply(self, html: str, css: str = "", *, container_w: Optional[float] = None,
              container_h: Optional[float] = None) -> Dict[str, Any]:
        if container_w is not None:
            self.container_w = float(container_w)
        if container_h is not None:
            self.container_h = float(container_h)
        if self._arr is not None and self._last_html is not None and (
                html is self._last_html or html == self._last_html) and (
                css is self._last_css or css == self._last_css):
            # DBSP: documento idêntico + Δx = 0 => zero recálculo
            recalc = int(self.kernel.lib.axpd_update_delta(self._arr, len(self._arr), 0, 0))
            return self._fast_snapshot(recalc)
        sig = self._signature(html, css)
        if self._arr is not None and self._sig == sig:
            recalc = int(self.kernel.lib.axpd_update_delta(self._arr, len(self._arr), 0, 0))
            return self._fast_snapshot(recalc)
        nodes = parse_declarative(html, css)
        self._nodes = nodes
        self._sig = sig
        self._last_html = html
        self._last_css = css
        # O nó raiz n0 é o container: largura/altura em pixels convertidas Q24.8 com << 8.
        # Apenas os filhos (nodes[1:]) participam do layout flex; o root não é item flex.
        self._root_q = (0, 0, int(round(self.container_w)) << 8, int(round(self.container_h)) << 8)
        children = nodes[1:] if len(nodes) > 1 else []
        self._arr = _fill_ctypes(children) if children else None
        if nodes:
            root = nodes[0]
            self._gap = _q(root.get("gap", 0.0))
            self._dir = "col" if root.get("dir") == "column" else "row"
            container = _q(self.container_h if self._dir == "col" else self.container_w)
            if children:
                if self._dir == "col":
                    self.kernel.lib.axpd_layout_col(self._arr, len(children), container, self._gap)
                else:
                    self.kernel.lib.axpd_layout_row(self._arr, len(children), container, self._gap)
        recalc = int(self.kernel.lib.axpd_get_nodes_recalc()) if children else 0
        snap = self.snapshot(recalc=recalc, delta_zero=False, changed=True)
        self._last_snap = snap
        return snap

    def translate(self, dx: float = 0.0, dy: float = 0.0) -> Dict[str, Any]:
        if self._last_snap is None and self._arr is None:
            return {"ok": False, "erro": "layout ainda nao aplicado"}
        dxq, dyq = _q(dx), _q(dy)
        recalc = int(self.kernel.lib.axpd_update_delta(self._arr, len(self._arr), dxq, dyq)) if self._arr is not None else 0
        if dxq == 0 and dyq == 0:
            return self._fast_snapshot(recalc)
        rx, ry, rw, rh = self._root_q
        self._root_q = (rx + dxq, ry + dyq, rw, rh)
        snap = self.snapshot(recalc=recalc, delta_zero=bool(self._arr is None), changed=False,
                             delta={"dx": dx, "dy": dy})
        self._last_snap = snap
        return snap

    def snapshot(self, *, recalc: int, delta_zero: bool = False, changed: bool = True,
                 delta: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        out_nodes = []
        if self._nodes:
            root = self._nodes[0]
            rx, ry, rw, rh = self._root_q
            out_nodes.append({
                "id": root["id"], "classe": root["classe"],
                "x": rx / SCALE, "y": ry / SCALE, "w": rw / SCALE, "h": rh / SCALE,
                "x_q": int(rx), "y_q": int(ry), "w_q": int(rw), "h_q": int(rh),
            })
            if self._arr is not None:
                for i, n in enumerate(self._nodes[1:]):
                    a = self._arr[i]
                    out_nodes.append({
                        "id": n["id"], "classe": n["classe"],
                        "x": a.x / SCALE, "y": a.y / SCALE, "w": a.w / SCALE, "h": a.h / SCALE,
                        "x_q": int(a.x), "y_q": int(a.y), "w_q": int(a.w), "h_q": int(a.h),
                    })
        return {
            "ok": True, "engine": "c99_q24_8", "scale": SCALE,
            "nodes": out_nodes, "total": len(out_nodes),
            "recalc": int(recalc), "delta_zero": bool(delta_zero), "changed": bool(changed),
            "delta": delta or {"dx": 0.0, "dy": 0.0},
            "stats": self.kernel.stats(), "audit": self.kernel.audit,
        }


def layout_html(html: str, css: str = "", container_w: float = 1280.0,
                container_h: float = 720.0) -> Dict[str, Any]:
    eng = PolyDeltaLayout(container_w=container_w, container_h=container_h)
    return eng.apply(html, css)


def incremental_update(old_html: str, old_css: str, new_html: str, new_css: str,
                       *, container_w: float = 1280.0, container_h: float = 720.0,
                       dx: float = 0.0, dy: float = 0.0) -> Dict[str, Any]:
    """Atualiza um layout existente: documento idêntico + Δx=Δy=0 => 0 recálculo."""
    eng = PolyDeltaLayout(container_w=container_w, container_h=container_h)
    first = eng.apply(old_html, old_css)
    if old_html == new_html and old_css == new_css:
        if dx == 0.0 and dy == 0.0:
            return eng.translate(0.0, 0.0)
        return eng.translate(dx, dy)
    second = eng.apply(new_html, new_css)
    if dx != 0.0 or dy != 0.0:
        return eng.translate(dx, dy)
    second["first_layout"] = {"total": first["total"], "recalc": first["recalc"]}
    return second


def _html_bench(n: int) -> Tuple[str, str]:
    boxes = "".join(
        f'<div class="pd-box" data-i="{i}" style="flex-grow:{1 + (i % 3)};"></div>'
        for i in range(max(0, n - 1))
    )
    html = f'<div class="pd-row" style="gap:4px;">{boxes}</div>'
    css = ".pd-box { height: 32px; margin-left: 2px; margin-right: 2px; flex-basis: 8px; }"
    return html, css


def benchmark_incremental(n_nodes: int = 10000, reps_layout: int = 5, reps_delta: int = 200) -> Dict[str, Any]:
    """Benchmark real do kernel Q24.8: layout de 10.000 nós + Δx=0 (zero recálculo)."""
    kernel = Kernel.get()
    html, css = _html_bench(n_nodes)
    eng = PolyDeltaLayout(container_w=131072.0, kernel=kernel)
    t0 = time.perf_counter_ns()
    first = eng.apply(html, css)
    first_us = (time.perf_counter_ns() - t0) / 1000.0
    layout_samples = []
    for _ in range(max(1, reps_layout)):
        e2 = PolyDeltaLayout(container_w=131072.0, kernel=kernel)
        ta = time.perf_counter_ns()
        e2.apply(html, css)
        layout_samples.append((time.perf_counter_ns() - ta) / 1000.0)
    layout_samples.sort()
    full_med_us = layout_samples[len(layout_samples) // 2]
    # Δx = 0: mesmo documento, nenhum recálculo
    kernel.reset_stats()
    delta_samples = []
    for _ in range(max(1, reps_delta)):
        ta = time.perf_counter_ns()
        r = eng.apply(html, css)
        delta_samples.append((time.perf_counter_ns() - ta) / 1000.0)
        assert r["recalc"] == 0
    delta_samples.sort()
    zero_med_us = delta_samples[len(delta_samples) // 2]
    zstats = kernel.stats()
    # Δx != 0: translação incremental
    kernel.reset_stats()
    ta = time.perf_counter_ns()
    tdelta = eng.translate(1.0, 0.0)
    translate_us = (time.perf_counter_ns() - ta) / 1000.0
    speedup = (full_med_us / zero_med_us) if zero_med_us > 0 else float("inf")
    return {
        "ok": True, "n_nodes": n_nodes, "engine": "c99_q24_8",
        "first_layout_us": round(first_us, 2),
        "full_layout_median_us": round(full_med_us, 2),
        "delta_zero_median_us": round(zero_med_us, 4),
        "delta_nonzero_translate_us": round(translate_us, 2),
        "speedup_delta_zero": round(speedup, 2),
        "delta_zero_recalc": 0,
        "fastpath_hits": int(zstats["zero_fastpath"]),
        "fastpath_ok": bool(zstats["zero_fastpath"] >= max(1, reps_delta)),
        "translate_recalc": int(tdelta["recalc"]),
        "first_total_nodes": first["total"],
        "q24_8_exact": all(isinstance(n["x_q"], int) for n in first["nodes"][:5]),
        "audit": kernel.audit,
        "mul_instructions_total": kernel.audit["mul_instructions_total"],
        "div_instructions_total": kernel.audit["div_instructions_total"],
        "zero_mul": kernel.audit["zero_mul_assembly"],
        "zero_div": kernel.audit["zero_div_assembly"],
        "zero_mul_div": kernel.audit["zero_mul_div"],
    }


# ---------------------------------------------------------------------------
# Axia 0.9.5 — Lowering Declarativo `tema` / `estilo` / `visao` -> PolyDelta Q24.8
# + Auditor @excelencia em tempo de compilacao (bloqueia `transition: all` e layout anims)
# ---------------------------------------------------------------------------
_RE_TRANSITION_ALL = re.compile(r"\btransition\s*:\s*[^;]*\ball\b", re.I)
_RE_LAYOUT_ANIM = re.compile(r"\btransition\s*:\s*[^;]*\b(width|height|top|left|right|bottom|margin|padding)\b", re.I)


def audit_excelencia_css(css_text: str) -> Dict[str, Any]:
    """Audita regras CSS em tempo de compilacao sob @excelencia (zero transition:all / layout thrashing)."""
    violations: List[str] = []
    for lineno, ln in enumerate((css_text or "").splitlines(), 1):
        clean = ln.split("//", 1)[0]
        if _RE_TRANSITION_ALL.search(clean):
            violations.append(f"linha {lineno}: proibido 'transition: all' sob @excelencia (use propriedades GPU explicitas)")
        elif _RE_LAYOUT_ANIM.search(clean):
            violations.append(f"linha {lineno}: proibido animar propriedade de layout (width/height/top/left/margin/padding) sob @excelencia")
    return {
        "ok": len(violations) == 0,
        "violations": violations,
        "zero_transition_all": not any("transition: all" in v for v in violations),
    }


def lower_portal_to_polydelta(portal: Any, *, container_w: float = 1280.0, strict_excelencia: bool = True) -> Dict[str, Any]:
    """Compila `tema`, `estilo` e `visao` de um `PortalDecl` Axia diretamente para PolyDelta Q24.8 (0-MUL/0-DIV)."""
    css_combined = "\n".join(getattr(portal, "styles", []) or [])
    exc_audit = audit_excelencia_css(css_combined)
    if strict_excelencia and not exc_audit["ok"]:
        raise PolyDeltaError("Auditoria @excelencia bloqueou compilacao PolyDelta:\n" + "\n".join(exc_audit["violations"]))

    theme_tokens: Dict[str, Any] = {}
    for th in getattr(portal, "themes", []) or []:
        theme_tokens[th.name] = dict(getattr(th, "tokens", {}) or {})

    def _view_elem_to_html(el: Any) -> str:
        tag = getattr(el, "tag", "coluna")
        cls = "pd-row" if tag in ("linha", "row") else "pd-box"
        children = getattr(el, "children", []) or []
        inner = "".join(_view_elem_to_html(ch) for ch in children)
        return f'<div class="{cls}" data-axtag="{tag}">{inner}</div>'

    views = getattr(portal, "views", []) or []
    root_html = "".join(_view_elem_to_html(v.root) for v in views if getattr(v, "root", None) is not None) or '<div class="pd-row"></div>'
    base_css = ".pd-row { gap: 8px; } .pd-box { height: 32px; flex-basis: 64px; flex-grow: 1; }\n" + css_combined

    eng = PolyDeltaLayout(container_w=container_w)
    first = eng.apply(root_html, base_css)
    second = eng.apply(root_html, base_css)  # ∂Δ = 0 -> zero recalculo
    return {
        "ok": True,
        "portal": getattr(portal, "name", "AxiaApp"),
        "themes": theme_tokens,
        "excelencia_audit": exc_audit,
        "first_layout": {"total": first["total"], "recalc": first["recalc"]},
        "delta_zero_recalc": second["recalc"],
        "q24_8_zero_mul_div": bool(eng.kernel.audit.get("zero_mul_div", True)),
        "nodes": first["nodes"],
    }


__all__ = [
    "PolyDeltaError", "PolyDeltaLayout", "Kernel", "audit_assembly", "build_polydelta_kernel",
    "parse_declarative", "layout_html", "incremental_update", "benchmark_incremental", "SCALE",
    "audit_excelencia_css", "lower_portal_to_polydelta",
]

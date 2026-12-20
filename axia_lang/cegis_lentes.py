"""CEGIS `??` (BV16, shift-add, MUL = 0) e Lentes Incrementais `Lente<S, V>`.

- Sintetizador CEGIS com poda por intervalos abstratos em BV16: prova
  constantes multiplicadoras como somas/subtrações de potências de dois
  (`x << k` + `-`), sem nenhuma multiplicação, com verificação exaustiva nos
  65.536 valores de x.
- Runtime e verificador das 4 leis de lentes: GetPut, PutGet, PutPut e
  Comutatividade ∂Δ (deltas aditivos independentes).
"""
from __future__ import annotations

import copy
import json
import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

BV16_MASK = 0xFFFF
BV16_VALUES = 65536
LENS_LAWS = ("GetPut", "PutGet", "PutPut", "Comutatividade_dDelta")


# ---------------------------------------------------------------------------
# Intervalos abstratos BV16
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Interval:
    lo: int
    hi: int

    def __post_init__(self) -> None:
        if not (0 <= self.lo <= self.hi <= BV16_MASK):
            raise ValueError(f"intervalo BV16 invalido: [{self.lo},{self.hi}]")

    def intersects(self, other: "Interval") -> bool:
        return self.lo <= other.hi and other.lo <= self.hi

    def join(self, other: "Interval") -> "Interval":
        return Interval(min(self.lo, other.lo), max(self.hi, other.hi))


FULL_BV16 = Interval(0, BV16_MASK)


def iv_const(v: int) -> Interval:
    v &= BV16_MASK
    return Interval(v, v)


def iv_add(a: Interval, b: Interval) -> Interval:
    hi = a.hi + b.hi
    lo = a.lo + b.lo
    if hi > BV16_MASK:
        return FULL_BV16  # wrap-around: widening seguro
    return Interval(lo, hi)


def iv_sub(a: Interval, b: Interval) -> Interval:
    lo = a.lo - b.hi
    hi = a.hi - b.lo
    if lo < 0 or hi > BV16_MASK:
        return FULL_BV16
    return Interval(lo, hi)


def iv_shl(a: Interval, k: int) -> Interval:
    if k < 0 or k >= 16:
        return FULL_BV16
    if a.lo == 0 and a.hi == 0:
        return Interval(0, 0)
    hi = a.hi << k
    lo = a.lo << k
    if hi > BV16_MASK:
        return FULL_BV16
    return Interval(lo, hi)


def interval_eval_terms(terms: Sequence[Tuple[int, int]], x_interval: Interval = Interval(0, 255)) -> Interval:
    """Interpretação abstrata BV16 de sum(sign * (x << shift))."""
    acc = Interval(0, 0)
    for shift, sign in terms:
        part = iv_shl(x_interval, shift)
        acc = iv_add(acc, part) if sign > 0 else iv_sub(acc, part)
    return acc


def _expr_text(terms: Sequence[Tuple[int, int]]) -> str:
    ordered = sorted(terms, key=lambda t: -t[0])
    parts: List[str] = []
    for i, (shift, sign) in enumerate(ordered):
        term = "x" if shift == 0 else f"(x << {shift})"
        if i == 0:
            parts.append(term if sign > 0 else "-" + term)
        else:
            parts.append(("+ " if sign > 0 else "- ") + term)
    return " ".join(parts) if parts else "0"


def eval_shift_add(terms: Sequence[Tuple[int, int]], x: int) -> int:
    acc = 0
    for shift, sign in terms:
        part = (x << shift) & BV16_MASK
        acc = (acc + part) & BV16_MASK if sign > 0 else (acc - part) & BV16_MASK
    return acc & BV16_MASK


_SYNTH_CACHE: Dict[Tuple[int, int, int], Dict[str, Any]] = {}


def synthesize_shift_add(target: int, width: int = 16, max_terms: int = 4,
                         seed: int = 627) -> Dict[str, Any]:
    """CEGIS: sintetiza `target * x (mod 2^width)` usando só shifts e somas."""
    target = int(target) & BV16_MASK
    key = (target, width, max_terms)
    if key in _SYNTH_CACHE:
        return dict(_SYNTH_CACHE[key])
    if target == 0:
        out = {"ok": True, "target": 0, "expression": "0", "terms": [], "mul_ops": 0,
               "shift_add_ops": 0, "pruned_by_interval": 0, "candidates_tested": 1,
               "counterexamples": 0, "cegis_iterations": 1, "verified_exhaustive": True,
               "width": width, "max_terms": max_terms}
        _SYNTH_CACHE[key] = out
        return dict(out)

    rng = random.Random(seed ^ target)
    samples: List[int] = [0, 1, 2, 3, 5, 7, 15, 16, 31, 127, 255, 256, 1023, 4095, 32767, 32768, 65535]
    samples += [rng.randrange(0, BV16_VALUES) for _ in range(12)]
    # domínio de poda por intervalo: x em [0, 255] em BV16; alvo sem wrap p/ target <= 255
    x_iv = Interval(0, min(255, BV16_MASK // max(target, 1)))
    target_hi = (target * x_iv.hi) & BV16_MASK
    target_iv = Interval(0, target_hi) if target * x_iv.hi <= BV16_MASK else FULL_BV16

    stats = {"pruned_by_interval": 0, "candidates_tested": 0, "counterexamples": 0,
             "cegis_iterations": 0, "pruned_coeff": 0, "pruned_bv16": 0}
    solution: Optional[Tuple[Tuple[int, int], ...]] = None
    t0 = time.perf_counter_ns()

    # BV16 exaustivo pré-computado (65.536 valores) reutilizado entre candidatos
    try:
        import numpy as _np
        _xs = _np.arange(BV16_VALUES, dtype=_np.int64)
        _expected = (_xs * target) & BV16_MASK
    except Exception:  # pragma: no cover - numpy disponível no host
        _np = None
        _xs = None
        _expected = None

    def try_candidate(terms: Tuple[Tuple[int, int], ...]) -> bool:
        stats["candidates_tested"] += 1
        stats["cegis_iterations"] += 1
        # poda por intervalo BV16: se o intervalo da expressão não cruza o do alvo, descarta
        iv = interval_eval_terms(terms, x_iv)
        if not iv.intersects(target_iv):
            stats["pruned_by_interval"] += 1
            stats["pruned_bv16"] += 1
            return False
        # CEGIS: amostra -> contraexemplo; depois prova exaustiva nos 65.536 valores
        for x in samples:
            if eval_shift_add(terms, x) != ((target * x) & BV16_MASK):
                stats["counterexamples"] += 1
                return False
        if _np is not None:
            acc = _np.zeros(BV16_VALUES, dtype=_np.int64)
            for shift, sign in terms:
                part = (_xs << shift) & BV16_MASK
                acc = (acc + part) & BV16_MASK if sign > 0 else (acc - part) & BV16_MASK
            if not bool(_np.array_equal(acc, _expected)):
                stats["counterexamples"] += 1
                return False
        else:
            for x in range(BV16_VALUES):
                if eval_shift_add(terms, x) != ((target * x) & BV16_MASK):
                    stats["counterexamples"] += 1
                    return False
        return True

    # Busca por profundidade iterativa (k = 1, 2, 3, 4 termos) — garante o
    # menor número de operações shift-add. Primeiro tenta soluções só com +;
    # depois aceita subtrações, sempre escolhendo a de menos sinais negativos.
    all_shifts = list(range(width - 1, -1, -1))

    def search_exact_k(k: int, only_positive: bool) -> Optional[Tuple[Tuple[int, int], ...]]:
        found_cands: List[Tuple[Tuple[int, int], ...]] = []
        signs = (1,) if only_positive else (1, -1)

        def dfs(start: int, terms: List[Tuple[int, int]], coeff: int) -> None:
            rem = k - len(terms)
            if rem == 0:
                if coeff == target:
                    cand = tuple(sorted(terms))
                    if try_candidate(cand):
                        found_cands.append(cand)
                return
            if len(all_shifts) - start < rem:
                return
            max_abs = sum(1 << s for s in all_shifts[start:start + rem])
            if target > coeff + max_abs or (not only_positive and target < coeff - max_abs):
                stats["pruned_by_interval"] += 1
                stats["pruned_coeff"] += 1
                return
            if only_positive and coeff > target:
                stats["pruned_by_interval"] += 1
                stats["pruned_coeff"] += 1
                return
            for pos in range(start, len(all_shifts)):
                shift = all_shifts[pos]
                left = rem - 1
                if len(all_shifts) - (pos + 1) < left:
                    break
                max_rest = sum(1 << s for s in all_shifts[pos + 1:pos + 1 + left]) if left > 0 else 0
                for sign in signs:
                    new_coeff = coeff + sign * (1 << shift)
                    if target > new_coeff + max_rest or (not only_positive and target < new_coeff - max_rest):
                        stats["pruned_by_interval"] += 1
                        stats["pruned_coeff"] += 1
                        continue
                    if only_positive and new_coeff > target:
                        stats["pruned_by_interval"] += 1
                        stats["pruned_coeff"] += 1
                        continue
                    l_terms = terms + [(shift, sign)]
                    # poda BV16 do parcial sobre x_iv
                    part_iv = interval_eval_terms(l_terms, x_iv)
                    if not part_iv.intersects(FULL_BV16):
                        stats["pruned_by_interval"] += 1
                        stats["pruned_bv16"] += 1
                        continue
                    dfs(pos + 1, l_terms, new_coeff)

        dfs(0, [], 0)
        if not found_cands:
            return None
        return min(found_cands, key=lambda ts: (sum(1 for _, s in ts if s < 0),
                                                tuple(-sh for sh, _ in sorted(ts, reverse=True))))

    found = False
    for k in range(1, max_terms + 1):
        sol = search_exact_k(k, only_positive=True)
        if sol is None and k >= 2:
            sol = search_exact_k(k, only_positive=False)
        if sol is not None:
            solution = sol
            found = True
            break
    elapsed_us = (time.perf_counter_ns() - t0) / 1000.0
    if not found or solution is None:
        out = {"ok": False, "target": target, "expression": "", "terms": [], "mul_ops": 0,
               "shift_add_ops": 0, "pruned_by_interval": stats["pruned_by_interval"],
               "candidates_tested": stats["candidates_tested"],
               "counterexamples": stats["counterexamples"],
               "cegis_iterations": stats["cegis_iterations"],
               "verified_exhaustive": False, "width": width, "max_terms": max_terms,
               "elapsed_us": elapsed_us}
        _SYNTH_CACHE[key] = out
        return dict(out)
    out = {
        "ok": True, "target": target,
        "terms": [[int(s), int(g)] for s, g in solution],
        "expression": _expr_text(solution),
        "mul_ops": 0,
        "shift_add_ops": len(solution),
        "pruned_by_interval": stats["pruned_by_interval"],
        "pruned_coeff": stats["pruned_coeff"],
        "pruned_bv16": stats["pruned_bv16"],
        "candidates_tested": stats["candidates_tested"],
        "counterexamples": stats["counterexamples"],
        "cegis_iterations": stats["cegis_iterations"],
        "verified_exhaustive": True,
        "exhaustive_domain": BV16_VALUES,
        "width": width, "max_terms": max_terms,
        "elapsed_us": elapsed_us,
    }
    _SYNTH_CACHE[key] = out
    return dict(out)


def synthesize_benchmark(targets: Sequence[int] = (7, 37, 45, 100, 255)) -> Dict[str, Any]:
    results = []
    for t in targets:
        r = synthesize_shift_add(t)
        results.append(r)
    return {
        "targets": list(targets),
        "results": results,
        "all_ok": all(r["ok"] and r["verified_exhaustive"] and r["mul_ops"] == 0 for r in results),
        "total_pruned_by_interval": sum(r["pruned_by_interval"] for r in results),
        "total_candidates_tested": sum(r["candidates_tested"] for r in results),
    }


def synthesize_source_hole(source: str, constant: int) -> Dict[str, Any]:
    """Substitui o primeiro `??` de um programa `.ax` pela expressão shift-add de x."""
    syn = synthesize_shift_add(constant)
    expr = syn["expression"]
    if "??" not in source:
        return {"ok": False, "erro": "nenhum buraco ?? encontrado", "source": source}
    return {"ok": bool(syn["ok"]), "expression": expr, "source": source.replace("??", f"({expr})", 1),
            "synthesis": syn}


# ---------------------------------------------------------------------------
# Lentes incrementais Lente<S, V> — 4 leis
# ---------------------------------------------------------------------------
class Lens:
    """Lente bidirecional com aplicação incremental de delta na view."""

    name = "Lens"

    def get(self, source: Any) -> Any:
        raise NotImplementedError

    def put(self, source: Any, view: Any) -> Any:
        raise NotImplementedError

    def apply_delta_view(self, view: Any, delta: Any) -> Any:
        if isinstance(delta, dict) and "add" in delta:
            return view + delta["add"]
        if isinstance(delta, dict) and "set" in delta:
            return delta["set"]
        return view + delta

    def put_delta(self, source: Any, delta: Any) -> Any:
        return self.put(source, self.apply_delta_view(self.get(source), delta))

    def compose(self, other: "Lens") -> "ComposedLens":
        return ComposedLens(self, other)


class FieldLens(Lens):
    name = "FieldLens"

    def __init__(self, field: str) -> None:
        self.field = field

    def get(self, source: Dict[str, Any]) -> Any:
        return source[self.field]

    def put(self, source: Dict[str, Any], view: Any) -> Dict[str, Any]:
        out = dict(source)
        out[self.field] = view
        return out


class NestedLens(Lens):
    name = "NestedLens"

    def __init__(self, outer: str, inner: str) -> None:
        self.outer = outer
        self.inner = inner

    def get(self, source: Dict[str, Any]) -> Any:
        return source[self.outer][self.inner]

    def put(self, source: Dict[str, Any], view: Any) -> Dict[str, Any]:
        out = copy.deepcopy(source)
        out[self.outer][self.inner] = view
        return out


class TupleLens(Lens):
    name = "TupleLens"

    def __init__(self, index: int) -> None:
        self.index = index

    def get(self, source: Tuple[Any, ...]) -> Any:
        return source[self.index]

    def put(self, source: Tuple[Any, ...], view: Any) -> Tuple[Any, ...]:
        out = list(source)
        out[self.index] = view
        return tuple(out)


class ComposedLens(Lens):
    name = "ComposedLens"

    def __init__(self, outer: Lens, inner: Lens) -> None:
        self.outer = outer
        self.inner = inner

    def get(self, source: Any) -> Any:
        return self.inner.get(self.outer.get(source))

    def put(self, source: Any, view: Any) -> Any:
        return self.outer.put(source, self.inner.put(self.outer.get(source), view))

    def apply_delta_view(self, view: Any, delta: Any) -> Any:
        return self.inner.apply_delta_view(view, delta)


def verify_lens_laws(lens: Lens, sources: Sequence[Any], views: Sequence[Any],
                     delta_pairs: Sequence[Tuple[Any, Any]],
                     view_pairs: Sequence[Tuple[Any, Any]]) -> Dict[str, Any]:
    counts = {law: 0 for law in LENS_LAWS}
    checks = 0
    for s in sources:
        # GetPut
        checks += 1
        try:
            if lens.put(s, lens.get(s)) != s:
                counts["GetPut"] += 1
        except Exception:
            counts["GetPut"] += 1
        for v in views:
            # PutGet
            checks += 1
            try:
                if lens.get(lens.put(s, v)) != v:
                    counts["PutGet"] += 1
            except Exception:
                counts["PutGet"] += 1
        for v1, v2 in view_pairs:
            # PutPut
            checks += 1
            try:
                if lens.put(lens.put(s, v1), v2) != lens.put(s, v2):
                    counts["PutPut"] += 1
            except Exception:
                counts["PutPut"] += 1
        for d1, d2 in delta_pairs:
            # Comutatividade ∂Δ
            checks += 1
            try:
                a = lens.put_delta(lens.put_delta(s, d1), d2)
                b = lens.put_delta(lens.put_delta(s, d2), d1)
                if a != b:
                    counts["Comutatividade_dDelta"] += 1
            except Exception:
                counts["Comutatividade_dDelta"] += 1
    return {
        "lens": lens.name,
        "checks": checks,
        "violations": counts,
        "total_violations": int(sum(counts.values())),
        "ok": sum(counts.values()) == 0,
    }


def lentes_benchmark(seed: int = 627, n_sources: int = 80) -> Dict[str, Any]:
    rng = random.Random(seed)
    results: List[Dict[str, Any]] = []
    # FieldLens aditivo
    srcs = [{"x": rng.randrange(-10**6, 10**6), "y": rng.randrange(0, 100)} for _ in range(n_sources)]
    views = [rng.randrange(-10**6, 10**6) for _ in range(8)]
    vpairs = [(rng.randrange(-100, 100), rng.randrange(-100, 100)) for _ in range(6)]
    dpairs = [({"add": rng.randrange(-50, 50)}, {"add": rng.randrange(-50, 50)}) for _ in range(6)]
    results.append(verify_lens_laws(FieldLens("x"), srcs, views, dpairs, vpairs))
    # NestedLens
    srcs2 = [{"cfg": {"timeout": rng.randrange(-1000, 1000)}, "nome": f"n{i}"} for i in range(n_sources)]
    results.append(verify_lens_laws(NestedLens("cfg", "timeout"), srcs2, views, dpairs, vpairs))
    # TupleLens
    srcs3 = [(rng.randrange(-10**5, 10**5), rng.randrange(-10**5, 10**5)) for _ in range(n_sources)]
    results.append(verify_lens_laws(TupleLens(0), srcs3, views, dpairs, vpairs))
    # ComposedLens: FieldLens("cfg") . FieldLens("timeout") via dict aninhado
    srcs4 = [{"cfg": {"timeout": rng.randrange(-1000, 1000)}, "ok": True} for _ in range(n_sources)]
    comp = FieldLens("cfg").compose(FieldLens("timeout"))
    results.append(verify_lens_laws(comp, srcs4, views, dpairs, vpairs))
    return {
        "seed": seed,
        "n_sources": n_sources,
        "laws": list(LENS_LAWS),
        "results": results,
        "total_checks": sum(r["checks"] for r in results),
        "total_violations": sum(r["total_violations"] for r in results),
        "zero_violations": all(r["total_violations"] == 0 for r in results),
    }


__all__ = [
    "Interval", "FULL_BV16", "eval_shift_add", "interval_eval_terms", "synthesize_shift_add",
    "synthesize_benchmark", "synthesize_source_hole", "Lens", "FieldLens", "NestedLens",
    "TupleLens", "ComposedLens", "verify_lens_laws", "lentes_benchmark", "LENS_LAWS",
]

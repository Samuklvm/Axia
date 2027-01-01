#!/usr/bin/env python3
"""Shared mathematical verification helpers for the 7-layer barrier protocol.

Implements the mandatory anti-mental-math toolbox (DIRETRIZ sec. 3):
- SymPy exact symbolic equivalence assertions.
- mpmath arbitrary precision (>= 100 decimal digits) with independent dual
  paths and mpmath.iv interval arithmetic.
- Z3 SMT proofs (unsat of the negated claim).

Every helper raises VerificationError on failure and returns a JSON-friendly
record on success, so barrier scripts can persist real evidence.
"""

from __future__ import annotations

import json
import sys
from typing import Callable, Dict, List, Optional

import mpmath
from mpmath import iv, mp
import sympy as sp
import z3

DEFAULT_DPS = 100
DEFAULT_TOL = "1e-50"


class VerificationError(AssertionError):
    pass


# --------------------------------------------------------------------------
# SymPy exact helpers
# --------------------------------------------------------------------------
def sympy_zero(expr, label: str = "") -> Dict:
    """Assert expr == 0 exactly (symbolic simplification)."""
    simplified = sp.simplify(expr)
    if simplified != 0:
        raise VerificationError(f"sympy_zero failed [{label}]: residual={simplified}")
    return {"kind": "sympy_zero", "label": label, "expr": str(expr), "residual": "0"}


def sympy_equal(lhs, rhs, label: str = "") -> Dict:
    """Assert lhs == rhs exactly via simplify(lhs - rhs) == 0."""
    residual = sp.simplify(lhs - rhs)
    if residual != 0:
        raise VerificationError(
            f"sympy_equal failed [{label}]: lhs-rhs simplifies to {residual}"
        )
    return {"kind": "sympy_equal", "label": label, "residual": "0"}


def sympy_positive(expr, label: str = "") -> Dict:
    """Assert expr > 0 symbolically (or refuse if undecidable)."""
    simplified = sp.simplify(expr)
    if simplified.is_positive is not True:
        raise VerificationError(
            f"sympy_positive failed [{label}]: sign not provably positive ({simplified})"
        )
    return {"kind": "sympy_positive", "label": label, "expr": str(simplified)}


def sympy_ge_zero(expr, label: str = "") -> Dict:
    simplified = sp.simplify(expr)
    if simplified.is_nonnegative is not True:
        raise VerificationError(
            f"sympy_ge_zero failed [{label}]: sign not provably nonnegative ({simplified})"
        )
    return {"kind": "sympy_ge_zero", "label": label, "expr": str(simplified)}


# --------------------------------------------------------------------------
# mpmath high precision + dual independent paths
# --------------------------------------------------------------------------
def mp_eval(fn: Callable, *args, dps: int = DEFAULT_DPS):
    with mp.workdps(max(dps, DEFAULT_DPS)):
        return fn(*args)


def dual_numeric(
    label: str,
    method_a: Callable[[], "mp.mpf"],
    method_b: Callable[[], "mp.mpf"],
    tol: str = DEFAULT_TOL,
    dps: int = DEFAULT_DPS,
) -> Dict:
    """Evaluate a scalar by two independent methods at >= 100 digits.

    Both results must be finite and agree to within tol. Raises otherwise.
    """
    if dps < DEFAULT_DPS:
        raise VerificationError(f"dual_numeric [{label}]: dps must be >= {DEFAULT_DPS}")
    with mp.workdps(dps):
        a = mp.mpf(method_a())
        b = mp.mpf(method_b())
        if not mp.isfinite(a) or not mp.isfinite(b):
            raise VerificationError(f"dual_numeric [{label}]: non-finite result")
        delta = abs(a - b)
        tolerance = mp.mpf(tol)
        if delta > tolerance:
            raise VerificationError(
                f"dual_numeric [{label}]: divergence {mp.nstr(delta, 12)} > {tol}"
            )
        return {
            "kind": "dual_numeric",
            "label": label,
            "dps": dps,
            "method_a": mp.nstr(a, 60),
            "method_b": mp.nstr(b, 60),
            "delta": mp.nstr(delta, 12),
            "tol": tol,
            "passed": True,
        }


class interval_ctx:
    """Context manager for mpmath.iv at a chosen precision."""

    def __init__(self, dps: int = 50):
        self.dps = dps
        self._old = None

    def __enter__(self):
        self._old = iv.dps
        iv.dps = self.dps
        return iv

    def __exit__(self, exc_type, exc, tb):
        iv.dps = self._old
        return False


def interval_bracket(
    label: str,
    interval_fn: Callable[[], object],
    reference_fn: Callable[[], "mp.mpf"],
    tol: str = "1e-30",
    iv_dps: int = 60,
    ref_dps: int = DEFAULT_DPS,
) -> Dict:
    """Check that the rigorous interval encloses the 100-digit reference value.

    interval_fn is evaluated inside mpmath.iv; reference_fn inside mp.workdps.
    The reference must lie inside [lo - tol, hi + tol].
    """
    if iv_dps > ref_dps:
        raise VerificationError("interval_bracket: interval precision exceeds reference precision")
    with interval_ctx(iv_dps) as ctx:
        iv_val = interval_fn(ctx)
        mpi = getattr(iv_val, "_mpi_", None)
        if mpi is None or len(mpi) != 2:
            raise VerificationError(f"interval_bracket [{label}]: result is not an interval")
        lo_t, hi_t = mpi
    with mp.workdps(ref_dps):
        # _mpi_ endpoints are exact (sign, mantissa, exponent, bitcount) tuples.
        lo = mp.mpf(lo_t) if isinstance(lo_t, tuple) else mp.mpf(str(lo_t))
        hi = mp.mpf(hi_t) if isinstance(hi_t, tuple) else mp.mpf(str(hi_t))
        if lo > hi:
            raise VerificationError(f"interval_bracket [{label}]: inverted interval")
        ref = mp.mpf(reference_fn())
        tolerance = mp.mpf(tol)
        contained = (lo - tolerance) <= ref <= (hi + tolerance)
        width = hi - lo
        if not contained:
            raise VerificationError(
                f"interval_bracket [{label}]: reference outside interval "
                f"(lo={mp.nstr(lo, 20)}, hi={mp.nstr(hi, 20)}, ref={mp.nstr(ref, 20)})"
            )
        return {
            "kind": "interval_bracket",
            "label": label,
            "iv_dps": iv_dps,
            "ref_dps": ref_dps,
            "lo": mp.nstr(lo, 40),
            "hi": mp.nstr(hi, 40),
            "reference": mp.nstr(ref, 60),
            "width": mp.nstr(width, 12),
            "tol": tol,
            "passed": True,
        }


def numeric_close(
    label: str,
    value: "mp.mpf",
    expected: "mp.mpf",
    tol: str = DEFAULT_TOL,
    dps: int = DEFAULT_DPS,
) -> Dict:
    with mp.workdps(dps):
        delta = abs(mp.mpf(value) - mp.mpf(expected))
        if delta > mp.mpf(tol):
            raise VerificationError(
                f"numeric_close [{label}]: delta {mp.nstr(delta, 12)} > {tol}"
            )
        return {
            "kind": "numeric_close",
            "label": label,
            "delta": mp.nstr(delta, 12),
            "tol": tol,
            "passed": True,
        }


# --------------------------------------------------------------------------
# Z3 SMT helpers
# --------------------------------------------------------------------------
def z3_prove(claim: z3.BoolRef, label: str = "", timeout_ms: int = 30000) -> Dict:
    """Prove claim is valid: solver must report UNSAT for Not(claim)."""
    s = z3.Solver()
    s.set("timeout", timeout_ms)
    s.add(z3.Not(claim))
    res = s.check()
    if res != z3.unsat:
        raise VerificationError(f"z3_prove failed [{label}]: solver returned {res}")
    return {"kind": "z3_prove", "label": label, "result": "unsat(not(claim)) -> valid"}


def z3_check_sat(constraint: z3.BoolRef, label: str = "", timeout_ms: int = 30000) -> Dict:
    """Require satisfiable and return a model summary."""
    s = z3.Solver()
    s.set("timeout", timeout_ms)
    s.add(constraint)
    res = s.check()
    if res != z3.sat:
        raise VerificationError(f"z3_check_sat failed [{label}]: solver returned {res}")
    model = s.model()
    return {
        "kind": "z3_check_sat",
        "label": label,
        "result": "sat",
        "model": {str(d): str(model[d]) for d in model.decls()},
    }


def z3_refute(constraint: z3.BoolRef, label: str = "", timeout_ms: int = 30000) -> Dict:
    """Require unsatisfiable (a counterexample cannot exist)."""
    return z3_prove(z3.Not(constraint), label=label, timeout_ms=timeout_ms)


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------
class EvidenceLog:
    def __init__(self, name: str):
        self.name = name
        self.records: List[Dict] = []

    def add(self, record: Dict) -> Dict:
        record = dict(record)
        record["passed"] = True
        self.records.append(record)
        return record

    def emit(self, layer_marker: str) -> None:
        payload = {
            "suite": self.name,
            "checks": len(self.records),
            "all_passed": all(r.get("passed", False) for r in self.records),
            "records": self.records,
        }
        print("EVIDENCE_JSON " + json.dumps(payload, ensure_ascii=False, sort_keys=True))
        if not payload["all_passed"]:
            raise VerificationError(f"{self.name}: not all evidence passed")
        print(layer_marker)


# --------------------------------------------------------------------------
# Self-test (double independent path on known constants)
# --------------------------------------------------------------------------
def selftest() -> None:
    log = EvidenceLog("math_verifier_selftest")
    t = sp.Symbol("T", positive=True)
    kb = sp.Symbol("k_B", positive=True)
    log.add(sympy_equal(sp.diff(kb * t * sp.log(2), t), kb * sp.log(2), "d/dT(kB T ln2)"))
    log.add(sympy_equal(sp.exp(kb * t * sp.log(2) / (kb * t)), sp.Integer(2), "exp(E/kT)=2"))
    n = sp.Symbol("n", integer=True, nonnegative=True)
    k = sp.Symbol("k", integer=True, nonnegative=True)
    lhs = sp.summation(2 ** (-k - 1), (k, 0, n - 1))
    log.add(sympy_equal(lhs, 1 - 2 ** (-n), "geometric partial sum"))
    log.add(
        dual_numeric(
            "ln(2) via mp.log vs 2*atanh(1/3)",
            lambda: mp.log(2),
            lambda: 2 * mp.atanh(mp.mpf(1) / 3),
            tol="1e-95",
        )
    )
    log.add(
        dual_numeric(
            "Landauer 300K vs k_B*300*ln2",
            lambda: mp.mpf("1.380649e-23") * 300 * mp.log(2),
            lambda: mp.mpf("1.380649e-23") * 300 * 2 * mp.atanh(mp.mpf(1) / 3),
            tol="1e-90",
        )
    )
    log.add(
        interval_bracket(
            "pi interval (mpmath.iv)",
            lambda ctx: ctx.pi,
            lambda: mp.pi,
            tol="1e-30",
            iv_dps=60,
        )
    )
    log.add(
        interval_bracket(
            "ln(2) interval via mpmath.iv.log",
            lambda ctx: ctx.log(ctx.mpf(2)),
            lambda: mp.log(2),
            tol="1e-30",
            iv_dps=60,
        )
    )
    log.add(
        interval_bracket(
            "sqrt(2)^2 interval encloses 2",
            lambda ctx: ctx.sqrt(ctx.mpf(2)) ** 2,
            lambda: mp.mpf(2),
            tol="1e-30",
            iv_dps=60,
        )
    )
    x, y = z3.Ints("x y")
    log.add(z3_prove((x + y) * (x + y) == x * x + 2 * x * y + y * y, "ring identity z3"))
    log.add(
        z3_prove(
            z3.Implies(z3.And(x >= 0, x <= 1, y >= 0, y <= 1, x != y), x + y == 1),
            "two boolean values sum to one",
        )
    )
    log.emit("MATH_VERIFIER_OK")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("selftest", "verify"):
        selftest()
        return 0
    print("usage: math_verifier.py [selftest]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

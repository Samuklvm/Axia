#!/usr/bin/env python3
"""B-0024 L2 — symbolic verification (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402

SYMBOLS = {'file_gb': 'positive', 'slc_gb': 'positive', 'boost_mb': 'positive', 'tlc_mb': 'positive', 'slc_axia_gb': 'positive'}
OUTPUTS = [('tempo_boost_s', 'slc_gb * 1000 / boost_mb'), ('tempo_tlc_s', '(file_gb - slc_gb) * 1000 / tlc_mb'), ('tempo_total_s', 'slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb'), ('taxa_media_mb', 'file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb) * 1000'), ('queda', '(file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb) * 1000) / boost_mb'), ('taxa_axia_mb', 'file_gb / (slc_axia_gb * 1000 / boost_mb + (file_gb - slc_axia_gb) * 1000 / tlc_mb) * 1000'), ('ganho_axia', '(file_gb / (slc_axia_gb * 1000 / boost_mb + (file_gb - slc_axia_gb) * 1000 / tlc_mb)) / (file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb))')]
EQS = [['slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb', 'tempo_total_s', 'tempo total = fase boost + fase TLC']]
GT = []
GE = []
Z3CLAIMS = [{'lhs': 'file_gb / (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb) * 1000 * (slc_gb * 1000 / boost_mb + (file_gb - slc_gb) * 1000 / tlc_mb)', 'rhs': 'file_gb * 1000', 'rel': '==', 'label': 'Z3: taxa média recupera tamanho do arquivo'}]


def build_syms():
    out = {}
    for name, kind in SYMBOLS.items():
        kw = {}
        if kind == "positive":
            kw["positive"] = True
        elif kind == "nonneg":
            kw["nonnegative"] = True
        elif kind == "integer":
            kw["integer"] = True
        elif kind == "positive_integer":
            kw["positive"] = True
            kw["integer"] = True
        out[name] = sp.Symbol(name, **kw)
    return out


def to_z3(expr, syms):
    if isinstance(expr, sp.Integer):
        return z3.RealVal(int(expr))
    if isinstance(expr, sp.Rational):
        return z3.RealVal(int(expr.p)) / z3.RealVal(int(expr.q))
    if isinstance(expr, sp.Symbol):
        return z3.Real(expr.name)
    if isinstance(expr, sp.Add):
        args = [to_z3(a, syms) for a in expr.args]
        r = args[0]
        for a in args[1:]:
            r = r + a
        return r
    if isinstance(expr, sp.Mul):
        args = [to_z3(a, syms) for a in expr.args]
        r = args[0]
        for a in args[1:]:
            r = r * a
        return r
    if isinstance(expr, sp.Pow):
        base, exp = expr.as_base_exp()
        if exp.is_Integer:
            k = int(exp)
            b = to_z3(base, syms)
            if k == 0:
                return z3.RealVal(1)
            if k > 0:
                r = b
                for _ in range(k - 1):
                    r = r * b
                return r
            p = b
            for _ in range(-k - 1):
                p = p * b
            return z3.RealVal(1) / p
        raise ValueError(f"unsupported z3 pow {expr}")
    if isinstance(expr, sp.Abs):
        a = to_z3(expr.args[0], syms)
        return z3.If(a >= 0, a, -a)
    if isinstance(expr, sp.Min):
        vals = [to_z3(a, syms) for a in expr.args]
        r = vals[0]
        for v in vals[1:]:
            r = z3.If(v < r, v, r)
        return r
    if isinstance(expr, sp.Max):
        vals = [to_z3(a, syms) for a in expr.args]
        r = vals[0]
        for v in vals[1:]:
            r = z3.If(v > r, v, r)
        return r
    raise ValueError(f"unsupported z3 expr {expr} ({type(expr).__name__})")


def main():
    log = mv.EvidenceLog("B-0024:L2_symbolic")
    syms = build_syms()
    local_map = dict(syms)
    local_map["min"] = sp.Min
    local_map["max"] = sp.Max
    local_map["abs"] = sp.Abs
    parsed = {}

    def parse(e):
        if e not in parsed:
            parsed[e] = sp.sympify(e, locals=local_map, rational=True)
        return parsed[e]

    for name, expr in OUTPUTS:
        local_map[name] = sp.sympify(expr, locals=local_map, rational=True)

    for lhs, rhs, label in EQS:
        log.add(mv.sympy_equal(parse(lhs), parse(rhs), label))
    for expr, label in GT:
        log.add(mv.sympy_positive(parse(expr), label))
    for expr, label in GE:
        log.add(mv.sympy_ge_zero(parse(expr), label))

    assumptions = []
    for name, kind in SYMBOLS.items():
        z = z3.Real(name)
        if kind == "positive":
            assumptions.append(z > 0)
        elif kind == "nonneg":
            assumptions.append(z >= 0)
        elif kind == "positive_integer":
            assumptions.append(z >= 1)
    for claim in Z3CLAIMS:
        lhs = parse(claim["lhs"])
        rhs = parse(claim["rhs"])
        a, b = to_z3(lhs, syms), to_z3(rhs, syms)
        rel = claim["rel"]
        if rel == "==":
            c = a == b
        elif rel == "<=":
            c = a <= b
        elif rel == ">=":
            c = a >= b
        elif rel == "<":
            c = a < b
        elif rel == ">":
            c = a > b
        else:
            raise ValueError(rel)
        body = z3.Implies(z3.And(*assumptions), c) if assumptions else c
        log.add(mv.z3_prove(body, claim["label"]))
        log.add({"kind": "z3_identity", "label": claim["label"], "sympy": str(lhs - rhs)})
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()

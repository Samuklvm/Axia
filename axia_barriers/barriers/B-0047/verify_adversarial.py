#!/usr/bin/env python3
"""B-0047 L4 — adversarial red-team for slab AABB and BVH traversal (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270447


def slab(ox, oy, oz, dx, dy, dz, bx):
    minx, maxx, miny, maxy, minz, maxz = bx
    tmin = -1000000000.0
    tmax = 1000000000.0
    if dx == 0.0:
        if ox < minx or ox > maxx:
            return -1.0
    else:
        t1 = (minx - ox) / dx
        t2 = (maxx - ox) / dx
        if t1 > t2:
            t1, t2 = t2, t1
        if t1 > tmin:
            tmin = t1
        if t2 < tmax:
            tmax = t2
    if dy == 0.0:
        if oy < miny or oy > maxy:
            return -1.0
    else:
        t1 = (miny - oy) / dy
        t2 = (maxy - oy) / dy
        if t1 > t2:
            t1, t2 = t2, t1
        if t1 > tmin:
            tmin = t1
        if t2 < tmax:
            tmax = t2
    if dz == 0.0:
        if oz < minz or oz > maxz:
            return -1.0
    else:
        t1 = (minz - oz) / dz
        t2 = (maxz - oz) / dz
        if t1 > t2:
            t1, t2 = t2, t1
        if t1 > tmin:
            tmin = t1
        if t2 < tmax:
            tmax = t2
    if tmax < tmin or tmax < 0.0:
        return -1.0
    return tmin if tmin > 0.0 else 0.0


def ref_slab(ox, oy, oz, dx, dy, dz, bx):
    tmin = -1000000000.0
    tmax = 1000000000.0
    for o, d, mn, mx in (
        (ox, dx, bx[0], bx[1]),
        (oy, dy, bx[2], bx[3]),
        (oz, dz, bx[4], bx[5]),
    ):
        if d == 0.0:
            if o < mn or o > mx:
                return -1.0
            continue
        inv = 1.0 / d
        ta = (mn - o) * inv
        tb = (mx - o) * inv
        lo = ta if ta < tb else tb
        hi = tb if ta < tb else ta
        if lo > tmin:
            tmin = lo
        if hi < tmax:
            tmax = hi
        if tmax < tmin:
            return -1.0
    if tmax < 0.0:
        return -1.0
    return tmin if tmin > 0.0 else 0.0


def build_bvh(boxes, block):
    leaves = len(boxes) // block
    nodes = []
    for l in range(leaves):
        p0 = l * block
        b0 = boxes[p0]
        mnx, mxx, mny, mxy, mnz, mxz = b0
        for p in range(p0 + 1, p0 + block):
            bx = boxes[p]
            mnx = min(mnx, bx[0])
            mxx = max(mxx, bx[1])
            mny = min(mny, bx[2])
            mxy = max(mxy, bx[3])
            mnz = min(mnz, bx[4])
            mxz = max(mxz, bx[5])
        nodes.append(((mnx, mxx, mny, mxy, mnz, mxz), -1, -1, p0, block))
    level = list(range(leaves))
    while len(level) > 1:
        new_level = []
        for k in range(0, len(level), 2):
            l = level[k]
            r = level[k + 1]
            a = nodes[l][0]
            b = nodes[r][0]
            bounds = (min(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]),
                      max(a[3], b[3]), min(a[4], b[4]), max(a[5], b[5]))
            nodes.append((bounds, l, r, -1, 0))
            new_level.append(len(nodes) - 1)
        level = new_level
    return nodes, level[0]


def main():
    log = mv.EvidenceLog("B-0047:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        cx = [rng.uniform(-15.0, 15.0) for _ in range(3)]
        h = [rng.uniform(0.2, 3.5) for _ in range(3)]
        bx = (
            cx[0] - h[0], cx[0] + h[0],
            cx[1] - h[1], cx[1] + h[1],
            cx[2] - h[2], cx[2] + h[2],
        )
        o = [rng.uniform(-25.0, 25.0) for _ in range(3)]
        d = [0.0 if rng.random() < 0.25 else rng.uniform(-5.0, 5.0) for _ in range(3)]
        if d == [0.0, 0.0, 0.0]:
            d[0] = 1.0
        t = slab(o[0], o[1], o[2], d[0], d[1], d[2], bx)
        tr = ref_slab(o[0], o[1], o[2], d[0], d[1], d[2], bx)
        if (t < 0.0) != (tr < 0.0):
            raise mv.VerificationError(f"slab e referencia discordam: {t} vs {tr}")
        if t >= 0.0:
            if abs(t - tr) > 1e-8 * (1.0 + abs(t)):
                raise mv.VerificationError("diferenca numerica grande entre slab e referencia")
            p = [o[k] + t * d[k] for k in range(3)]
            tol = 1e-7
            for k in range(3):
                lo = bx[2 * k]
                hi = bx[2 * k + 1]
                if p[k] < lo - tol or p[k] > hi + tol:
                    raise mv.VerificationError("ponto de interseccao fora da caixa")
            if t > 0.0:
                dist_face = min(
                    min(abs(p[k] - bx[2 * k]), abs(p[k] - bx[2 * k + 1]))
                    for k in range(3)
                )
                if dist_face > 1e-6 * (1.0 + max(h)):
                    raise mv.VerificationError("ponto de entrada nao esta em face da AABB")
        else:
            # Independent separation certificate for a miss.
            sep = False
            for k in range(3):
                lo, hi = bx[2 * k], bx[2 * k + 1]
                if d[k] == 0.0:
                    if o[k] < lo or o[k] > hi:
                        sep = True
                else:
                    ta = (lo - o[k]) / d[k]
                    tb = (hi - o[k]) / d[k]
                    if ta > tb:
                        ta, tb = tb, ta
                    if tb < 0.0 or tb < ta:
                        sep = True
            if not sep:
                # Recompute global tmin/tmax for the certificate.
                tmin = -1000000000.0
                tmax = 1000000000.0
                for k in range(3):
                    lo, hi = bx[2 * k], bx[2 * k + 1]
                    if d[k] == 0.0:
                        if o[k] < lo or o[k] > hi:
                            sep = True
                        continue
                    ta = (lo - o[k]) / d[k]
                    tb = (hi - o[k]) / d[k]
                    if ta > tb:
                        ta, tb = tb, ta
                    tmin = max(tmin, ta)
                    tmax = min(tmax, tb)
                if tmax < 0.0 or tmax < tmin:
                    sep = True
            if not sep:
                raise mv.VerificationError("miss sem eixo separador")
    log.add({
        "kind": "fuzz_slab",
        "label": f"{cases} casos aleatorios AABB/raio (direcoes zero e negativas): slab == referencia, ponto na face, certificado de separacao",
        "seed": SEED,
        "passed": True,
    })

    scenes = 200
    for _ in range(scenes):
        nbox = rng.choice([8, 16])
        block = 2
        boxes = []
        for _p in range(nbox):
            c = [rng.uniform(-5.0, 5.0) for _ in range(3)]
            h = [rng.uniform(0.2, 1.4) for _ in range(3)]
            boxes.append((c[0] - h[0], c[0] + h[0], c[1] - h[1], c[1] + h[1],
                          c[2] - h[2], c[2] + h[2]))
        nodes, root = build_bvh(boxes, block)

        def test_node(no, tx, ty, best, counter):
            bx = nodes[no][0]
            tn = slab(0.0, 0.0, 0.0, tx, ty, 10.0, bx)
            counter[0] += 1
            if tn < 0.0 or tn >= best:
                return best
            left = nodes[no][1]
            if left < 0:
                m = best
                start = nodes[no][3]
                for k in range(nodes[no][4]):
                    p = start + k
                    tp = slab(0.0, 0.0, 0.0, tx, ty, 10.0, boxes[p])
                    counter[0] += 1
                    if 0.0 <= tp < m:
                        m = tp
                return m
            m1 = test_node(left, tx, ty, best, counter)
            return test_node(nodes[no][2], tx, ty, m1, counter)

        for _r in range(16):
            tx = rng.uniform(-8.0, 8.0)
            ty = rng.uniform(-8.0, 8.0)
            best_b = 1000000000.0
            for bx in boxes:
                t = slab(0.0, 0.0, 0.0, tx, ty, 10.0, bx)
                if 0.0 <= t < best_b:
                    best_b = t
            counter = [0]
            best_v = test_node(root, tx, ty, 1000000000.0, counter)
            if best_b == 1000000000.0:
                if best_v != 1000000000.0:
                    raise mv.VerificationError("BVH acertou onde forca bruta errou")
            elif abs(best_b - best_v) > 1e-12 * (1.0 + abs(best_b)):
                raise mv.VerificationError("BVH divergiu da forca bruta em mini-cena")
            if not (0 < counter[0] <= (2 * (nbox // block) - 1 + nbox)):
                raise mv.VerificationError("contagem de testes BVH fora do limite")
    log.add({
        "kind": "fuzz_bvh",
        "label": f"{scenes} mini-cenas aleatorias (8/16 caixas, 16 raios): BVH e forca bruta coincidem, contagem de testes limitada",
        "seed": SEED,
        "passed": True,
    })

    # Explicit zero-direction and grazing/reverse boundaries.
    unit = (0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
    if slab(-1.0, 0.5, 0.5, 1.0, 0.0, 0.0, unit) != 1.0:
        raise mv.VerificationError("raio +x com direcoes zero falhou")
    if slab(-1.0, 2.0, 0.5, 1.0, 0.0, 0.0, unit) >= 0.0:
        raise mv.VerificationError("raio paralelo fora deveria errar")
    if slab(0.5, 0.5, 0.5, 0.0, 1.0, 0.0, unit) != 0.0:
        raise mv.VerificationError("origem dentro deveria retornar 0")
    grazing = (1.0, 2.0, 0.0, 1.0, 0.0, 1.0)
    if slab(0.0, 0.0, 0.0, 1.0, 0.0, 0.0, grazing) != 1.0:
        raise mv.VerificationError("tocamento de fronteira deveria acertar")
    neg = (-2.0, -1.0, 0.0, 1.0, 0.0, 1.0)
    if slab(0.0, 0.5, 0.5, -1.0, 0.0, 0.0, neg) != 1.0:
        raise mv.VerificationError("direcao negativa falhou")
    if slab(-0.5, 0.5, 0.5, -1.0, 0.0, 0.0, unit) >= 0.0:
        raise mv.VerificationError("raio apontando para longe deveria errar")
    log.add({
        "kind": "boundaries",
        "label": "fronteiras: direcoes zero, origem dentro (t=0), paralelo fora, toque tangente, direcao negativa e raio para longe",
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()

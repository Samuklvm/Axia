#!/usr/bin/env python3
"""B-0047 L3 — mpmath >=100 dps geometry + BVH + interval + pinned Axia bits."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "speedup": 4620766689966850591,
    "soma_t": 4650419863072040631,
    "media_t": 4607720933098283987,
    "speedup_mec": 4616290797277540064,
    "soma_mec": 4639763320483725801,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def inter_mp(ox, oy, oz, dx, dy, dz, bx):
    minx, maxx, miny, maxy, minz, maxz = bx
    tmin = mp.mpf(-10) ** 9
    tmax = mp.mpf(10) ** 9
    for o, d, mn, mx in ((ox, dx, minx, maxx), (oy, dy, miny, maxy), (oz, dz, minz, maxz)):
        if d == 0:
            if o < mn or o > mx:
                return None
        else:
            t1 = (mn - o) / d
            t2 = (mx - o) / d
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > tmin:
                tmin = t1
            if t2 < tmax:
                tmax = t2
    if tmax < tmin or tmax < 0:
        return None
    return tmin if tmin > 0 else mp.mpf(0)


def build_scene(n, grid, center):
    boxes = []
    for p in range(n):
        gx = p // grid
        gy = p % grid
        cx = mp.mpf(gx * 2 - center)
        cy = mp.mpf(gy * 2 - center)
        cz = mp.mpf(10 + ((p * 7) % 5) * 2)
        h = mp.mpf("0.9")
        boxes.append((cx - h, cx + h, cy - h, cy + h, cz - h, cz + h))
    return boxes


def brute_geometry(n, grid, ray, center):
    boxes = build_scene(n, grid, center)
    origin = mp.mpf("-15.5") if ray == 32 else mp.mpf("-7.5")
    vals = []
    brute_tests = 0
    hits = 0
    for iy in range(ray):
        for ix in range(ray):
            tx = origin + ix
            ty = origin + iy
            best = None
            for bx in boxes:
                brute_tests += 1
                t = inter_mp(mp.mpf(0), mp.mpf(0), mp.mpf(0), tx, ty, mp.mpf(10), bx)
                if t is not None and (best is None or t < best):
                    best = t
            if best is not None:
                hits += 1
                vals.append(best)
    return boxes, brute_tests, hits, vals


def build_bvh_mp(boxes, block):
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


def bvh_geometry(boxes, block, ray, center):
    nodes, root = build_bvh_mp(boxes, block)
    origin = mp.mpf("-15.5") if ray == 32 else mp.mpf("-7.5")

    def test_node(no, tx, ty, best, counter):
        bx = nodes[no][0]
        tn = inter_mp(mp.mpf(0), mp.mpf(0), mp.mpf(0), tx, ty, mp.mpf(10), bx)
        counter[0] += 1
        if tn is None or tn >= best:
            return best
        left = nodes[no][1]
        if left < 0:
            start = nodes[no][3]
            count = nodes[no][4]
            m = best
            for k in range(count):
                p = start + k
                tp = inter_mp(mp.mpf(0), mp.mpf(0), mp.mpf(0), tx, ty, mp.mpf(10), boxes[p])
                counter[0] += 1
                if tp is not None and tp < m:
                    m = tp
            return m
        m1 = test_node(left, tx, ty, best, counter)
        return test_node(nodes[no][2], tx, ty, m1, counter)

    total_tests = 0
    vals = []
    hits = 0
    for iy in range(ray):
        for ix in range(ray):
            tx = origin + ix
            ty = origin + iy
            counter = [0]
            best = test_node(root, tx, ty, mp.mpf(10) ** 9, counter)
            total_tests += counter[0]
            if best < mp.mpf(10) ** 9:
                hits += 1
                vals.append(best)
    return nodes, root, total_tests, hits, vals


def main():
    log = mv.EvidenceLog("B-0047:L3_numeric")
    with mp.workdps(100):
        boxes1, brute1, hits1, vals1 = brute_geometry(256, 16, 32, 15)
        nodes1, root1, bvh1, bvh_hits1, vals1_bvh = bvh_geometry(boxes1, 8, 32, 15)
        boxes2, brute2, hits2, vals2 = brute_geometry(64, 8, 16, 7)
        nodes2, root2, bvh2, bvh_hits2, vals2_bvh = bvh_geometry(boxes2, 4, 16, 7)
        if len(nodes1) != 63 or root1 != 62 or len(nodes2) != 31 or root2 != 30:
            raise mv.VerificationError("estrutura BVH inesperada")
        if hits1 != 732 or hits2 != 138:
            raise mv.VerificationError("hits inesperados")
        if brute1 != 262144 or bvh1 != 32242 or brute2 != 16384 or bvh2 != 4006:
            raise mv.VerificationError("contagens de testes inesperadas")
        if vals1 != vals1_bvh or vals2 != vals2_bvh:
            raise mv.VerificationError("BVH diverge da forca bruta em 100 digitos")
        soma1 = mp.fsum(vals1)
        soma2 = mp.fsum(vals2)
        media1 = soma1 / hits1
        media2 = soma2 / hits2
        refs = {
            "speedup": mp.mpf(brute1) / bvh1,
            "soma_t": soma1,
            "media_t": media1,
            "speedup_mec": mp.mpf(brute2) / bvh2,
            "soma_mec": soma2,
        }
        naive1 = mp.mpf(0)
        for v in vals1:
            naive1 += v
        naive2 = mp.mpf(0)
        for v in vals2:
            naive2 += v
        log.add(mv.dual_numeric(
            "soma_t fsum vs soma sequencial 100 dps",
            lambda: soma1,
            lambda: naive1,
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "speedup 262144/32242 vs 131072/16121",
            lambda: mp.mpf(262144) / 32242,
            lambda: mp.mpf(131072) / 16121,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "media_t soma/hits vs fsum(vals)/732",
            lambda: soma1 / hits1,
            lambda: mp.fsum(vals1) / 732,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "soma_mec fsum vs sequencial 100 dps",
            lambda: soma2,
            lambda: naive2,
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "speedup_mec 16384/4006 vs 8192/2003",
            lambda: mp.mpf(16384) / 4006,
            lambda: mp.mpf(8192) / 2003,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "speedup 131072/16121 em intervalo",
            lambda ctx: ctx.mpf(131072) / ctx.mpf(16121),
            lambda: refs["speedup"],
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "speedup_mec 8192/2003 em intervalo",
            lambda ctx: ctx.mpf(8192) / ctx.mpf(2003),
            lambda: refs["speedup_mec"],
            tol="1e-30", iv_dps=60,
        ))
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({
            "kind": "axia_f64_bits",
            "label": "bits f64 do teste e do mecanismo Axia conferem com geometria de 100 digitos",
            "rel_errors": rel,
            "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()

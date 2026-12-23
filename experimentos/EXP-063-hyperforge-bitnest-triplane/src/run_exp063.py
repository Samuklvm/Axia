"""EXP-063 — TYUC19 SparseStack (4,4) 1-Passagem + BitNest Tri-Plane Bijetivo (0.0 ULP)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_forge import hyper_forge as HF

OUT_DIR = Path(__file__).resolve().parents[1] / "resultados" / "run_01"


def run_exp063(write_outputs: bool = True) -> Dict[str, Any]:
    rng = np.random.default_rng(0x41584941)
    n_rows, bpr = 128, 64
    lo = np.clip(np.abs(rng.normal(0, 1.5, size=(n_rows, bpr * 16))).astype(np.int32), 0, 7).astype(np.uint8)
    hi = np.clip(np.abs(rng.normal(0, 1.5, size=(n_rows, bpr * 16))).astype(np.int32), 0, 7).astype(np.uint8)
    packed = np.ascontiguousarray(
        ((lo | (rng.integers(0, 2, size=lo.shape, dtype=np.uint8) << 3)) |
         ((hi | (rng.integers(0, 2, size=hi.shape, dtype=np.uint8) << 3)) << 4)).astype(np.uint8)
    )
    # Injeta -0.0 literal (0x8) para provar preservacao bit-exata
    packed[0, 0] = 0x88
    packed[7, 3] = 0x08
    e8m0 = np.ascontiguousarray(rng.integers(120, 126, size=(n_rows, bpr), dtype=np.uint8))

    # 1) TYUC19 3-Sketch SparseStack (4,4) em passagem unica (0 MUL)
    sh = HF.shuffle_and_sketch_avx2(packed, e8m0, r_sketch=128, seed=0x41584941, compute_sketch=True)
    rec_u_p, rec_u_e = HF.unshuffle_avx2(sh)
    unshuffle_exact = bool(np.array_equal(rec_u_p, packed) and np.array_equal(rec_u_e, e8m0))

    # 2) BitNest Tri-Plane (Plane-0 + Plane-1 cos >= 0.980; Plane-0+1+2 == Original 0.0 ULP)
    tri = HF.bitnest_triplane_encode(packed, e8m0)
    p01_p, p01_e = HF.bitnest_triplane_decode(tri, include_plane2=False)
    v_orig = HF.mxfp4_to_f32_eval(packed, e8m0)
    v_p01 = HF.mxfp4_to_f32_eval(p01_p, p01_e)
    cos_p01 = float(np.dot(v_orig, v_p01) / (np.linalg.norm(v_orig) * np.linalg.norm(v_p01) + 1e-12))

    p012_p, p012_e = HF.bitnest_triplane_decode(tri, include_plane2=True)
    sha_orig = hashlib.sha256(packed.tobytes() + e8m0.tobytes()).hexdigest()
    sha_rec = hashlib.sha256(p012_p.tobytes() + p012_e.tobytes()).hexdigest()
    sha_exact = (sha_orig == sha_rec)
    v_p012 = HF.mxfp4_to_f32_eval(p012_p, p012_e)
    max_ulp_diff = float(np.max(np.abs(v_orig - v_p012)))
    negzero_ok = bool(p012_p[0] == 0x88 and p012_p.reshape(n_rows, bpr * 16)[7, 3] == 0x08)

    ok = bool(unshuffle_exact and cos_p01 >= 0.980 and sha_exact and max_ulp_diff == 0.0 and negzero_ok)
    res = {
        "experimento": "EXP-063",
        "ok": ok,
        "sketch_shape": list(sh["ay_f32"].shape),
        "unshuffle_bit_exact": unshuffle_exact,
        "cos_plane0_plus_plane1": round(cos_p01, 6),
        "plane012_sha256_orig": sha_orig,
        "plane012_sha256_rec": sha_rec,
        "plane012_zero_divergent_bits": sha_exact,
        "max_ulp_diff": max_ulp_diff,
        "negzero_literal_preserved": negzero_ok,
    }
    if write_outputs:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "resultado_exp063_run_01.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        (OUT_DIR / "conclusao.md").write_text(
            f"# EXP-063 — TYUC19 SparseStack (4,4) + BitNest Tri-Plane Bijetivo\n\n"
            f"- **Status:** {'APROVADO' if ok else 'FALHOU'}\n"
            f"- **Cosseno `Plane-0 + Plane-1`:** `{cos_p01:.6f}` (`>= 0,980`)\n"
            f"- **Reconstrucao `Plane-0 + Plane-1 + Plane-2`:** `max_diff = {max_ulp_diff}` (`0,0 ULP`), `0` bits divergentes (`SHA-256` identico)\n"
            f"- **Escape `-0.0` literal (`0x8`):** preservado (`{negzero_ok}`)\n",
            encoding="utf-8",
        )
    return res


if __name__ == "__main__":
    print(json.dumps(run_exp063(write_outputs=True), indent=2))

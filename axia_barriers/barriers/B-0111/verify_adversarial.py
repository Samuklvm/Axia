#!/usr/bin/env python3
"""B-0111 L4 — adversarial red-team for tessellation/GS emulation cost (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270411


def custos(T, G, cv, ct, cg, ce, cr=2.0, cl=1.0, cg2=4.0, ce2=2.0):
    V = (T + 1) ** 2
    Tri = 2 * T * T
    H = V * cv + Tri * cr
    E = V * cv + Tri * (ct + cg + 3 * G * ce)
    M = V * cv + Tri * (cl + cg2 + 3 * G * ce2)
    return V, Tri, H, E, M


def main():
    log = mv.EvidenceLog("B-0111:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for i in range(cases):
        T = rng.randint(1, 256)
        G = rng.randint(1, 32)
        cv = rng.choice([4.0, 8.0, 12.0, 16.0])
        ct = rng.choice([2.0, 4.0, 6.0, 8.0])
        cg = rng.choice([8.0, 10.0, 12.0, 16.0])
        ce = rng.choice([4.0, 6.0, 8.0])
        cl = rng.choice([1.0, 1.5, 2.0])
        cg2 = rng.choice([2.0, 4.0, 6.0])
        ce2 = rng.choice([1.0, 2.0, 3.0])
        V, Tri, H, E, M = custos(T, G, cv, ct, cg, ce, cl=cl, cg2=cg2, ce2=ce2)
        if V != (T + 1) * (T + 1) or Tri != 2 * T * T:
            raise mv.VerificationError("contagem de geometria divergente")
        if not (math.isfinite(E) and math.isfinite(M) and E > 0 and M > 0):
            raise mv.VerificationError("custo nao finito")
        if E - M != Tri * ((ct - cl) + (cg - cg2) + 3 * G * (ce - ce2)):
            raise mv.VerificationError("decomposicao E-M divergente")
        if not (E > M > H):
            raise mv.VerificationError(f"ordem E>M>H violada em T={T} G={G}")
        if (E / M) <= 1.0:
            raise mv.VerificationError("ganho nao positivo")
        # Emissao de GS: 3*G vertices por triangulo.
        if Tri * (ct + cg + 3 * G * ce) <= Tri * (cl + cg2 + 3 * G * ce2):
            raise mv.VerificationError("lote nao reduz custo por triangulo")
    log.add({"kind": "fuzz_tess", "label": f"{cases} patches aleatorios (T 1..256, G 1..32): V/Tri exatos, E>M>H, decomposicao E-M", "seed": SEED, "passed": True})

    # Boundary cases T in {1,2,3,4,8,16,32,64,128}.
    for T in (1, 2, 3, 4, 8, 16, 32, 64, 128):
        V, Tri, H, E, M = custos(T, 4, 8.0, 4.0, 12.0, 6.0)
        if V != (T + 1) ** 2 or Tri != 2 * T * T:
            raise mv.VerificationError("fronteira de contagem violada")
        if not (E > M > H):
            raise mv.VerificationError("fronteira de ordem violada")
        if T == 1 and (V, Tri) != (4, 2):
            raise mv.VerificationError("T=1 deve dar V=4, Tri=2")
        if T == 16 and (V, Tri, H, E, M) != (289, 512, 3336.0, 47368.0, 17160.0):
            raise mv.VerificationError("cenario canonico divergiu")
    log.add({"kind": "boundary_T", "label": "fronteiras T=1..128 conferidas; T=16 reproduz 289/512/3336/47368/17160", "passed": True})

    # Monotonicity of cost with T for fixed costs (T=1..128).
    prev_E = -1.0
    prev_M = -1.0
    for T in range(1, 129):
        V, Tri, H, E, M = custos(T, 4, 8.0, 4.0, 12.0, 6.0)
        if E <= prev_E or M <= prev_M:
            raise mv.VerificationError(f"custo nao monotono em T={T}")
        prev_E, prev_M = E, M
        if E <= M:
            raise mv.VerificationError("emulacao nao supera mecanismo")
    log.add({"kind": "monotone_T", "label": "T=1..128: E(T) e M(T) estritamente crescentes e E>M", "passed": True})

    # Adversarial attempts to claim emulation cheaper than hardware or gain > E/M.
    for G in range(1, 65):
        V, Tri, H, E, M = custos(16, G, 8.0, 4.0, 12.0, 6.0)
        if M < H:
            raise mv.VerificationError("mecanismo abaixo do hardware dedicado")
        claimed = E / M
        if claimed > 47368.0 / 17160.0 + 1e-12 and G == 4:
            raise mv.VerificationError("ganho sobrestimado")
        if G > 4 and not (E > M):
            raise mv.VerificationError("GS maior deveria manter emulacao mais cara")
    log.add({"kind": "overclaim_G", "label": "G=1..64: mecanismo nunca abaixo do hardware; E>M sempre", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()

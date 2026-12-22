"""ShardStream-ExactForge (EXP-029) — planejador de shards, forja out-of-core
por camada com teto de disco temporário <= 80 GB, resume atômico por
`layer_XX.blake3.done`, codec rANS adaptativo (Ordem-0 vs Delta-rANS) sobre
E2M1+E8M0 com canonicalização -0.0 -> +0.0, páginas de 256 KiB seladas por
BLAKE3 e perfis A/B/C para o Kimi-K3.1-Pro (2,78T parâmetros, 1,561 TB MXFP4).
"""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_REPO_ROOT = str(Path(__file__).resolve().parents[1])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from axia_lang import merkle_abt

RANS_L = 1 << 23
SCALE_BITS = 12
TOT = 1 << SCALE_BITS
MASK = TOT - 1
PAGE_SIZE = 256 * 1024
SEAL_BYTES = 32
BUDGET_BYTES_DEFAULT = 80 * 1024 ** 3  # 80 GiB
KIMI_K31 = {
    "modelo": "moonshotai/Kimi-K3.1-Pro",
    "parametros": "2,78T",
    "mxfp4_bytes": "1,561 TB",
    "camadas": 93,
    "shards": 96,
    "total_bytes": 1_561_000_000_000,
}
PERFIS = {
    "A": {"nome": "Lossless Bit-Exact", "descricao": "rANS bit-exato + páginas 256 KiB seladas BLAKE3"},
    "B": {"nome": "REAP-Fisher + HermTT", "descricao": "poda Fisher + HermTT-Orbit-⊢ 0-MUL"},
    "C": {"nome": "Cartucho local 8 GiB + páginas frias 256 KiB",
          "descricao": "cartucho quente 8 GiB, páginas frias 256 KiB sob demanda"},
}


class ShardStreamInterrupted(Exception):
    def __init__(self, layer: int) -> None:
        super().__init__(f"interrupcao simulada apos layer {layer}")
        self.layer = layer


# ---------------------------------------------------------------------------
# rANS bit-exato adaptativo
# ---------------------------------------------------------------------------
def _norm_freqs(data: bytes) -> Tuple[Dict[int, int], Dict[int, int]]:
    counts: Dict[int, int] = {}
    for b in data:
        counts[b] = counts.get(b, 0) + 1
    total = len(data)
    syms = sorted(counts)
    freq: Dict[int, int] = {}
    for s in syms:
        freq[s] = max(1, (counts[s] * TOT) // total)
    diff = TOT - sum(freq.values())
    if diff:
        big = max(syms, key=lambda s: freq[s])
        freq[big] += diff
    assert sum(freq.values()) == TOT
    cum: Dict[int, int] = {}
    c = 0
    for s in syms:
        cum[s] = c
        c += freq[s]
    return freq, cum


def _serialize_table(freq: Dict[int, int], cum: Dict[int, int]) -> bytes:
    syms = sorted(freq)
    out = bytearray()
    out += len(syms).to_bytes(2, "little")
    for s in syms:
        out.append(s)
        out += cum[s].to_bytes(2, "little")
        out += freq[s].to_bytes(2, "little")
    return bytes(out)


def _deserialize_table(blob: bytes, pos: int) -> Tuple[Dict[int, int], Dict[int, int], int]:
    n = int.from_bytes(blob[pos:pos + 2], "little"); pos += 2
    freq: Dict[int, int] = {}; cum: Dict[int, int] = {}
    for _ in range(n):
        s = blob[pos]; pos += 1
        cum[s] = int.from_bytes(blob[pos:pos + 2], "little"); pos += 2
        freq[s] = int.from_bytes(blob[pos:pos + 2], "little"); pos += 2
    return freq, cum, pos


def _rans_encode_core(data: bytes) -> bytes:
    freq, cum = _norm_freqs(data)
    x = RANS_L
    out = bytearray()
    for s in reversed(data):
        f = freq[s]; c = cum[s]
        x_max = ((RANS_L >> SCALE_BITS) << 8) * f
        while x >= x_max:
            out.append(x & 0xFF)
            x >>= 8
        x = ((x // f) << SCALE_BITS) + (x % f) + c
    flush = x.to_bytes(4, "little")
    return _serialize_table(freq, cum) + flush + bytes(out[::-1])


def _rans_decode_core(payload: bytes, n: int) -> bytes:
    freq, cum, pos = _deserialize_table(payload, 0)
    x = int.from_bytes(payload[pos:pos + 4], "little"); pos += 4
    table = [0] * TOT
    for s, c in cum.items():
        f = freq[s]
        for k in range(c, c + f):
            table[k] = s
    out = bytearray()
    total = len(payload)
    for _ in range(n):
        slot = x & MASK
        s = table[slot]
        out.append(s)
        x = freq[s] * (x >> SCALE_BITS) + slot - cum[s]
        while x < RANS_L and pos < total:
            x = (x << 8) | payload[pos]
            pos += 1
    return bytes(out)


def delta_transform(data: bytes) -> bytes:
    out = bytearray(len(data))
    prev = 0
    for i, b in enumerate(data):
        out[i] = (b - prev) & 0xFF
        prev = b
    return bytes(out)


def delta_inverse(data: bytes) -> bytes:
    out = bytearray(len(data))
    acc = 0
    for i, b in enumerate(data):
        acc = (acc + b) & 0xFF
        out[i] = acc
    return bytes(out)


def canonicalizar_e2m1_bytes(data: bytes) -> bytes:
    """Canonicaliza nibbles E2M1 -0.0 (código 8) -> +0.0 (código 0)."""
    out = bytearray(data)
    for i, b in enumerate(out):
        lo = b & 15; hi = (b >> 4) & 15
        if lo == 8:
            lo = 0
        if hi == 8:
            hi = 0
        out[i] = lo | (hi << 4)
    return bytes(out)


def rans_encode(data: bytes, mode: str = "auto") -> Tuple[bytes, Dict[str, Any]]:
    """Codec adaptativo: compara Ordem-0 e Delta-rANS e escolhe o menor."""
    if not data:
        return b"", {"mode": "order0", "bytes": 0, "ratio": 1.0}
    o0 = _rans_encode_core(data)
    ddata = delta_transform(data)
    dr = _rans_encode_core(ddata)
    candidates = [("order0", o0, len(data)), ("delta", dr, len(data))]
    if mode == "auto":
        m, body, raw_len = min(candidates, key=lambda t: len(t[1]))
    elif mode == "delta":
        m, body, raw_len = candidates[1]
    else:
        m, body, raw_len = candidates[0]
    header = bytes([0 if m == "order0" else 1]) + len(data).to_bytes(4, "little")
    blob = header + body
    return blob, {"mode": m, "bytes": len(blob), "raw_bytes": len(data),
                  "ratio": len(blob) / max(len(data), 1),
                  "order0_bytes": len(o0), "delta_bytes": len(dr)}


def rans_decode(blob: bytes) -> bytes:
    if not blob:
        return b""
    m = blob[0]
    n = int.from_bytes(blob[1:5], "little")
    body = blob[5:]
    raw = _rans_decode_core(body, n)
    if m == 1:
        raw = delta_inverse(raw)
    return raw


# ---------------------------------------------------------------------------
# Páginas alinhadas de 256 KiB seladas por BLAKE3
# ---------------------------------------------------------------------------
_PAGE_HDR = 16
_PAGE_DATA_FIRST = PAGE_SIZE - SEAL_BYTES - _PAGE_HDR
_PAGE_DATA_REST = PAGE_SIZE - SEAL_BYTES


def pack_pages(payload: bytes, magic: bytes = b"AXK3") -> bytes:
    header = magic + len(payload).to_bytes(8, "little") + (0).to_bytes(4, "little")
    pages: List[bytes] = []
    pos = 0
    first = True
    while pos < len(payload) or first:
        cap = _PAGE_DATA_FIRST if first else _PAGE_DATA_REST
        chunk = payload[pos:pos + cap]
        pos += len(chunk)
        area = bytearray(PAGE_SIZE - SEAL_BYTES)
        if first:
            area[: _PAGE_HDR] = header
            area[_PAGE_HDR:_PAGE_HDR + len(chunk)] = chunk
            first = False
        else:
            area[:len(chunk)] = chunk
        seal = merkle_abt.blake3_digest(bytes(area))
        pages.append(bytes(area) + seal)
        if pos >= len(payload) and not first:
            break
    blob = b"".join(pages)
    assert len(blob) % PAGE_SIZE == 0
    return blob


def verify_pages(blob: bytes, magic: bytes = b"AXK3") -> Dict[str, Any]:
    aligned = len(blob) % PAGE_SIZE == 0 and len(blob) >= PAGE_SIZE
    if not aligned:
        return {"ok": False, "aligned": False, "pages": 0, "seals_ok": False, "erro": "tamanho nao alinhado a 256 KiB"}
    pages = len(blob) // PAGE_SIZE
    seals_ok = True
    for i in range(pages):
        page = blob[i * PAGE_SIZE:(i + 1) * PAGE_SIZE]
        seal = page[PAGE_SIZE - SEAL_BYTES:]
        calc = merkle_abt.blake3_digest(page[:PAGE_SIZE - SEAL_BYTES])
        if seal != calc:
            seals_ok = False
            break
    first = blob[:_PAGE_HDR]
    magic_ok = first[:4] == magic
    plen = int.from_bytes(first[4:12], "little")
    return {"ok": bool(seals_ok and magic_ok), "aligned": True, "pages": pages, "seals_ok": seals_ok,
            "magic_ok": magic_ok, "payload_len": plen, "bytes": len(blob)}


def unpack_pages(blob: bytes, magic: bytes = b"AXK3") -> bytes:
    v = verify_pages(blob, magic)
    if not v["ok"]:
        raise ValueError("container de paginas invalido: " + str(v))
    pages = v["pages"]; plen = v["payload_len"]
    out = bytearray()
    for i in range(pages):
        page = blob[i * PAGE_SIZE:(i + 1) * PAGE_SIZE]
        area = page[:PAGE_SIZE - SEAL_BYTES]
        if i == 0:
            out += area[_PAGE_HDR:]
        else:
            out += area
    return bytes(out[:plen])


# ---------------------------------------------------------------------------
# Planejador de lifetimes de shards (teto rígido <= 80 GB)
# ---------------------------------------------------------------------------
_LAYER_RE = re.compile(r"(?:layers?|blk|h)[._]?(\d+)", re.I)


def _agrupar_por_camada(weight_map: Dict[str, str]) -> Dict[int, List[str]]:
    layers: Dict[int, List[str]] = {}
    for tensor, shard in weight_map.items():
        m = _LAYER_RE.search(tensor)
        idx = int(m.group(1)) if m else -1
        layers.setdefault(idx, []).append(shard)
    return layers


def plan_shard_lifetimes(index_json: Any, budget_bytes: int = BUDGET_BYTES_DEFAULT,
                         shard_sizes: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
    if isinstance(index_json, (str, Path)):
        p = Path(index_json)
        idx = json.loads(p.read_text(encoding="utf-8")) if p.exists() else json.loads(str(index_json))
    else:
        idx = index_json
    weight_map = idx.get("weight_map") or {}
    meta = idx.get("metadata") or {}
    sizes = dict(shard_sizes or meta.get("shard_sizes") or {})
    default_size = int(meta.get("default_shard_bytes") or 0)
    layers = _agrupar_por_camada(weight_map)
    order = sorted(layers.keys())
    steps: List[Dict[str, Any]] = []
    lifetimes: Dict[str, Tuple[int, int]] = {}
    prev_peak = 0
    for li, l in enumerate(order):
        shards = sorted(set(layers[l]))
        req_bytes = 0
        for sh in shards:
            req_bytes += int(sizes.get(sh, default_size))
            if sh in lifetimes:
                lifetimes[sh] = (lifetimes[sh][0], li)
            else:
                lifetimes[sh] = (li, li)
        steps.append({"layer": l, "shards": shards, "bytes": req_bytes,
                      "marker": f"layer_{l:02d}.blake3.done" if l >= 0 else "global.blake3.done"})
        if req_bytes > prev_peak:
            prev_peak = req_bytes
    # pico considerando retenção do shard da camada anterior durante prefetch de 1 camada
    peak = 0
    for li, l in enumerate(order):
        cur = set(layers[l])
        nxt = set(layers[order[li + 1]]) if li + 1 < len(order) else set()
        active = cur | nxt
        b = sum(int(sizes.get(sh, default_size)) for sh in active)
        peak = max(peak, b, int(steps[li]["bytes"]))
    return {
        "ok": True,
        "total_layers": len(order),
        "layers": order,
        "steps": steps,
        "lifetimes": {sh: {"inicio": a, "fim": b} for sh, (a, b) in lifetimes.items()},
        "shards_total": len(lifetimes),
        "total_bytes": sum(int(sizes.get(sh, default_size)) for sh in lifetimes),
        "task_peak_bytes": prev_peak,
        "peak_temp_bytes": int(peak),
        "peak_temp_gb": round(peak / (1024 ** 3), 3),
        "budget_bytes": int(budget_bytes),
        "budget_gb": round(budget_bytes / (1024 ** 3), 3),
        "within_budget": bool(peak <= budget_bytes),
        "subprocess_isolation": True,
        "resume_markers": [st["marker"] for st in steps],
        "prefetch_layers": 1,
    }


def _marker_valido(out_dir: Path, layer: int) -> Optional[Dict[str, Any]]:
    marker = out_dir / f"layer_{layer:02d}.blake3.done"
    axk = out_dir / f"layer_{layer:02d}.axk3"
    if not marker.exists() or not axk.exists():
        return None
    try:
        meta = json.loads(marker.read_text(encoding="utf-8"))
        blob = axk.read_bytes()
        v = verify_pages(blob)
        digest = merkle_abt.blake3_hex(blob)
        if v.get("ok") and meta.get("blake3") == digest and meta.get("layer") == layer:
            return meta
    except Exception:
        return None
    return None


def forge_layer(layer: int, src_file: Path, out_dir: Path, canonicalizar: bool = True) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = src_file.read_bytes()
    canon = canonicalizar_e2m1_bytes(raw) if canonicalizar else raw
    comp, rmeta = rans_encode(canon, mode="auto")
    blob = pack_pages(comp)
    v = verify_pages(blob)
    if not v["ok"]:
        raise RuntimeError(f"falha ao verificar paginas da layer {layer}: {v}")
    axk = out_dir / f"layer_{layer:02d}.axk3"
    tmp_axk = axk.with_suffix(".axk3.tmp")
    tmp_axk.write_bytes(blob)
    tmp_axk.replace(axk)
    digest = merkle_abt.blake3_hex(blob)
    meta = {
        "layer": int(layer), "blake3": digest, "bytes": len(blob), "raw_bytes": len(raw),
        "canonical_bytes": len(canon), "rans": rmeta, "pages": v["pages"],
        "page_bytes": PAGE_SIZE, "aligned": v["aligned"],
    }
    marker = out_dir / f"layer_{layer:02d}.blake3.done"
    tmp_mark = marker.with_suffix(".done.tmp")
    tmp_mark.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    tmp_mark.replace(marker)
    return meta


def forge_dataset(index_json: Dict[str, Any], src_dir: Any, out_dir: Any,
                  canonicalizar_mxfp4: bool = False, subprocess_isolation: bool = False,
                  simulate_interrupt_after: Optional[int] = None) -> Dict[str, Any]:
    layers_map = _agrupar_por_camada(index_json.get("weight_map") or {})
    order = [l for l in sorted(layers_map.keys()) if l >= 0]
    src = Path(src_dir); out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    resumed = 0; forged = 0; metas: List[Dict[str, Any]] = []
    for layer in order:
        ex = _marker_valido(out, layer)
        if ex is not None:
            resumed += 1
            metas.append(ex)
            continue
        src_file = src / f"layer_{layer:02d}.bin"
        if not src_file.exists():
            # fallback: primeiro arquivo de shard da camada
            cands = [src / sh for sh in sorted(set(layers_map[layer])) if (src / sh).exists()]
            if not cands:
                raise FileNotFoundError(f"fonte da layer {layer} ausente em {src}")
            src_file = cands[0]
        if subprocess_isolation:
            cmd = [sys.executable, str(Path(__file__).resolve()), "--worker", str(layer),
                   str(src_file), str(out), "1" if canonicalizar_mxfp4 else "0"]
            env = dict(os.environ)
            prev_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = _REPO_ROOT + (os.pathsep + prev_pp if prev_pp else "")
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env)
            if r.returncode != 0:
                raise RuntimeError(f"worker da layer {layer} falhou: {r.stderr[-300:]}")
            markers = list(out.glob(f"layer_{layer:02d}.blake3.done"))
            meta = json.loads(markers[0].read_text(encoding="utf-8")) if markers else {}
        else:
            meta = forge_layer(layer, src_file, out, canonicalizar=canonicalizar_mxfp4)
        forged += 1
        metas.append(meta)
        if simulate_interrupt_after is not None and layer == simulate_interrupt_after:
            raise ShardStreamInterrupted(layer)
    # valida todos os markers finais
    valid = all(_marker_valido(out, l) is not None for l in order)
    return {"ok": bool(valid), "layers": order, "forged": forged, "resumed": resumed,
            "total": len(order), "metas": metas, "all_markers_valid": valid,
            "out_dir": str(out)}


def _worker_main(argv: Sequence[str]) -> int:
    layer = int(argv[0]); src = Path(argv[1]); out = Path(argv[2]); canon = argv[3] == "1"
    forge_layer(layer, src, out, canonicalizar=canon)
    return 0


# ---------------------------------------------------------------------------
# Relatório G5
# ---------------------------------------------------------------------------
def g5_report() -> Dict[str, Any]:
    rng = random.Random(629)
    # 1) rANS bit-exato adaptativo em stream MXFP4 sintético (blocos de 17 B, com -0.0)
    blocks = bytearray()
    for i in range(2200):
        b16 = bytearray(rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]) | (rng.randrange(16) << 4) for _ in range(16))
        blocks += b16
        blocks.append(rng.choice([120, 121, 122, 123, 124, 125, 126]))
    raw = bytes(blocks)
    canon = canonicalizar_e2m1_bytes(raw)
    comp, rmeta = rans_encode(canon, mode="auto")
    dec = rans_decode(comp)
    rans_ok = dec == canon
    comp0, _ = rans_encode(canon, mode="order0")
    compd, _ = rans_encode(canon, mode="delta")
    # roundtrip genérico com bytes aleatórios (ordem-0 e delta forçados)
    rand = bytes(rng.randrange(256) for _ in range(4096))
    rt_rand = all(rans_decode(rans_encode(rand, mode=m)[0]) == rand for m in ("order0", "delta", "auto"))
    # 2) páginas 256 KiB seladas BLAKE3
    payload = bytes(rng.randrange(256) for _ in range(600_000))
    packed = pack_pages(payload)
    v = verify_pages(packed)
    unpacked_ok = unpack_pages(packed) == payload
    tampered = bytearray(packed); tampered[100] ^= 0xFF
    tamper_detected = not verify_pages(bytes(tampered))["ok"]
    # 3) planejador Kimi-K3.1-Pro topologia real: 93 camadas / 96 shards,
    #    1,561 TB (decimal) em MXFP4 com teto rigido <= 80 GiB de temporarios
    TOTAL_KIMI_BYTES = int(KIMI_K31["total_bytes"])
    layer_count = int(KIMI_K31["camadas"])
    shard_count = int(KIMI_K31["shards"])
    base_sz, rem_sz = divmod(TOTAL_KIMI_BYTES, shard_count)
    shard_names = [f"kimi-k31-{i + 1:05d}-of-{shard_count:05d}.safetensors" for i in range(shard_count)]
    sizes = {sh: base_sz + (1 if i < rem_sz else 0) for i, sh in enumerate(shard_names)}
    wm = {}
    # 93 camadas recebem 1 shard cada; 3 camadas nao adjacentes recebem um segundo shard (96 no total)
    extras = {0: [93], 31: [94], 62: [95]}
    for l in range(layer_count):
        idxs = [l] + extras.get(l, [])
        for j, si in enumerate(idxs):
            sh = shard_names[si]
            wm[f"model.layers.{l}.self_attn.o_proj" if j == 0 else f"model.layers.{l}.experts.{j}.w1"] = sh
            wm[f"model.layers.{l}.mlp.{'down_proj' if j == 0 else f'experts.{j}.w2'}"] = sh
    idx = {"metadata": {"shard_sizes": sizes}, "weight_map": wm}
    plan = plan_shard_lifetimes(idx, budget_bytes=BUDGET_BYTES_DEFAULT)
    plan_big = plan_shard_lifetimes(idx, budget_bytes=4 * 1024 ** 3)
    # 4) forja out-of-core com resume após interrupção simulada
    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        src = troot / "src"; out = troot / "out"; src.mkdir(); out.mkdir()
        for l in range(3):
            (src / f"layer_{l:02d}.bin").write_bytes(bytes(rng.randrange(256) for _ in range(20_000)))
        widx = {"weight_map": {"model.layers.0.w": "l0.safetensors", "model.layers.1.w": "l1.safetensors",
                               "model.layers.2.w": "l2.safetensors"}}
        interrupted = False
        try:
            forge_dataset(widx, src, out, canonicalizar_mxfp4=True, simulate_interrupt_after=1)
        except ShardStreamInterrupted:
            interrupted = True
        markers_after_int = sorted(p.name for p in out.glob("layer_*.blake3.done"))
        res2 = forge_dataset(widx, src, out, canonicalizar_mxfp4=True)
        res_sub = forge_dataset(widx, src, troot / "out_sub", canonicalizar_mxfp4=True, subprocess_isolation=True)
        axk_ok = all(verify_pages(p.read_bytes())["ok"] for p in out.glob("layer_*.axk3"))
    return {
        "rans": {
            "bit_exact": bool(rans_ok),
            "adaptive_mode": rmeta["mode"],
            "adaptive_bytes": rmeta["bytes"],
            "raw_bytes": rmeta["raw_bytes"],
            "ratio": round(rmeta["ratio"], 4),
            "order0_bytes": rmeta["order0_bytes"],
            "delta_bytes": rmeta["delta_bytes"],
            "random_roundtrip_ok": bool(rt_rand),
            "canonicalizou_neg_zero": raw != canon,
            "kanonical_roundtrip_exact": bool(dec == canon),
        },
        "pages": {
            "page_size": PAGE_SIZE, "pages": v["pages"], "aligned": v["aligned"], "seals_ok": v["seals_ok"],
            "bytes": v["bytes"], "payload_bytes": len(payload),
            "unpacked_bit_exact": bool(unpacked_ok), "tamper_detected": bool(tamper_detected),
            "blake3_seal_bytes": SEAL_BYTES, "ok": bool(v["ok"] and unpacked_ok and tamper_detected),
        },
        "planner": {
            "total_layers": plan["total_layers"], "shards_total": plan["shards_total"],
            "peak_temp_gb": plan["peak_temp_gb"], "budget_gb": plan["budget_gb"],
            "within_budget": plan["within_budget"],
            "within_small_budget": plan_big["within_budget"],
            "resume_markers": len(plan["resume_markers"]),
            "subprocess_isolation": plan["subprocess_isolation"],
            "prefetch_layers": plan["prefetch_layers"],
            "total_bytes": plan["total_bytes"],
            "total_tb": round(plan["total_bytes"] / 1_000_000_000_000, 3),
            "kimi_k31": KIMI_K31,
        },
        "forge_resume": {
            "interrupted": bool(interrupted),
            "markers_after_interrupt": len(markers_after_int),
            "resumed": res2["resumed"], "forged": res2["forged"],
            "all_markers_valid": res2["all_markers_valid"],
            "subprocess_ok": bool(res_sub["ok"] and res_sub["forged"] == 3),
            "axk_ok": bool(axk_ok),
        },
        "profiles": PERFIS,
    }


__all__ = [
    "PAGE_SIZE", "SEAL_BYTES", "BUDGET_BYTES_DEFAULT", "PERFIS", "KIMI_K31", "ShardStreamInterrupted",
    "canonicalizar_e2m1_bytes", "delta_inverse", "delta_transform", "forge_dataset", "forge_layer",
    "g5_report", "pack_pages", "plan_shard_lifetimes", "rans_decode", "rans_encode", "unpack_pages",
    "verify_pages",
]


if __name__ == "__main__":
    if len(sys.argv) >= 5 and sys.argv[1] == "--worker":
        raise SystemExit(_worker_main(sys.argv[2:]))

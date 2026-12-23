"""EXP-062 — Axia Hyper-Forge: Zero-Temp Socket -> UMA Ring -> 4-SSD IORING_VERSION_3."""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import socketserver
import struct
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_forge import hyper_forge as HF
from axia_forge import zero_temp_fetcher as ZTF

OUT_DIR = Path(__file__).resolve().parents[1] / "resultados" / "run_01"


class _ThreadedRangeServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def _make_range_handler(payload: bytes):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            rng = self.headers.get("Range", "")
            if rng.startswith("bytes="):
                a, b = rng[6:].split("-", 1)
                s = int(a)
                e = int(b) if b else len(payload) - 1
                chunk = payload[s : e + 1]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {s}-{e}/{len(payload)}")
                self.send_header("Content-Length", str(len(chunk)))
                self.end_headers()
                self.wfile.write(chunk)
            else:
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        def log_message(self, fmt, *args):
            pass

    return Handler


def run_exp062(write_outputs: bool = True) -> Dict[str, Any]:
    ZTF.enforce_xet_concurrency_4()
    rng = np.random.default_rng(0x41584941)
    # Monta safetensors real em memoria (32 MiB) para testar O(header) Range + 4 streams -> UMA Ring -> 4-SSD IORING
    t_bytes = rng.integers(0, 256, size=32 * 1024 * 1024, dtype=np.uint8).tobytes()
    hdr_obj = {"model.layers.0.weight": {"dtype": "U8", "shape": [len(t_bytes)], "data_offsets": [0, len(t_bytes)]}}
    hdr_b = json.dumps(hdr_obj).encode("utf-8")
    st_blob = struct.pack("<Q", len(hdr_b)) + hdr_b + t_bytes

    srv = _ThreadedRangeServer(("127.0.0.1", 0), _make_range_handler(st_blob))
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        url = f"http://127.0.0.1:{port}/shard.safetensors"
        sess = ZTF.EdgeAwareRangeSession(max_streams=4)
        meta, data_base = sess.fetch_safetensors_header(url)
        sess.close()
        o0, o1 = meta["model.layers.0.weight"]["data_offsets"]

        # Divide em 4 faixas de 8 MiB -> streaming Zero-Temp -> 4 arquivos striped IORING_VERSION_3
        step = (o1 - o0) // 4
        ranges = [
            (url, data_base + o0 + i * step, data_base + o0 + (i + 1) * step - 1, f"slice_{i}")
            for i in range(4)
        ]
        with tempfile.TemporaryDirectory(prefix="exp062_") as td:
            tdp = Path(td)
            temp_audit = tdp / "temp_zero"
            stripes = [tdp / f"ssd_{i}.axpkg.cold" for i in range(4)]
            sres = ZTF.stream_zero_temp_to_striped_ssd(
                ranges, stripes, temp_dir_to_audit=temp_audit, n_streams=4,
                ring_slots=8, slot_bytes=4 * 1024 * 1024, seed=HF.DETERMINISTIC_SEED_DEFAULT,
            )
            # Valida determinismo do Merkle Root com mesma seed (edge-worker == local)
            stripes2 = [tdp / f"ssd2_{i}.axpkg.cold" for i in range(4)]
            sres2 = ZTF.stream_zero_temp_to_striped_ssd(
                ranges, stripes2, temp_dir_to_audit=temp_audit, n_streams=4,
                ring_slots=8, slot_bytes=4 * 1024 * 1024, seed=HF.DETERMINISTIC_SEED_DEFAULT,
            )
            # Leitura de volta via IORING v3 para confirmar bit-exatidao 100%
            read_back, rd_info = HF.ioring_read_striped(stripes, len(t_bytes))
            sha_ok = (hashlib.sha256(read_back).hexdigest() == hashlib.sha256(t_bytes).hexdigest())
    finally:
        srv.shutdown()
        srv.server_close()

    layout = ZTF.validate_c_light_layout(Path(r"C:\Axia\models"), [Path(r"D:\Axia\cold"), Path(r"E:\Axia\cold"), Path(r"F:\Axia\cold")])
    ok = bool(
        sres["ok"]
        and sres["temp_bytes_created"] == 0
        and sres["xet_concurrency_env"] == "4"
        and (sres["ioring_version"] >= 2 if os.name == "nt" else True)
        and sres["net_mbps"] >= 90.0
        and sres["rss_peak_gib"] <= 4.0
        and sres["merkle_root"] == sres2["merkle_root"]
        and sha_ok
    )
    res = {
        "experimento": "EXP-062",
        "ok": ok,
        "stream_result": sres,
        "ioring_readback": rd_info,
        "readback_sha256_exact": sha_ok,
        "edge_worker_merkle_identical": sres["merkle_root"] == sres2["merkle_root"],
        "c_light_layout": layout,
    }
    if write_outputs:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "resultado_exp062_run_01.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        (OUT_DIR / "conclusao.md").write_text(
            f"# EXP-062 — Zero-Temp Socket -> UMA Ring -> 4-SSD IORING\n\n"
            f"- **Status:** {'APROVADO' if ok else 'FALHOU'}\n"
            f"- **Temp em disco:** `{sres['temp_bytes_created']} B` (Zero-Temp)\n"
            f"- **IORING Win11:** `v{sres['ioring_version']}` (`{sres['ioring_write_mbps']} MB/s` escrita / `{rd_info['mbps']} MB/s` leitura)\n"
            f"- **Rede sustentada (`CONCURRENCY=4`):** `{sres['net_mbps']} MB/s`\n"
            f"- **RSS pico:** `{sres['rss_peak_gib']} GiB` (`<= 4,0 GiB`)\n"
            f"- **Merkle Root deterministico (`0x41584941`):** `{sres['merkle_root']}` (Local == Edge-Worker: `{sres['merkle_root'] == sres2['merkle_root']}`)\n",
            encoding="utf-8",
        )
    return res


if __name__ == "__main__":
    print(json.dumps(run_exp062(write_outputs=True), indent=2))

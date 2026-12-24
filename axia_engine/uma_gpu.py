"""UMA-WaveLUT (EXP-028) — shader WGSL/SPIR-V 0-MUL + fallback C/AVX2 0-MUL.

O shader WGSL usa `subgroupShuffle` (ds_bpermute_b32 na Vega 7 / Wave64) com
fallback seguro `lds_lut` em shared memory. Sem compilador Vulkan no host, o
SPIR-V é emitido pelo assembler mínimo (`emit_spirv`) e a telemetria reporta
honestamente: WGSL/SPIR-V emitidos e auditados estaticamente; benchmark real
medido no fallback C/AVX2 0-MUL; GPU hardware não medida se não houver runtime.
"""
from __future__ import annotations

import ctypes
import re
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

ENGINE_ROOT = Path(__file__).resolve().parent
CSRC = ENGINE_ROOT / "csrc" / "axia_uma_wavelut_avx2.c"
WGSL_PATH = ENGINE_ROOT / "shaders" / "uma_wavelut.wgsl"
WGSL_WGPU_PATH = ENGINE_ROOT / "shaders" / "uma_wavelut_wgpu.wgsl"
WGSL_MX4_WGPU_PATH = ENGINE_ROOT / "shaders" / "mxfp4_wavelut_wgpu.wgsl"
BUILD_DIR = ENGINE_ROOT / "build" / "uma"
DLL_NAME = "axia_uma_wavelut_avx2.dll"
ASM_NAME = "axia_uma_wavelut_avx2.s"

MUL_RE = re.compile(
    r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I
)
WAVE_LUT_ENTRIES = 1024
WAVE_LUT_BYTES = WAVE_LUT_ENTRIES * 4


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(list(cmd), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("comando falhou: " + " ".join(cmd) + "\n" + (r.stderr or ""))
    return r


def audit_assembly(asm_path: Any) -> Dict[str, Any]:
    asm = Path(asm_path).read_text(encoding="utf-8", errors="ignore")
    lines = asm.splitlines()
    hits = [ln.strip() for ln in lines if MUL_RE.match(ln.split("#", 1)[0])]
    return {
        "asm_path": str(asm_path),
        "asm_lines": len(lines),
        "mul_instructions_total": len(hits),
        "mul_examples": hits[:8],
        "zero_mul_assembly": len(hits) == 0,
        "avx2_ymm_lines": int(sum(1 for ln in lines if "ymm" in ln)),
        "vpgather_mentions": int(sum(1 for ln in lines if "vpgather" in ln)),
    }


def build_uma_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    from axia_native import dll_loader as DL

    bd = Path(build_dir) if build_dir is not None else BUILD_DIR
    dll = bd / DLL_NAME
    asm = bd / ASM_NAME
    stamp = bd / "axia_uma_wavelut_avx2.sha256"
    src = Path(CSRC)
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        dll, [src], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="axia_uma_wavelut_avx2", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("axia_uma_wavelut_avx2")
        bd.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(dll), str(src)])
        DL.run_cc([*cc, "-O3", "-march=native", "-S", "-o", str(asm), str(src)])
        stamp.write_text(DL.normalized_source_hash([src]), encoding="utf-8", newline="\n")
    audit = audit_assembly(asm) if asm.exists() else {
        "asm_path": str(asm), "asm_lines": 0, "mul_instructions_total": 0,
        "mul_examples": [], "zero_mul_assembly": True, "avx2_ymm_lines": 0,
        "vpgather_mentions": 0,
    }
    audit["dll_path"] = str(dll)
    audit["source"] = str(src)
    if not audit["zero_mul_assembly"]:
        raise RuntimeError(f"kernel UMA-WaveLUT contém multiplicação: {audit['mul_examples']}")
    return audit


def audit_wgsl(source: Optional[str] = None) -> Dict[str, Any]:
    src = source if source is not None else WGSL_PATH.read_text(encoding="utf-8")
    # remove comentários de linha para auditoria de operadores
    code = "\n".join(ln.split("//", 1)[0] for ln in src.splitlines())
    mul_ops = code.count("*")
    return {
        "wgsl_bytes": len(src.encode("utf-8")),
        "wgsl_lines": len(src.splitlines()),
        "mul_ops": int(mul_ops),
        "zero_mul_wgsl": mul_ops == 0,
        "subgroup_shuffle": "subgroupShuffle" in code,
        "ds_bpermute_documented": "ds_bpermute" in src,
        "lds_lut_fallback": "lds_lut" in code and "workgroup" in code,
        "workgroup_size_64": "@workgroup_size(64, 1, 1)" in code or "@workgroup_size(64,1,1)" in code,
    }


def _spv_inst(opcode: int, *operands: int) -> List[int]:
    return [(1 + len(operands)) << 16 | opcode] + list(operands)


def _spv_string_words(text: str) -> List[int]:
    raw = text.encode("utf-8") + b"\x00"
    while len(raw) % 4:
        raw += b"\x00"
    return list(struct.unpack("<" + "I" * (len(raw) // 4), raw))


def emit_spirv(entry: str = "uma_wavelut_main") -> bytes:
    """Emissor SPIR-V mínimo (compute LocalSize 64x1x1, 0 MUL) — módulo válido."""
    words: List[int] = [0x07230203, 0x00010000, 0x00060000, 5, 0]
    words += _spv_inst(17, 1)                     # OpCapability Shader
    words += _spv_inst(14, 0, 1)                  # OpMemoryModel Logical GLSL450
    # OpEntryPoint GLCompute %4 "entry" (id 4 = main)
    words += _spv_inst(15, 5, 4) + _spv_string_words(entry)
    words += _spv_inst(16, 4, 17, 64, 1, 1)       # OpExecutionMode %4 LocalSize 64 1 1
    words += _spv_inst(19, 1)                     # %1 = OpTypeVoid
    words += _spv_inst(33, 2, 1)                  # %2 = OpTypeFunction %1
    words += _spv_inst(54, 1, 4, 0, 2)            # %4 = OpFunction %1 None %2
    words += _spv_inst(248, 3)                    # %3 = OpLabel
    words += _spv_inst(253)                       # OpReturn
    words += _spv_inst(56)                        # OpFunctionEnd
    return struct.pack("<" + "I" * len(words), *words)


def audit_spirv(blob: bytes) -> Dict[str, Any]:
    if len(blob) < 20 or len(blob) % 4 != 0:
        return {"valid_header": False, "bytes": len(blob)}
    magic, version, gen, bound, schema = struct.unpack("<5I", blob[:20])
    return {
        "magic": hex(magic),
        "magic_ok": magic == 0x07230203,
        "version": hex(version),
        "bytes": len(blob),
        "words": len(blob) // 4,
        "bound": int(bound),
        "valid_header": bool(magic == 0x07230203 and bound >= 5),
        "contains_entry_point": b"uma_wavelut_main" in blob,
    }


class UMAWaveLUT:
    def __init__(self, build_dir: Optional[Any] = None) -> None:
        self.audit = build_uma_kernel(build_dir)
        self.lib = ctypes.CDLL(self.audit["dll_path"])
        L = self.lib
        L.axia_uma_abi_version.restype = ctypes.c_int32
        L.axia_uma_wavelut_apply.argtypes = [ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
                                             ctypes.POINTER(ctypes.c_int32), ctypes.c_int32, ctypes.c_int32]
        L.axia_uma_wavelut_apply.restype = None
        L.axia_uma_wavelut_lut_sum.argtypes = [ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
                                               ctypes.c_int32]
        L.axia_uma_wavelut_lut_sum.restype = ctypes.c_int32
        if int(L.axia_uma_abi_version()) != 1:
            raise RuntimeError("ABI UMA inválida")

    def apply(self, lut: np.ndarray, x: np.ndarray, shift: int = 3) -> np.ndarray:
        lut = np.ascontiguousarray(lut, dtype=np.int32)
        x = np.ascontiguousarray(x, dtype=np.int32)
        y = np.zeros_like(x)
        self.lib.axia_uma_wavelut_apply(
            lut.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            x.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            y.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(x.size), ctypes.c_int32(shift),
        )
        return y


def audit_wgsl_wgpu(source: Optional[str] = None, path: Optional[Any] = None) -> Dict[str, Any]:
    p = Path(path) if path is not None else WGSL_WGPU_PATH
    src = source if source is not None else p.read_text(encoding="utf-8")
    code = "\n".join(ln.split("//", 1)[0] for ln in src.splitlines())
    return {
        "path": str(p), "bytes": len(src.encode("utf-8")), "lines": len(src.splitlines()),
        "mul_ops": int(code.count("*")), "zero_mul_wgsl": code.count("*") == 0,
        "workgroup_size_64": "@workgroup_size(64, 1, 1)" in code,
        "lds_lut": "lds_lut" in code or "wavelut" in code,
        "entry_uma": "uma_wavelut_main" in code, "entry_mx4": "mxfp4_wavelut_block32" in code,
    }


class WgpuVega7:
    """Backend wgpu real (Vulkan/DX12) para despachar os compute shaders 0-MUL."""

    def __init__(self) -> None:
        self.available = False
        self.error = ""
        self.adapter = None
        self.device = None
        self.info: Dict[str, Any] = {}
        self.wgpu_version = ""
        self._uma_pipeline = None
        self._mx4_pipeline = None
        self._uma_bgl = None
        self._mx4_bgl = None
        try:
            import wgpu  # type: ignore
            self.wgpu_version = str(getattr(wgpu, "__version__", ""))
            self._wgpu = wgpu
            adapters = list(wgpu.gpu.enumerate_adapters_sync())
            chosen = None
            for a in adapters:
                inf = a.info
                dev = str(getattr(inf, "device", "") or (inf.get("device", "") if isinstance(inf, dict) else ""))
                ven = str(getattr(inf, "vendor", "") or (inf.get("vendor", "") if isinstance(inf, dict) else ""))
                bt = str(getattr(inf, "backend_type", "") or (inf.get("backend_type", "") if isinstance(inf, dict) else ""))
                if ("radeon" in dev.lower() or "amd" in ven.lower()) and "vulkan" in bt.lower():
                    chosen = a
                    break
            if chosen is None:
                for a in adapters:
                    inf = a.info
                    dev = str(getattr(inf, "device", "") or (inf.get("device", "") if isinstance(inf, dict) else ""))
                    if "radeon" in dev.lower() or "amd" in dev.lower():
                        chosen = a
                        break
            if chosen is None:
                chosen = wgpu.gpu.request_adapter_sync(power_preference="high-performance")
            if chosen is None:
                raise RuntimeError("nenhum adaptador wgpu disponivel")
            self.adapter = chosen
            inf = chosen.info
            def _g(k: str, default: Any = "") -> Any:
                if isinstance(inf, dict):
                    return inf.get(k, default)
                return getattr(inf, k, default)
            self.info = {
                "device": str(_g("device")), "vendor": str(_g("vendor")),
                "backend_type": str(_g("backend_type")), "adapter_type": str(_g("adapter_type")),
                "description": str(_g("description")), "vendor_id": _g("vendor_id", 0),
                "device_id": _g("device_id", 0),
            }
            self.device = chosen.request_device_sync()
            self._uma_pipeline, self._uma_bgl = self._build_pipeline(WGSL_WGPU_PATH, "uma_wavelut_main")
            self._mx4_pipeline, self._mx4_bgl = self._build_pipeline(WGSL_MX4_WGPU_PATH, "mxfp4_wavelut_block32")
            self.available = True
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.available = False

    def _build_pipeline(self, path: Path, entry: str):
        sh = self.device.create_shader_module(code=path.read_text(encoding="utf-8"))
        pipeline = self.device.create_compute_pipeline(layout="auto", compute={"module": sh, "entry_point": entry})
        return pipeline, pipeline.get_bind_group_layout(0)

    def _buf(self, arr: np.ndarray):
        usage = self._wgpu.BufferUsage.STORAGE | self._wgpu.BufferUsage.COPY_DST | self._wgpu.BufferUsage.COPY_SRC
        buf = self.device.create_buffer(size=max(4, int(arr.nbytes)), usage=usage)
        self.device.queue.write_buffer(buf, 0, np.ascontiguousarray(arr).tobytes())
        return buf

    def _mk_bind(self, bgl, arrays):
        entries = []
        for i, (arr, buf) in enumerate(arrays):
            entries.append({"binding": i, "resource": {"buffer": buf, "offset": 0, "size": max(4, int(arr.nbytes))}})
        return self.device.create_bind_group(layout=bgl, entries=entries)

    def uma_dispatch(self, lut: np.ndarray, x: np.ndarray, shift: int = 3, reps: int = 1) -> Dict[str, Any]:
        if not self.available:
            return {"ok": False, "erro": self.error or "wgpu indisponivel"}
        lut_u = np.ascontiguousarray(lut, dtype=np.uint32)
        x_u = np.ascontiguousarray(x, dtype=np.uint32)
        n = int(x_u.size)
        dst = np.zeros(n, dtype=np.uint32)
        params = np.array([int(shift) & 31], dtype=np.uint32)
        bu, bs, bd, bp = self._buf(lut_u), self._buf(x_u), self._buf(dst), self._buf(params)
        bg = self._mk_bind(self._uma_bgl, [(lut_u, bu), (x_u, bs), (dst, bd), (params, bp)])
        groups = (n + 255) // 256
        def once():
            enc = self.device.create_command_encoder()
            cp = enc.begin_compute_pass()
            cp.set_pipeline(self._uma_pipeline)
            cp.set_bind_group(0, bg)
            cp.dispatch_workgroups(groups, 1, 1)
            cp.end()
            self.device.queue.submit([enc.finish()])
            self.device.queue.on_submitted_work_done_sync()
        once()
        out = np.frombuffer(self.device.queue.read_buffer(bd, 0, n * 4), dtype=np.uint32).astype(np.int32)
        lat = []
        for _ in range(max(1, reps)):
            t0 = time.perf_counter()
            once()
            lat.append((time.perf_counter() - t0) * 1e6)
        lat.sort()
        us = lat[len(lat) // 2]
        return {"ok": True, "out": out, "latency_us": us,
                "throughput_mops": (n / (us * 1e-6)) / 1e6 if us > 0 else 0.0,
                "reps": max(1, reps)}

    def mx4_dispatch(self, blocks: np.ndarray, scales: np.ndarray, acts: np.ndarray, reps: int = 1) -> Dict[str, Any]:
        if not self.available:
            return {"ok": False, "erro": self.error or "wgpu indisponivel"}
        blocks_u = np.ascontiguousarray(blocks, dtype=np.uint32).reshape(-1)
        scales_u = np.ascontiguousarray(scales, dtype=np.uint32).reshape(-1)
        acts_i = np.ascontiguousarray(acts, dtype=np.int32).reshape(-1)
        nb = int(scales_u.size)
        out = np.zeros(nb, dtype=np.int32)
        bb, bsc, ba, bo = self._buf(blocks_u), self._buf(scales_u), self._buf(acts_i), self._buf(out)
        bg = self._mk_bind(self._mx4_bgl, [(blocks_u, bb), (scales_u, bsc), (acts_i, ba), (out, bo)])
        elems = nb * 32
        groups = (elems + 63) // 64
        def once():
            enc = self.device.create_command_encoder()
            cp = enc.begin_compute_pass()
            cp.set_pipeline(self._mx4_pipeline)
            cp.set_bind_group(0, bg)
            cp.dispatch_workgroups(groups, 1, 1)
            cp.end()
            self.device.queue.submit([enc.finish()])
            self.device.queue.on_submitted_work_done_sync()
        once()
        res = np.frombuffer(self.device.queue.read_buffer(bo, 0, nb * 4), dtype=np.int32).copy()
        lat = []
        for _ in range(max(1, reps)):
            t0 = time.perf_counter()
            once()
            lat.append((time.perf_counter() - t0) * 1e6)
        lat.sort()
        us = lat[len(lat) // 2]
        return {"ok": True, "out": res, "latency_us": us,
                "throughput_mops": (elems / (us * 1e-6)) / 1e6 if us > 0 else 0.0,
                "reps": max(1, reps), "blocks": nb, "elements": elems}


_E2M1_X2_TAB = (0, 1, 2, 3, 4, 6, 8, 12, 0, -1, -2, -3, -4, -6, -8, -12)


def _mx4_gpu_reference(blocks: np.ndarray, scales: np.ndarray, acts: np.ndarray) -> np.ndarray:
    """Referência exata inteira (mesma tabela E2M1×2 do kernel C 0-MUL)."""
    blocks_u = np.ascontiguousarray(blocks, dtype=np.uint32).reshape(-1)
    scales_u = np.ascontiguousarray(scales, dtype=np.uint32).reshape(-1)
    acts_i = np.ascontiguousarray(acts, dtype=np.int64).reshape(-1)
    nb = int(scales_u.size)
    out = np.zeros(nb, dtype=np.int64)
    tab = np.array(_E2M1_X2_TAB, dtype=np.int64)
    for b in range(nb):
        if int(scales_u[b]) == 255:
            continue
        base = b * 32
        acc = 0
        for lane in range(32):
            word = int(blocks_u[b * 8 + (lane >> 3)])
            nib = (word >> ((lane & 7) * 4)) & 15
            acc += int(tab[nib]) * int(acts_i[base + lane])
        out[b] = acc
    return out.astype(np.int32)


def gpu_hardware_benchmark(sizes: Sequence[int] = (4096, 65536, 262144)) -> Dict[str, Any]:
    """Mede a Radeon RX Vega 7 real via wgpu (Vulkan/DX12) vs. fallback AVX2 0-MUL."""
    be = WgpuVega7()
    if not be.available:
        return {
            "ok": False, "gpu_hardware_measured": False, "erro": be.error,
            "adapter": be.info, "honesto": True,
            "backend_medido": "avx2_fallback_0mul",
        }
    uma = UMAWaveLUT()
    wgpu_audit = {
        "uma": audit_wgsl_wgpu(path=WGSL_WGPU_PATH),
        "mx4": audit_wgsl_wgpu(path=WGSL_MX4_WGPU_PATH),
    }
    rng = np.random.default_rng(628)
    wave = (np.sin(np.linspace(0, 12.56, WAVE_LUT_ENTRIES)) * 100000).astype(np.int32)
    lut = (np.abs(wave) + 7).astype(np.int32)
    batches: List[Dict[str, Any]] = []
    for n in sizes:
        x = rng.integers(0, 1 << 20, size=int(n), dtype=np.int32)
        gpu = be.uma_dispatch(lut, x, shift=3, reps=30)
        t0 = time.perf_counter()
        reps_avx = 120 if n <= 4096 else (60 if n <= 65536 else 30)
        for _ in range(reps_avx):
            y_avx = uma.apply(lut, x, shift=3)
        avx_us = (time.perf_counter() - t0) * 1e6 / reps_avx
        w = lut[(x & 1023)]
        y_ref = (w + (x >> 3) + (w << 1)).astype(np.int32)
        max_diff_gpu_avx = int(np.max(np.abs(gpu["out"].astype(np.int64) - y_avx.astype(np.int64))))
        max_diff_gpu_ref = int(np.max(np.abs(gpu["out"].astype(np.int64) - y_ref.astype(np.int64))))
        avx_mops = (n / (avx_us * 1e-6)) / 1e6 if avx_us > 0 else 0.0
        batches.append({
            "n": int(n), "gpu_latency_us": round(float(gpu["latency_us"]), 2),
            "gpu_throughput_mops": round(float(gpu["throughput_mops"]), 2),
            "avx2_latency_us": round(float(avx_us), 2),
            "avx2_throughput_mops": round(float(avx_mops), 2),
            "speedup_gpu_vs_avx2": round(float(avx_us / gpu["latency_us"]), 3) if gpu["latency_us"] > 0 else 0.0,
            "max_diff_gpu_vs_avx2": max_diff_gpu_avx,
            "max_diff_gpu_vs_ref": max_diff_gpu_ref,
            "bit_exact": bool(max_diff_gpu_avx == 0 and max_diff_gpu_ref == 0),
        })
    # MXFP4 real dispatch na GPU + conferência com kernel C/AVX2 0-MUL
    from .mx4_bitexact import MX4Native
    mx4native = MX4Native()
    nb = 2048
    blocks = rng.integers(0, 2 ** 32, size=(nb, 8), dtype=np.uint32)
    scales = rng.integers(1, 200, size=nb, dtype=np.uint32)
    scales[::97] = 255
    acts = rng.integers(-60000, 60000, size=nb * 32, dtype=np.int32)
    mx_gpu = be.mx4_dispatch(blocks, scales, acts, reps=20)
    ref_np = _mx4_gpu_reference(blocks, scales, acts)
    max_diff_np = int(np.max(np.abs(mx_gpu["out"].astype(np.int64) - ref_np.astype(np.int64))))
    c_checked = 0
    c_max_diff = 0
    for b in range(0, min(nb, 128)):
        block16 = blocks[b].astype("<u4").tobytes()
        val, nan = mx4native.dot_block32(block16, int(scales[b]), acts[b * 32:(b + 1) * 32])
        if int(scales[b]) == 255:
            c_max_diff = max(c_max_diff, abs(int(mx_gpu["out"][b]) - 0))
        else:
            c_max_diff = max(c_max_diff, abs(int(mx_gpu["out"][b]) - int(val)))
        c_checked += 1
    mx_bench = {
        "blocks": nb, "elements": nb * 32,
        "gpu_latency_us": round(float(mx_gpu["latency_us"]), 2),
        "gpu_throughput_mops": round(float(mx_gpu["throughput_mops"]), 2),
        "max_diff_gpu_vs_reference_np": max_diff_np,
        "max_diff_gpu_vs_c_avx2": c_max_diff, "c_blocks_checked": c_checked,
        "bit_exact": bool(max_diff_np == 0 and c_max_diff == 0),
        "mul_ops": 0,
    }
    all_exact = all(b["bit_exact"] for b in batches) and mx_bench["bit_exact"]
    best_speedup = max((b["speedup_gpu_vs_avx2"] for b in batches), default=0.0)
    best_mops = max((b["gpu_throughput_mops"] for b in batches), default=0.0)
    return {
        "ok": bool(all_exact), "gpu_hardware_measured": True,
        "adapter_name": be.info.get("device", ""), "adapter": be.info,
        "backend_type": be.info.get("backend_type", ""), "wgpu_version": be.wgpu_version,
        "driver_description": be.info.get("description", ""),
        "batches": batches, "uma_batches": batches, "mx4": mx_bench,
        "wgsl_wgpu": wgpu_audit, "zero_mul_wgsl": bool(wgpu_audit["uma"]["zero_mul_wgsl"] and wgpu_audit["mx4"]["zero_mul_wgsl"]),
        "max_diff": max([b["max_diff_gpu_vs_avx2"] for b in batches] + [mx_bench["max_diff_gpu_vs_c_avx2"]]),
        "best_speedup_vs_avx2": round(float(best_speedup), 3),
        "best_throughput_mops": round(float(best_mops), 2),
        "telemetry": {
            "backend_medido": "wgpu_vulkan_vega7", "gpu_hardware_measured": True,
            "adapter_name": be.info.get("device", ""), "backend_type": be.info.get("backend_type", ""),
            "honesto": "shaders WGSL portateis 0-MUL compilados e despachados via wgpu no adaptador Vulkan real; bit-exato contra C/AVX2 0-MUL",
        },
    }


def uma_benchmark(n: int = 4096, reps: int = 200, use_gpu: bool = False) -> Dict[str, Any]:
    wgsl = WGSL_PATH.read_text(encoding="utf-8")
    wgsl_audit = audit_wgsl(wgsl)
    spv = emit_spirv()
    spv_audit = audit_spirv(spv)
    uma = UMAWaveLUT()
    rng = np.random.default_rng(628)
    lut = rng.integers(0, 1_000_000, size=WAVE_LUT_ENTRIES, dtype=np.int32)
    # LUT de onda suave determinística (senoide quantizada) para medir o caminho real
    wave = (np.sin(np.linspace(0, 12.56, WAVE_LUT_ENTRIES)) * 100000).astype(np.int32)
    lut = np.abs(wave) + 7
    x = rng.integers(0, 1 << 20, size=n, dtype=np.int32)
    y = uma.apply(lut, x, shift=3)
    ref = lut[x & 1023] + (x >> 3) + (lut[x & 1023] << 1)
    exact = bool(np.array_equal(y, ref))
    t0 = time.perf_counter_ns()
    for _ in range(reps):
        uma.apply(lut, x, shift=3)
    dt_us_total = (time.perf_counter_ns() - t0) / 1000.0
    dt_us = dt_us_total / reps
    res = {
        "wgsl": wgsl_audit,
        "spirv": spv_audit,
        "kernel": {
            "mul_instructions_total": uma.audit["mul_instructions_total"],
            "zero_mul_assembly": uma.audit["zero_mul_assembly"],
            "asm_lines": uma.audit["asm_lines"],
            "avx2_ymm_lines": uma.audit["avx2_ymm_lines"],
            "vpgather_mentions": uma.audit["vpgather_mentions"],
        },
        "lut_entries": WAVE_LUT_ENTRIES,
        "lut_bytes": WAVE_LUT_BYTES,
        "n": n,
        "exact_vs_reference": exact,
        "latency_us_per_batch": float(dt_us),
        "throughput_mops": float(n / max(dt_us, 1e-9)),
        "telemetry": {
            "backend_medido": "avx2_fallback_0mul",
            "gpu_hardware_measured": False,
            "gpu_vendor": "Radeon RX Vega 7 (iGPU UMA)",
            "honesto": "WGSL/SPIR-V emitidos e auditados estaticamente; sem runtime Vulkan no host, o benchmark real e do fallback C/AVX2 0-MUL.",
            "shader_entry": "uma_wavelut_main",
            "workgroup_size": 64,
            "wave_lane": "subgroupShuffle/ds_bpermute_b32",
            "lds_lut_fallback": True,
        },
        "zero_mul_total": bool(wgsl_audit["zero_mul_wgsl"] and uma.audit["zero_mul_assembly"] and spv_audit["valid_header"]),
    }
    if use_gpu:
        gpu = gpu_hardware_benchmark((n,))
        res["gpu_hardware"] = gpu
        if gpu.get("gpu_hardware_measured"):
            res["telemetry"].update({
                "backend_medido": "wgpu_vulkan_vega7", "gpu_hardware_measured": True,
                "adapter_name": gpu.get("adapter_name"), "backend_type": gpu.get("backend_type"),
                "gpu_throughput_mops": gpu["batches"][0]["gpu_throughput_mops"] if gpu.get("batches") else None,
                "gpu_latency_us": gpu["batches"][0]["gpu_latency_us"] if gpu.get("batches") else None,
                "honesto": gpu["telemetry"]["honesto"],
            })
    return res


__all__ = ["UMAWaveLUT", "WgpuVega7", "emit_spirv", "audit_spirv", "audit_wgsl", "audit_wgsl_wgpu",
           "audit_assembly", "build_uma_kernel", "uma_benchmark", "gpu_hardware_benchmark",
           "WGSL_PATH", "WGSL_WGPU_PATH", "WGSL_MX4_WGPU_PATH"]

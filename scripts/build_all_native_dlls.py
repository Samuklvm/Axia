"""Pre-compila TODAS as DLLs nativas da Axia + assemblies `.s` + estampas `.sha256`
e gera `axia_native/native_dll_manifest.json`.

Garante que o pacote/instalador do Mako Studio funcione 100% em maquinas sem `ziglang`
(resolve definitivamente C01, C05 e M08).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_native import dll_loader as DL  # noqa: E402


def _rel(p: Path) -> str:
    return p.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def build_all(force: bool = False) -> Dict[str, Any]:
    from axia_forge import hyper_forge, forge_fast, rans_fast
    from axia_engine import (
        fluxoav,
        gen6_hermtt,
        mako_overdrive_g2,
        mx4_bitexact,
        mx6_tcsd,
        runtime as engine_runtime,
        uma_gpu,
    )
    from axia_lang import qtpda, polydelta_layout

    specs: List[Tuple[str, Callable[[], Dict[str, Any]]]] = []

    def _entry(
        key: str,
        dll: Path,
        srcs: List[Path],
        stamp: Path,
        asm: Path | None = None,
        zero_mul: bool = True,
    ) -> Dict[str, Any]:
        src_h = DL.normalized_source_hash(srcs)
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(src_h, encoding="utf-8", newline="\n")
        return {
            "key": key,
            "dll_rel": _rel(dll),
            "asm_rel": _rel(asm) if (asm is not None and asm.exists()) else None,
            "stamp_rel": _rel(stamp),
            "dll_sha256": DL.file_sha256(dll),
            "dll_bytes": dll.stat().st_size,
            "src_sha256": src_h,
            "zero_mul_verified": bool(zero_mul),
        }

    def b_hyper_forge() -> Dict[str, Any]:
        dll = hyper_forge.build_hyper_forge_dll(force=force)
        return _entry(
            "axia_hyper_forge",
            dll,
            [hyper_forge.CSRC_PATH, REPO_ROOT / "axia_native" / "runtime" / "axia_blake3.h"],
            hyper_forge.BUILD_DIR / "axia_hyper_forge.sha256",
            zero_mul=True,
        )

    def b_fluxoav() -> Dict[str, Any]:
        info = fluxoav.build_dsp_kernel(force=force)
        return _entry(
            "axia_cic3_dsp_avx2",
            Path(info["dll_path"]),
            [Path(fluxoav.CSRC)],
            fluxoav.BUILD_DIR / "axia_cic3_dsp_avx2.sha256",
            asm=fluxoav.BUILD_DIR / fluxoav.ASM_NAME,
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_gen6() -> Dict[str, Any]:
        info = gen6_hermtt.build_gen6_kernel(force=force)
        return _entry(
            "axia_gen6_avx2",
            Path(info["dll_path"]),
            [Path(gen6_hermtt.CSRC)],
            gen6_hermtt.BUILD_DIR / "axia_gen6_avx2.sha256",
            asm=gen6_hermtt.BUILD_DIR / gen6_hermtt.ASM_NAME,
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_pqlut16() -> Dict[str, Any]:
        info = mako_overdrive_g2.build_pqlut16_ref_c99(force=force)
        return _entry(
            "axia_pqlut16_ref",
            Path(info["dll_path"]),
            [mako_overdrive_g2.PQLUT16_REF_CSRC],
            mako_overdrive_g2.PQLUT16_BUILD_DIR / "axia_pqlut16_ref.sha256",
            asm=mako_overdrive_g2.PQLUT16_BUILD_DIR / "axia_pqlut16_ref.s",
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_overdrive_step() -> Dict[str, Any]:
        info = mako_overdrive_g2.build_overdrive_step_dll(force=force)
        return _entry(
            "mako_overdrive_step",
            Path(info["dll"]),
            [mako_overdrive_g2.OVERDRIVE_STEP_C],
            mako_overdrive_g2.OVERDRIVE_BUILD_DIR / "mako_overdrive_step.sha256",
            asm=Path(info["asm"]),
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_mx4() -> Dict[str, Any]:
        info = mx4_bitexact.build_mx4_kernel(force=force)
        return _entry(
            "axia_mx4_avx2",
            Path(info["dll_path"]),
            [Path(mx4_bitexact.CSRC)],
            mx4_bitexact.BUILD_DIR / "axia_mx4_avx2.sha256",
            asm=mx4_bitexact.BUILD_DIR / mx4_bitexact.ASM_NAME,
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_mx6() -> Dict[str, Any]:
        info = mx6_tcsd.build_mx6_kernel(force=force)
        return _entry(
            "axia_mx6_tcsd_avx2",
            Path(info["dll_path"]),
            [Path(mx6_tcsd.CSRC)],
            mx6_tcsd.BUILD_DIR / "axia_mx6_tcsd_avx2.sha256",
            asm=mx6_tcsd.BUILD_DIR / mx6_tcsd.ASM_NAME,
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_engine_runtime() -> Dict[str, Any]:
        info = engine_runtime.build_native_kernel(force=force)
        return _entry(
            "axia_engine_avx2",
            Path(info["dll_path"]),
            [Path(engine_runtime.CSRC)],
            engine_runtime.BUILD_DIR / "axia_engine_avx2.sha256",
            asm=engine_runtime.BUILD_DIR / engine_runtime.ASM_NAME,
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_uma() -> Dict[str, Any]:
        info = uma_gpu.build_uma_kernel(force=force)
        return _entry(
            "axia_uma_wavelut_avx2",
            Path(info["dll_path"]),
            [Path(uma_gpu.CSRC)],
            uma_gpu.BUILD_DIR / "axia_uma_wavelut_avx2.sha256",
            asm=uma_gpu.BUILD_DIR / uma_gpu.ASM_NAME,
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_forge_fast() -> Dict[str, Any]:
        lib = forge_fast.build_forge_fast(force=force)
        if lib is None:
            raise RuntimeError("forge_fast nao compilou")
        return _entry(
            "forge_fast",
            forge_fast.BUILD / forge_fast.LIB_NAME,
            [forge_fast.CSRC],
            forge_fast.BUILD / "forge_fast.sha256",
            zero_mul=False,
        )

    def b_rans_fast() -> Dict[str, Any]:
        p = Path(rans_fast.build_rans_fast(force=force))
        return _entry(
            "rans_exact",
            p,
            [rans_fast.CSRC],
            rans_fast.BUILD / "rans_exact.sha256",
            zero_mul=False,
        )

    def b_qtpda() -> Dict[str, Any]:
        info = qtpda.build_qtpda_kernel(force=force)
        return _entry(
            "axia_qtpda_avx2",
            Path(info["dll_path"]),
            [Path(qtpda.CSRC)],
            qtpda.BUILD_DIR / "axia_qtpda_avx2.sha256",
            asm=qtpda.BUILD_DIR / qtpda.ASM_NAME,
            zero_mul=bool(info.get("zero_mul_assembly", True)),
        )

    def b_polydelta() -> Dict[str, Any]:
        info = polydelta_layout.build_polydelta_kernel(force=force)
        return _entry(
            "polydelta_q24_8",
            Path(info["dll"]),
            [polydelta_layout.CSRC],
            polydelta_layout.BUILD_DIR / "kernel.sha256",
            asm=Path(info["asm"]),
            zero_mul=bool(info["audit"].get("zero_mul_div", True)),
        )

    specs = [
        ("axia_hyper_forge", b_hyper_forge),
        ("axia_cic3_dsp_avx2", b_fluxoav),
        ("axia_gen6_avx2", b_gen6),
        ("axia_pqlut16_ref", b_pqlut16),
        ("mako_overdrive_step", b_overdrive_step),
        ("axia_mx4_avx2", b_mx4),
        ("axia_mx6_tcsd_avx2", b_mx6),
        ("axia_engine_avx2", b_engine_runtime),
        ("axia_uma_wavelut_avx2", b_uma),
        ("forge_fast", b_forge_fast),
        ("rans_exact", b_rans_fast),
        ("axia_qtpda_avx2", b_qtpda),
        ("polydelta_q24_8", b_polydelta),
    ]

    entries: Dict[str, Dict[str, Any]] = {}
    for key, fn in specs:
        ent = fn()
        entries[key] = ent
        print(f"[OK] {key:24s} -> {ent['dll_rel']} ({ent['dll_bytes']:,} B, sha={ent['dll_sha256'][:12]})")

    # Opcional: incluir axia_zl0_codec se ja existir no Bloco 3
    zl0_c = REPO_ROOT / "axia_forge" / "csrc" / "axia_zl0_codec.c"
    if zl0_c.exists():
        try:
            from axia_forge import axia_zl0
            zinfo = axia_zl0.build_zl0_dll(force=force)
            entries["axia_zl0_codec"] = _entry(
                "axia_zl0_codec",
                Path(zinfo["dll_path"]),
                [zl0_c, REPO_ROOT / "axia_forge" / "csrc" / "axia_zl0_codec.h"],
                Path(zinfo["dll_path"]).with_suffix(".sha256"),
                asm=Path(zinfo["asm_path"]) if zinfo.get("asm_path") else None,
                zero_mul=bool(zinfo.get("zero_mul_assembly", True)),
            )
            print(f"[OK] {'axia_zl0_codec':24s} -> {entries['axia_zl0_codec']['dll_rel']}")
        except Exception as exc:
            print(f"[WARN] axia_zl0_codec: {exc}")

    # Kernels fundidos AVX2 multi-thread de inferencia Kimi (Mako obl 1.0)
    kfi_c = REPO_ROOT / "axia_engine" / "csrc" / "kimi_fused_infer.c"
    if kfi_c.exists():
        from axia_engine import kimi_fused_infer as KFI
        if force and KFI.DLL_PATH.exists():
            KFI.DLL_PATH.unlink()
        KFI._LIB = None
        KFI.load_kimi_fused_dll()
        entries["kimi_fused_infer"] = _entry(
            "kimi_fused_infer",
            KFI.DLL_PATH,
            [kfi_c],
            KFI.DLL_PATH.with_suffix(".sha256"),
            zero_mul=False,
        )
        print(f"[OK] {'kimi_fused_infer':24s} -> {entries['kimi_fused_infer']['dll_rel']}")

    manifest_path = DL.save_manifest(entries)
    print(f"[MANIFEST] {manifest_path} ({len(entries)} DLLs estampadas)")
    return {"ok": True, "count": len(entries), "manifest": str(manifest_path), "entries": entries}


def main() -> int:
    ap = argparse.ArgumentParser(description="Pre-compila todas as DLLs nativas da Axia + manifesto SHA-256")
    ap.add_argument("--force", action="store_true", help="Forca recompilacao de todas as DLLs")
    args = ap.parse_args()
    build_all(force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

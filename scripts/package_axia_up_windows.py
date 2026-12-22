"""Empacotador Windows standalone do `axia up` (runtime nativo Stage2 + Aria Studio).

Gera um diretório distribuível (e ZIP opcional) com:
  - axia_native.exe (entrada/runtime nativo C99)
  - axia_stage2.exe (compilador auto-hospedado DDC)
  - axia_c0.exe (compilador semente Stage0_C99)
  - runtime C99 (axia_native.h, axia_blake3.h) + programas .ax de exemplo
  - axia_up.cmd (launcher 1 passo; usa runtime nativo e delega UI ao host Python quando presente)
  - SHA256SUMS.txt
Uso: python scripts/package_axia_up_windows.py [--out dist/Axia-Native-0.6.6] [--zip]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

VERSION = "0.7.0"


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build_package(out_dir: Path, make_zip: bool = False) -> dict:
    from axia_native.selfhost import (
        BUILD_DIR, PROGRAMS_DIR, RUNTIME_DIR, ensure_native_entry, ensure_stage0_c99, ensure_stage2_compiler,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    s0 = ensure_stage0_c99()
    s2 = ensure_stage2_compiler()
    ent = ensure_native_entry()
    copied = {}
    for label, src in (("axia_native.exe", ent["exe"]), ("axia_stage2.exe", s2["exe"]), ("axia_c0.exe", s0["exe"])):
        dst = out_dir / label
        shutil.copy2(src, dst)
        copied[label] = {"bytes": dst.stat().st_size, "sha256": _sha256(dst)}
    for name in ("axia_native.h", "axia_blake3.h"):
        shutil.copy2(RUNTIME_DIR / name, out_dir / name)
    (out_dir / "programs").mkdir(exist_ok=True)
    for p in sorted(PROGRAMS_DIR.glob("*.ax")):
        shutil.copy2(p, out_dir / "programs" / p.name)
    launcher = (
        "@echo off\r\n"
        "setlocal\r\n"
        "set HERE=%~dp0\r\n"
        "if not defined AXIA_NATIVE_RUNTIME set AXIA_NATIVE_RUNTIME=%HERE%\r\n"
        "\"%HERE%axia_native.exe\" status\r\n"
        "if /I \"%~1\"==\"--native-status\" exit /b %ERRORLEVEL%\r\n"
        "if exist \"%HERE%..\\..\\aria\\app\\aria_desktop.ax\" (\r\n"
        "  pushd \"%HERE%..\\..\"\r\n"
        "  python -m axia_lang up %*\r\n"
        "  popd\r\n"
        ") else (\r\n"
        "  echo [axia up] runtime nativo pronto. Para a UI completa use o pacote Axia+Aria com Python.\r\n"
        "  echo [axia up] exemplo: \"%HERE%axia_native.exe\" run \"%HERE%programs\\hello.ax\"\r\n"
        ")\r\n"
    )
    (out_dir / "axia_up.cmd").write_text(launcher, encoding="utf-8", newline="\n")
    readme = (
        f"Axia Native {VERSION} — pacote standalone Windows do axia up\n"
        "1) axia_up.cmd             -> status nativo + Aria Studio em 1 passo\n"
        "2) axia_native.exe run ... -> executa .ax no runtime nativo (sem python.exe)\n"
        "3) axia_native.exe status  -> status JSON do runtime\n"
        "4) axia_stage2.exe version -> compilador auto-hospedado Stage2 (DDC)\n"
    )
    (out_dir / "LEIA-ME.txt").write_text(readme, encoding="utf-8")
    lines = []
    for p in sorted(out_dir.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            lines.append(f"{_sha256(p)}  {p.relative_to(out_dir).as_posix()}")
    (out_dir / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    zip_path = None
    if make_zip:
        zip_path = out_dir.parent / (out_dir.name + "-windows.zip")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(out_dir.rglob("*")):
                if p.is_file():
                    zf.write(p, arcname=out_dir.name + "/" + p.relative_to(out_dir).as_posix())
    return {
        "ok": True, "version": VERSION, "out_dir": str(out_dir), "zip": str(zip_path) if zip_path else None,
        "files": sorted(p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*") if p.is_file()),
        "binaries": copied,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Empacotador Windows standalone do axia up")
    ap.add_argument("--out", default=str(REPO_ROOT / "dist" / f"Axia-Native-{VERSION}"))
    ap.add_argument("--zip", action="store_true")
    args = ap.parse_args(argv)
    res = build_package(Path(args.out), make_zip=args.zip)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

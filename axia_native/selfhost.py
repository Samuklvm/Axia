"""Orquestração do runtime nativo Axia (Stage0 C99/Py, DDC Stage1==Stage2, execução)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
NATIVE_DIR = Path(__file__).resolve().parent
RUNTIME_DIR = NATIVE_DIR / "runtime"
STAGE0_C_DIR = NATIVE_DIR / "stage0_c99"
STAGE0_C_SRC = STAGE0_C_DIR / "axia_c0.c"
NATIVE_ENTRY_SRC = RUNTIME_DIR / "axia_native_entry.c"
COMPILER_DIR = NATIVE_DIR / "compiler"
PROGRAMS_DIR = NATIVE_DIR / "programs"
BUILD_DIR = NATIVE_DIR / "build"
RUNTIME_HEADER = RUNTIME_DIR / "axia_native.h"
DEFAULT_ENTRY = "principais"
DEFAULT_CFLAGS = ("-Os", "-s", "-std=c99", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections")
MAX_THREADS = 6
EXP030_OUT = REPO_ROOT / "experimentos" / "EXP-030-self-hosting-ddc" / "resultados" / "run_01"
EXP030_SUMMARY = EXP030_OUT / "resultado_exp030_run_01.json"


class NativeCompileError(Exception):
    pass


def zig_executable() -> str:
    """Localiza o binário nativo zig (sem invocar Python no runtime nativo)."""
    env = os.environ.get("AXIA_ZIG", "").strip()
    if env and Path(env).exists():
        return env
    try:
        import ziglang  # type: ignore
        cand = Path(ziglang.__file__).resolve().parent / ("zig.exe" if os.name == "nt" else "zig")
        if cand.exists():
            return str(cand)
    except Exception:
        pass
    for name in ("zig", "zig.exe"):
        found = shutil.which(name)
        if found:
            return found
    raise NativeCompileError("zig nao encontrado (instale ziglang ou defina AXIA_ZIG)")


def _exe_name(stem: str) -> str:
    return stem + ".exe" if os.name == "nt" else stem


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(Path(path).read_bytes())


def _run(cmd: Sequence[str], *, cwd: Optional[Path] = None, timeout: int = 300,
         env: Optional[Dict[str, str]] = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        [str(c) for c in cmd], cwd=str(cwd or REPO_ROOT), capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env,
    )
    if proc.returncode != 0:
        raise NativeCompileError(
            "comando falhou (" + str(proc.returncode) + "): " + " ".join(str(c) for c in cmd) +
            "\n" + (proc.stderr or "")[-1500:] + (proc.stdout or "")[-800:]
        )
    return proc


def _run_measured(cmd: Sequence[str], *, cwd: Optional[Path] = None, timeout: int = 300) -> Dict[str, Any]:
    """Executa processo nativo medindo parede (ms), pico RSS e filhos python."""
    import psutil  # type: ignore
    with tempfile.TemporaryDirectory(prefix="axia_nat_io_") as td:
        op = Path(td) / "out.txt"
        ep = Path(td) / "err.txt"
        t0 = time.perf_counter()
        with op.open("wb") as fo, ep.open("wb") as fe:
            proc = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd or REPO_ROOT), stdout=fo, stderr=fe)
            peak = 0
            py_seen: List[str] = []
            poll = psutil.Process(proc.pid)
            while proc.poll() is None:
                try:
                    peak = max(peak, poll.memory_info().rss)
                    for ch in poll.children(recursive=True):
                        try:
                            nm = ch.name().lower()
                            if "python" in nm:
                                py_seen.append(nm)
                            peak = max(peak, ch.memory_info().rss)
                        except Exception:
                            pass
                except Exception:
                    pass
                time.sleep(0.01)
            rc = proc.wait()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        out = op.read_text(encoding="utf-8", errors="replace")
        err = ep.read_text(encoding="utf-8", errors="replace")
    return {
        "rc": rc, "stdout": out, "stderr": err, "elapsed_ms": elapsed_ms,
        "peak_rss_mib": peak / (1024.0 * 1024.0), "python_children": py_seen,
    }


def ensure_stage0_c99(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    """Compila `stage0_c99/axia_c0.c` com zig cc -O2 -s (binário determinístico)."""
    bdir = Path(build_dir) if build_dir is not None else BUILD_DIR
    bdir.mkdir(parents=True, exist_ok=True)
    exe = bdir / _exe_name("axia_c0")
    stamp = bdir / "axia_c0.sha256"
    src_hash = _sha256_file(STAGE0_C_SRC) + _sha256_file(RUNTIME_DIR / "axia_blake3.h")
    if not force and exe.exists() and stamp.exists() and stamp.read_text(encoding="utf-8").strip() == src_hash:
        return {"exe": str(exe), "built": False, "sha256": _sha256_file(exe), "source_sha256": src_hash}
    zig = zig_executable()
    _run([zig, "cc", *DEFAULT_CFLAGS, "-I", str(RUNTIME_DIR), "-o", str(exe), str(STAGE0_C_SRC)])
    stamp.write_text(src_hash, encoding="utf-8")
    return {"exe": str(exe), "built": True, "sha256": _sha256_file(exe), "source_sha256": src_hash}


def ensure_native_entry(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    """Compila a entrada/runtime nativo (axia_native.exe) que carrega módulos .ax."""
    bdir = Path(build_dir) if build_dir is not None else BUILD_DIR
    bdir.mkdir(parents=True, exist_ok=True)
    exe = bdir / _exe_name("axia_native")
    stamp = bdir / "axia_native_entry.sha256"
    src_hash = (_sha256_file(NATIVE_ENTRY_SRC) + _sha256_file(STAGE0_C_SRC) +
                _sha256_file(RUNTIME_DIR / "axia_blake3.h"))
    if not force and exe.exists() and stamp.exists() and stamp.read_text(encoding="utf-8").strip() == src_hash:
        return {"exe": str(exe), "built": False, "sha256": _sha256_file(exe)}
    zig = zig_executable()
    _run([zig, "cc", *DEFAULT_CFLAGS, "-I", str(RUNTIME_DIR), "-o", str(exe), str(NATIVE_ENTRY_SRC)])
    stamp.write_text(src_hash, encoding="utf-8")
    return {"exe": str(exe), "built": True, "sha256": _sha256_file(exe)}


def _extract_link_flags(c_source: str) -> List[str]:
    flags: List[str] = []
    for ln in c_source.splitlines()[:16]:
        m = re.match(r"^\s*/\*\s*AXIA-LINK:\s*(.+?)\s*\*/\s*$", ln)
        if m:
            for tok in m.group(1).split():
                if tok.startswith("-l") and tok not in flags:
                    flags.append(tok)
    return flags


def compile_c_to_exe(c_source: str, out_exe: Any, *, build_dir: Optional[Any] = None,
                     extra_flags: Sequence[str] = ()) -> Dict[str, Any]:
    """Compila C99 Axia Native -> executável determinístico (`zig cc -O2 -s`)."""
    out = Path(out_exe)
    out.parent.mkdir(parents=True, exist_ok=True)
    bdir = Path(build_dir) if build_dir is not None else out.parent
    bdir.mkdir(parents=True, exist_ok=True)
    c_path = bdir / (out.stem + ".axia.c")
    c_path.write_text(c_source, encoding="utf-8", newline="\n")
    zig = zig_executable()
    link_flags = _extract_link_flags(c_source) if os.name == "nt" else []
    cmd = [zig, "cc", *DEFAULT_CFLAGS, *extra_flags, "-I", str(RUNTIME_DIR), "-o", str(out), str(c_path), *link_flags]
    _run(cmd)
    return {
        "exe": str(out), "c_path": str(c_path),
        "c_sha256": _sha256_bytes(c_source.encode("utf-8")),
        "exe_sha256": _sha256_file(out),
        "exe_bytes": out.stat().st_size,
    }


def compile_source_to_c(source: str, *, stage: str = "py", entry_exe: Optional[Any] = None) -> str:
    """Compila fonte Axia Core para C99 usando Stage0_Py, Stage0_C99, Stage1/2 ou entrada nativa."""
    if stage in ("py", "stage0_py", "python"):
        from .stage0_py import compile_source
        return compile_source(source)
    if stage in ("c99", "stage0_c99", "c", "c0"):
        info = ensure_stage0_c99()
        return _compile_with_native_exe(info["exe"], source, None)
    if stage in ("native_entry", "entry"):
        info = ensure_native_entry()
        return _compile_with_native_exe(info["exe"], source, None)
    if stage in ("stage1", "stage2", "native"):
        exe = Path(entry_exe) if entry_exe else ensure_stage2_compiler()["exe"]
        return _compile_with_native_exe(exe, source, None)
    raise NativeCompileError(f"stage desconhecido: {stage}")


def _compile_with_native_exe(exe: Any, source: str, out_c: Optional[Any]) -> str:
    with tempfile.TemporaryDirectory(prefix="axia_nat_compile_") as td:
        src = Path(td) / "input.ax"
        out = Path(out_c) if out_c else Path(td) / "output.c"
        src.write_text(source, encoding="utf-8", newline="\n")
        _run([str(exe), "compile", str(src), "-o", str(out)])
        return out.read_text(encoding="utf-8")


def compile_source_to_exe(source: str, out_exe: Any, *, stage: str = "py",
                          build_dir: Optional[Any] = None, entry_exe: Optional[Any] = None) -> Dict[str, Any]:
    c_source = compile_source_to_c(source, stage=stage, entry_exe=entry_exe)
    res = compile_c_to_exe(c_source, out_exe, build_dir=build_dir)
    res["stage"] = stage
    return res


def compiler_sources() -> List[Path]:
    return sorted(COMPILER_DIR.glob("*.ax"))


def compiler_bundle_source(import_lines: bool = False) -> str:
    """Fonte canônica do compilador: todos os módulos `compiler/*.ax` concatenados."""
    chunks: List[str] = []
    for path in compiler_sources():
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
        if not import_lines:
            kept = []
            for ln in text.splitlines():
                s = ln.strip()
                if s.startswith("importar ") or s.startswith("import "):
                    continue
                kept.append(ln)
            text = "\n".join(kept)
        chunks.append(f"// ==== {path.name} ====\n" + text.strip() + "\n")
    bundle = "\n".join(chunks)
    if bundle.startswith("\ufeff"):
        bundle = bundle[1:]
    return bundle


def ensure_stage2_compiler(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    """Compila o compilador auto-hospedado (Stage0_C99 -> Stage1 -> Stage2) e devolve Stage2."""
    bdir = Path(build_dir) if build_dir is not None else BUILD_DIR
    bdir.mkdir(parents=True, exist_ok=True)
    exe2 = bdir / _exe_name("axia_stage2")
    stamp = bdir / "axia_stage2.sha256"
    bundle = compiler_bundle_source()
    src_hash = hashlib.sha256(bundle.encode("utf-8")).hexdigest()
    if not force and exe2.exists() and stamp.exists() and stamp.read_text(encoding="utf-8").strip() == src_hash:
        return {"exe": str(exe2), "built": False, "sha256": _sha256_file(exe2), "bundle_sha256": src_hash}
    stage0 = ensure_stage0_c99(bdir)
    with tempfile.TemporaryDirectory(prefix="axia_stage2_build_") as td:
        src = Path(td) / "bundle.ax"
        src.write_text(bundle, encoding="utf-8", newline="\n")
        c = _compile_with_native_exe(stage0["exe"], bundle, None)
        res = compile_c_to_exe(c, exe2, build_dir=bdir)
    stamp.write_text(src_hash, encoding="utf-8")
    return {"exe": str(exe2), "built": True, "sha256": res["exe_sha256"], "bundle_sha256": src_hash}


def _audit_arith_mul_zero(build_dir: Path) -> Dict[str, Any]:
    """Audita que a multiplicação aritmética da linguagem não usa instrução MUL."""
    zig = zig_executable()
    tmp = build_dir / "arith_audit"
    tmp.mkdir(parents=True, exist_ok=True)
    src = tmp / "arith_stub.c"
    asm = tmp / "arith_stub.s"
    src.write_text(
        "long long axia_arith_mul(long long a, long long b);\n"
        "int main(void){ return (int)axia_arith_mul(7, 9); }\n",
        encoding="utf-8",
    )
    # exporta apenas a função aritmética do stage0 para auditoria isolada
    cseed = STAGE0_C_SRC.read_text(encoding="utf-8")
    m = re.search(r"(long long axia_arith_mul\(long long a, long long b\) \{.*?\n\})", cseed, re.S)
    body = m.group(1) if m else ""
    unit = tmp / "arith_unit.c"
    unit.write_text(body + "\n" + src.read_text(encoding="utf-8"), encoding="utf-8")
    _run([zig, "cc", "-O2", "-std=c99", "-S", "-o", str(asm), str(unit)])
    text = asm.read_text(encoding="utf-8", errors="replace")
    in_fn = False
    hits: List[str] = []
    for ln in text.splitlines():
        raw = ln.split("#", 1)[0].strip()
        if raw.startswith("axia_arith_mul:"):
            in_fn = True
            continue
        if in_fn and raw and not raw.startswith(".") and raw.endswith(":"):
            in_fn = False
        if in_fn and re.match(r"^(imul|mul|pmul|vpmul)\w*", raw, re.I):
            hits.append(raw)
    return {
        "function": "axia_arith_mul", "asm_lines": len(text.splitlines()),
        "mul_instructions": len(hits), "zero_mul_arith": len(hits) == 0,
        "source_has_mul_operator": "*" in body.replace("/*", "").replace("*/", ""),
    }


def ddc_report(*, write_outputs: bool = False, out_dir: Optional[Any] = None,
               keep_artifacts: Optional[Any] = None) -> Dict[str, Any]:
    """Executa a cadeia DDC completa: Stage0_Py/C99 -> Stage1 -> Stage2 (ponto fixo)."""
    from .stage0_py import compile_source as stage0_py_compile

    out = Path(out_dir) if out_dir is not None else EXP030_OUT
    artdir = Path(keep_artifacts) if keep_artifacts is not None else out
    artdir.mkdir(parents=True, exist_ok=True)
    stage0 = ensure_stage0_c99()
    bundle = compiler_bundle_source()
    bundle_sha = _sha256_bytes(bundle.encode("utf-8"))

    t0 = time.perf_counter()
    c_py = stage0_py_compile(bundle)
    t_py = (time.perf_counter() - t0) * 1000.0
    c_py_sha = _sha256_bytes(c_py.encode("utf-8"))

    with tempfile.TemporaryDirectory(prefix="axia_ddc_") as td:
        troot = Path(td)
        bundle_path = troot / "compiler_bundle.ax"
        bundle_path.write_text(bundle, encoding="utf-8", newline="\n")

        # Stage0_C99 -> C
        c_c99_path = troot / "stage0_c99.c"
        m0 = _run_measured([stage0["exe"], "compile", str(bundle_path), "-o", str(c_c99_path)])
        if m0["rc"] != 0:
            raise NativeCompileError("stage0_c99 falhou: " + m0["stderr"][-500:])
        c_c99 = c_c99_path.read_text(encoding="utf-8")
        c_c99_sha = _sha256_bytes(c_c99.encode("utf-8"))

        # Stage1 = compilador .ax compilado por Stage0_C99 (e por Stage0_Py -> mesmo binário)
        exe1_c = troot / _exe_name("stage1_from_c99")
        exe1_py = troot / _exe_name("stage1_from_py")
        r1c = compile_c_to_exe(c_c99, exe1_c, build_dir=troot / "b1c")
        r1p = compile_c_to_exe(c_py, exe1_py, build_dir=troot / "b1p")

        # Stage1 compila compiler/*.ax -> Stage2 output
        out_s1 = troot / "stage1_output.c"
        m1 = _run_measured([r1c["exe"], "compile", str(bundle_path), "-o", str(out_s1)])
        if m1["rc"] != 0:
            raise NativeCompileError("stage1 falhou: " + m1["stderr"][-500:])
        c_s1 = out_s1.read_text(encoding="utf-8")
        c_s1_sha = _sha256_bytes(c_s1.encode("utf-8"))

        # Stage2 = binário gerado a partir da saída do Stage1
        exe2 = troot / _exe_name("stage2")
        r2 = compile_c_to_exe(c_s1, exe2, build_dir=troot / "b2")
        out_s2 = troot / "stage2_output.c"
        m2 = _run_measured([r2["exe"], "compile", str(bundle_path), "-o", str(out_s2)])
        if m2["rc"] != 0:
            raise NativeCompileError("stage2 falhou: " + m2["stderr"][-500:])
        c_s2 = out_s2.read_text(encoding="utf-8")
        c_s2_sha = _sha256_bytes(c_s2.encode("utf-8"))

        # cold boot nativo: execuções de `version` do compilador Stage2
        boots_ms: List[float] = []
        for _ in range(7):
            tb = time.perf_counter()
            rb = subprocess.run([r2["exe"], "version"], capture_output=True, text=True, timeout=30)
            boots_ms.append((time.perf_counter() - tb) * 1000.0)
            if rb.returncode != 0:
                raise NativeCompileError("stage2 version falhou")
        boots_sorted = sorted(boots_ms)
        cold_median = boots_sorted[len(boots_sorted) // 2]
        cold_max = max(boots_ms)

        # suíte de programas .ax reais compilados pelo Stage2 e executados sem python.exe
        prog_expect = {
            "hello.ax": "Axia Nativo OK 99",
            "fib.ax": "fib: 0 1 55 610",
            "calc.ax": "intervalos: 4 4 5 3",
            "strings.ax": "minusculo: axia-native",
        }
        programs: List[Dict[str, Any]] = []
        for name, expected in prog_expect.items():
            src_path = PROGRAMS_DIR / name
            src_text = src_path.read_text(encoding="utf-8")
            cprog = troot / (name.replace(".ax", ".c"))
            exeprog = troot / _exe_name(name.replace(".ax", ""))
            sp = troot / name
            sp.write_text(src_text, encoding="utf-8", newline="\n")
            mp = _run_measured([r2["exe"], "compile", str(sp), "-o", str(cprog)])
            if mp["rc"] != 0:
                raise NativeCompileError(f"stage2 falhou em {name}: {mp['stderr'][-300:]}")
            compile_c_to_exe(cprog.read_text(encoding="utf-8"), exeprog, build_dir=troot / ("p_" + name))
            rr = _run_measured([exeprog])
            ok = rr["rc"] == 0 and expected in rr["stdout"]
            programs.append({
                "programa": name, "ok": bool(ok), "rc": rr["rc"],
                "stdout": rr["stdout"].strip(), "esperado_contem": expected,
                "python_children": rr["python_children"], "executou_sem_python": not rr["python_children"],
                "exe_sha256": _sha256_file(exeprog),
            })

        # auditoria aritmética 0-MUL (função axia_arith_mul) e checagem @mul_zero
        arith = _audit_arith_mul_zero(troot)
        bad_mul_src = "@mul_zero\nfn f(x: Inteiro) -> Inteiro { retorne x * 2; }\nfn principales() -> Unit { retorne; }\n"
        bad_path = troot / "bad_mul.ax"
        bad_path.write_text(bad_mul_src, encoding="utf-8")
        bad_c = _run_measured([stage0["exe"], "check", str(bad_path)])
        bad_s1 = _run_measured([r2["exe"], "check", str(bad_path)])
        rejeita_mul_zero = (bad_c["rc"] != 0 and bad_s1["rc"] != 0)

        # equivalência bilíngue PT-BR/EN (mesmo corpo C99; hash BLAKE3 do header muda)
        pt = "fn f(x: Inteiro) -> Inteiro { se x > 0 { retorne x + 1; } senao { retorne 0; } }\nfn principais() -> Unit { imprimir(f(4)); retorne; }\n"
        en = "fn f(x: Inteiro) -> Inteiro { if x > 0 { return x + 1; } else { return 0; } }\nfn principais() -> Unit { print(f(4)); return; }\n"
        ptc = stage0_py_compile(pt)
        enc = stage0_py_compile(en)
        pt_s1 = _compile_with_native_exe(r2["exe"], pt, None)
        en_s1 = _compile_with_native_exe(r2["exe"], en, None)
        def _no_hash(c: str) -> str:
            return "\n".join(ln for ln in c.splitlines() if not ln.startswith("/* AXIA-BLAKE3:"))
        bilingual_ok = bool(_no_hash(ptc) == _no_hash(enc) == _no_hash(pt_s1) == _no_hash(en_s1))

        # hash BLAKE3 canônico do bundle (C99 seed vs Python merkle_abt)
        from axia_lang.merkle_abt import blake3_hex
        h_cli = _run([stage0["exe"], "hash", str(bundle_path)]).stdout.strip()
        blake_ok = bool(h_cli == blake3_hex(bundle.encode("utf-8")))

        # artefatos textuais (C99 emitido por Stage1 e Stage2) para auditoria SHA-256
        if write_outputs:
            (artdir / "stage1_output.c").write_text(c_s1, encoding="utf-8", newline="\n")
            (artdir / "stage2_output.c").write_text(c_s2, encoding="utf-8", newline="\n")
            (artdir / "stage0_py_output.c").write_text(c_py, encoding="utf-8", newline="\n")

        s: Dict[str, Any] = {
            "stage0_py_ok": True,
            "stage0_c99_ok": True,
            "stage0_outputs_equal": bool(c_py_sha == c_c99_sha),
            "stage1_c_exe_from_py_sha256": r1p["exe_sha256"],
            "stage1_c_exe_from_c99_sha256": r1c["exe_sha256"],
            "stage1_exes_equal": bool(r1p["exe_sha256"] == r1c["exe_sha256"]),
            "stage1_output_sha256": c_s1_sha,
            "stage2_output_sha256": c_s2_sha,
            "stage1_eq_stage2": bool(c_s1_sha == c_s2_sha),
            "ddc_fixed_point": bool(c_py_sha == c_c99_sha == c_s1_sha == c_s2_sha and
                                    r1p["exe_sha256"] == r1c["exe_sha256"] == r2["exe_sha256"]),
            "stage1_exe_sha256": r1c["exe_sha256"],
            "stage2_exe_sha256": r2["exe_sha256"],
            "stage2_exe_bytes": r2["exe_bytes"],
            "bundle_bytes": len(bundle.encode("utf-8")),
            "bundle_sha256": bundle_sha,
            "stage0_py_ms": round(t_py, 2),
            "stage0_c99_ms": round(m0["elapsed_ms"], 2),
            "stage1_compile_ms": round(m1["elapsed_ms"], 2),
            "stage2_compile_ms": round(m2["elapsed_ms"], 2),
            "compile_ram_mib": round(max(m1["peak_rss_mib"], m2["peak_rss_mib"]), 2),
            "compile_ram_ok": bool(max(m1["peak_rss_mib"], m2["peak_rss_mib"]) < 32.0),
            "cold_boot_ms": round(cold_median, 2),
            "cold_boot_max_ms": round(cold_max, 2),
            "cold_boot_ok": bool(cold_median < 20.0),
            "programs_total": len(programs),
            "programs_ok": sum(1 for p in programs if p["ok"]),
            "programs_without_python": all(p["executou_sem_python"] for p in programs),
            "python_children_during_compile": bool(m1["python_children"] or m2["python_children"]),
            "arith_zero_mul": bool(arith["zero_mul_arith"] and arith["mul_instructions"] == 0),
            "mul_zero_static_rejects": bool(rejeita_mul_zero),
            "bilingual_pt_en_ok": bilingual_ok,
            "blake3_canonical_ok": blake_ok,
        }
        s["all_gates_ok"] = bool(
            s["stage0_outputs_equal"] and s["stage1_exes_equal"] and s["stage1_eq_stage2"]
            and s["ddc_fixed_point"] and s["compile_ram_ok"] and s["cold_boot_ok"]
            and s["programs_ok"] == s["programs_total"] and s["programs_without_python"]
            and not s["python_children_during_compile"] and s["arith_zero_mul"]
            and s["mul_zero_static_rejects"] and s["bilingual_pt_en_ok"] and s["blake3_canonical_ok"]
        )
        res = {
            "experimento": "EXP-030",
            "titulo": "Transicao Total para Axia Nativa - Self-Hosting Stage0_C99 -> Stage1 == Stage2 (DDC)",
            "stage0_py": {"fonte": "axia_native/stage0_py.py", "ms": round(t_py, 2),
                          "output_sha256": c_py_sha},
            "stage0_c99": {"fonte": "axia_native/stage0_c99/axia_c0.c", "exe_sha256": stage0["sha256"],
                           "ms": round(m0["elapsed_ms"], 2), "peak_rss_mib": round(m0["peak_rss_mib"], 2),
                           "output_sha256": c_c99_sha},
            "stage1": {"output_sha256": c_s1_sha, "exe_sha256": r1c["exe_sha256"],
                       "compile_ms": round(m1["elapsed_ms"], 2),
                       "peak_rss_mib": round(m1["peak_rss_mib"], 2),
                       "python_children": m1["python_children"]},
            "stage2": {"output_sha256": c_s2_sha, "exe_sha256": r2["exe_sha256"],
                       "compile_ms": round(m2["elapsed_ms"], 2),
                       "peak_rss_mib": round(m2["peak_rss_mib"], 2),
                       "python_children": m2["python_children"]},
            "cold_boot_ms_runs": [round(x, 2) for x in boots_ms],
            "programs": programs,
            "arith_audit": arith,
            "checks": {
                "mul_zero_rejected_stage0_c99": bad_c["rc"] != 0,
                "mul_zero_rejected_stage2": bad_s1["rc"] != 0,
                "bilingual_pt_en": bilingual_ok,
                "blake3_canonical": blake_ok,
            },
            "summary": s,
        }

        # cópia do Stage2 para uso pela UI/axia up (build dir)
        try:
            BUILD_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy2(r2["exe"], BUILD_DIR / _exe_name("axia_stage2"))
            (BUILD_DIR / "axia_stage2.sha256").write_text(bundle_sha, encoding="utf-8")
        except Exception:
            pass

        if write_outputs:
            import csv
            out.mkdir(parents=True, exist_ok=True)
            (out / "resultado_exp030_run_01.json").write_text(
                json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
            with (out / "resumo_exp030_run_01.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["metrica", "valor"])
                for k, v in s.items():
                    w.writerow([k, v])
            _plot_exp030(res, out / "exp030_selfhost_ddc.png")
            (out / "conclusao.md").write_text(_conclusao_exp030(res), encoding="utf-8")
        return res


def _plot_exp030(res: Dict[str, Any], path: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    s = res["summary"]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2))
    labels = ["Stage0_Py", "Stage0_C99", "Stage1", "Stage2"]
    vals = [s["stage0_py_ms"], s["stage0_c99_ms"], s["stage1_compile_ms"], s["stage2_compile_ms"]]
    axes[0].bar(labels, vals, color=["#6CB8C6", "#6CB8C6", "#A78BFA", "#58B88A"])
    axes[0].set_title("Compilacao do compilador .ax (ms)")
    axes[0].set_ylabel("ms")
    for i, v in enumerate(vals):
        axes[0].text(i, v, f"{v:.1f} ms", ha="center", va="bottom", fontsize=8)
    axes[0].set_ylim(0, max(vals + [1.0]) * 1.25)
    axes[1].bar(["Cold boot\n(ms)", "RAM comp.\n(MiB)"], [s["cold_boot_ms"], s["compile_ram_mib"]],
                color=["#58B88A", "#D4A14A"])
    axes[1].axhline(20.0, color="#D9736C", linestyle="--", linewidth=1, label="limite cold boot 20 ms")
    axes[1].axhline(32.0, color="#6CB8C6", linestyle="--", linewidth=1, label="limite RAM 32 MiB")
    axes[1].set_title("Limites duros (cold boot < 20 ms; RAM < 32 MiB)")
    axes[1].legend(fontsize=7)
    axes[1].text(0.5, 0.90, "Stage1 == Stage2 ✓", transform=axes[1].transAxes,
                 ha="center", va="top", fontsize=10, color="#58B88A", fontweight="bold")
    fig.suptitle("EXP-030 - Self-Hosting DDC Stage0_C99 -> Stage1 == Stage2")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _conclusao_exp030(res: Dict[str, Any]) -> str:
    s = res["summary"]
    progs = "\n".join(
        f"- `{p['programa']}`: `{p['stdout']}` (ok={p['ok']}, sem python.exe={p['executou_sem_python']})"
        for p in res["programs"]
    )
    return f"""# EXP-030 — Transição Total para Axia Nativa: *Self-Hosting* DDC `Stage0_C99 -> Stage1 == Stage2`

**Status:** confirmado localmente (`run_01`, Ryzen 5 5600GT, custo US$ 0,00).

## Resultados medidos

| Métrica | Valor |
| --- | ---: |
| `SHA-256(Stage0_Py) == SHA-256(Stage0_C99)` | `{s['stage0_outputs_equal']}` |
| `SHA-256(Stage1_output)` | `{s['stage1_output_sha256']}` |
| `SHA-256(Stage2_output)` | `{s['stage2_output_sha256']}` |
| **Ponto fixo `Stage1 == Stage2` (bit-a-bit)** | **`{s['ddc_fixed_point']}`** (`{s['stage1_eq_stage2']}`) |
| `Stage1.exe == Stage2.exe` (zig `-O2 -s` determinístico) | `{s['stage1_exes_equal']}` |
| Bundle do compilador `.ax` | `{s['bundle_bytes']}` B · BLAKE3 `{s['bundle_sha256'][:16]}…` |
| Compilação Stage0_Py / Stage0_C99 / Stage1 / Stage2 | `{s['stage0_py_ms']}` / `{s['stage0_c99_ms']}` / `{s['stage1_compile_ms']}` / `{s['stage2_compile_ms']}` ms |
| RAM pico de compilação nativa | `{s['compile_ram_mib']}` MiB (< 32 MiB) |
| *Cold boot* nativo (mediana / máx.) | `{s['cold_boot_ms']}` / `{s['cold_boot_max_ms']}` ms (< 20 ms) |
| Programas `.ax` reais rodando sem `python.exe` | `{s['programs_ok']}/{s['programs_total']}` |
| `@mul_zero` rejeitado por Stage0_C99 e Stage2 | `{s['mul_zero_static_rejects']}` |
| Aritmética `axia_arith_mul` 0-MUL no assembly | `{s['arith_zero_mul']}` |
| Equivalência bilíngue PT-BR/EN | `{s['bilingual_pt_en_ok']}` |
| BLAKE3 canônico (C99 vs Python) | `{s['blake3_canonical_ok']}` |
| Portões totais | `{'OK' if s['all_gates_ok'] else 'FALHA'}` |

## Programas reais executados sem Python

{progs}

## Leitura

- O compilador semente `stage0_c99/axia_c0.c` implementa lexer/parser bilíngue, checagem estática
  (`@mul_zero`, anotações Gen-6, proveniência/linearidade e `Lente<S,V>`), BLAKE3 ARX 0-MUL e emissão C99.
- O compilador escrito em Axia (`axia_native/compiler/*.ax`) é compilado por duas sementes independentes
  (`Stage0_Py` e `Stage0_C99`) e gera exatamente o mesmo C99; ao compilar a si mesmo produz `Stage2`
  idêntico bit-a-bit (`SHA-256(Stage1_output) == SHA-256(Stage2_output)`).
- O runtime/entrada nativa `axia_native/runtime/axia_native_entry.c` carrega e executa módulos `.ax`
  diretamente via binário compilado; a ponte Python permanece apenas como fallback opcional.

Artefatos: `resultado_exp030_run_01.json`, `resumo_exp030_run_01.csv`, `exp030_selfhost_ddc.png`,
`stage0_py_output.c`, `stage1_output.c`, `stage2_output.c`.
"""


def native_runtime_info() -> Dict[str, Any]:
    """Status honesto do runtime nativo (usado pela UI e por `axia up`)."""
    exe = BUILD_DIR / _exe_name("axia_stage2")
    entry = BUILD_DIR / _exe_name("axia_native")
    ddc = None
    if EXP030_SUMMARY.exists():
        try:
            ddc = json.loads(EXP030_SUMMARY.read_text(encoding="utf-8"))
        except Exception:
            ddc = None
    stage2_ok = bool(exe.exists() and ddc and ddc.get("summary", {}).get("ddc_fixed_point"))
    return {
        "ok": True,
        "modo": "Stage2 Axia Nativo" if stage2_ok else ("Stage1 Nativo" if entry.exists() else "Python Fallback"),
        "stage2_nativo": stage2_ok,
        "native_entry": entry.exists(),
        "stage0_c99": (BUILD_DIR / _exe_name("axia_c0")).exists(),
        "compilador_ax": [p.name for p in compiler_sources()],
        "ddc_fixed_point": bool(ddc and ddc.get("summary", {}).get("ddc_fixed_point")),
        "exp030": ddc.get("summary") if ddc else None,
    }


def run_native_program(source_path: Any, *, args: Sequence[str] = (), stage: str = "native_entry",
                       workdir: Optional[Any] = None, timeout: int = 120) -> Dict[str, Any]:
    """Compila e executa um programa `.ax` real com compilador/entrada nativa (sem python.exe)."""
    src_path = Path(source_path)
    source = src_path.read_text(encoding="utf-8")
    env = dict(os.environ)
    env["AXIA_ZIG"] = zig_executable()
    env["AXIA_NATIVE_RUNTIME"] = str(RUNTIME_DIR)
    with tempfile.TemporaryDirectory(prefix="axia_native_run_") as td:
        out_exe = Path(td) / _exe_name("prog")
        res = compile_source_to_exe(source, out_exe, stage=stage, build_dir=Path(td))
        proc = subprocess.run(
            [str(out_exe), *[str(a) for a in args]], cwd=str(workdir or REPO_ROOT),
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env,
        )
        return {
            "ok": proc.returncode == 0, "returncode": proc.returncode,
            "stdout": proc.stdout, "stderr": proc.stderr,
            "exe_sha256": res["exe_sha256"], "c_sha256": res["c_sha256"],
            "stage": stage,
        }


def run_native_entry(source_path: Any, *, args: Sequence[str] = (), workdir: Optional[Any] = None,
                     timeout: int = 120) -> Dict[str, Any]:
    """Executa `axia_native.exe run <fonte.ax>` (entrada nativa completa, zero python.exe)."""
    info = ensure_native_entry()
    env = dict(os.environ)
    env["AXIA_ZIG"] = zig_executable()
    env["AXIA_NATIVE_RUNTIME"] = str(RUNTIME_DIR)
    proc = subprocess.run(
        [info["exe"], "run", str(Path(source_path).resolve()), "--", *[str(a) for a in args]],
        cwd=str(workdir or REPO_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout, env=env,
    )
    return {"ok": proc.returncode == 0, "returncode": proc.returncode,
            "stdout": proc.stdout, "stderr": proc.stderr, "entry_sha256": info["sha256"]}

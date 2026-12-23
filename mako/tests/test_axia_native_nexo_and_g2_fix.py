"""Suíte completa dos Blocos 1..5: Axia Nativa (Nexo 24/7) + Mako Overdrive G2 (Vega 7 PQ-LUT-16).

Valida:
  - Bloco 1: Resolvedor estrito em 2 passagens (função inexistente, aridade/tipo errado rejeitados
             na análise da Axia com código determinístico, linha:coluna, Levenshtein <= 2 e ZERO C);
  - Bloco 2: Stress 1.000.000 iterações de Texto + Lista no binário nativo com RSS <= 4 MiB e
             delta entre iteração 10.000 e 1.000.000 <= 64 KiB (SSO <= 23B + ARC + Arenas O(1));
  - Bloco 3: Ponto flutuante f32/f64 completo (médias móveis 62.45°C / 1.285V, casts `as`,
             formatação `formatar_f64`) + preservação estrita de `@no_mul` (0 MUL/FMUL no asm);
  - Bloco 4: `extern "C"` FFI + `std.win32` + `examples/nexo_sensor_daemon.ax` compilado nativamente
             (< 100 KB, <= 3 MiB RAM estacionária, leitura real do Windows 11);
  - Bloco 5: Shader `pqlut16_wave64_lds_0mul.wgsl` tiled (M_TILE=64, 0 MUL, 0 bank conflicts,
             max_diff == 0 vs C99 0-MUL na Vega 7) + proteções `BitNestTriPlane` / `DCPV-3`.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from axia_engine import mako_overdrive_g2 as G2
from axia_lang.parser import parse_source
from axia_lang.typechecker import AxiaTypeError, check_program
from axia_native import selfhost as SH
from axia_native import stage0_py as S0

REPO_ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------
# BLOCO 1 — Resolvedor estrito em 2 passagens (zero C invocado em erro)
# ---------------------------------------------------------------------------
def test_bloco1_rejeita_funcao_inexistente_e_aridade_antes_do_c(tmp_path):
    src_undef = """
fn calcular_media(a: Inteiro, b: Inteiro) -> Inteiro {
    retorne (a + b) / 2;
}
fn principais() -> Unit {
    let x: Inteiro = funcao_inexistente(1, 2);
    imprimir(x);
    retorne;
}
"""
    # 1) axia_lang typechecker rejeita com AXIA-E1001 + linha:coluna
    with pytest.raises(AxiaTypeError) as exc_lang:
        check_program(parse_source(src_undef), source_name="teste_undef.ax")
    msg_lang = str(exc_lang.value)
    assert "AXIA-E1001" in msg_lang
    assert "funcao_inexistente" in msg_lang
    assert "teste_undef.ax:" in msg_lang

    # 2) Stage0_Py rejeita ANTES de invocar compile_c_to_exe (zero compilador C)
    with mock.patch.object(SH, "compile_c_to_exe", side_effect=AssertionError("C nao deve ser invocado")):
        with pytest.raises(S0.Stage0Error) as exc_s0:
            SH.compile_source_to_exe(src_undef, tmp_path / "nao_existe.exe", stage="py")
    assert exc_s0.value.code == "AXIA-E1001"
    assert "funcao_inexistente" in str(exc_s0.value)
    assert not (tmp_path / "nao_existe.exe").exists()

    # 3) Sugestao automatica Levenshtein <= 2
    src_typo = """
fn calcular_media(a: Inteiro, b: Inteiro) -> Inteiro {
    retorne (a + b) / 2;
}
fn principais() -> Unit {
    let x: Inteiro = calcular_medya(10, 20);
    imprimir(x);
    retorne;
}
"""
    with pytest.raises(S0.Stage0Error) as exc_typo:
        S0.compile_source(src_typo, source_name="typo.ax")
    assert "AXIA-E1001" in str(exc_typo.value)
    assert "calcular_media" in str(exc_typo.value)
    assert "typo.ax:6:" in str(exc_typo.value)

    # 4) Aridade errada e tipo errado rejeitados no Stage0_Py
    src_arity = """
fn soma2(a: Inteiro, b: Inteiro) -> Inteiro { retorne a + b; }
fn principais() -> Unit { imprimir(soma2(1, 2, 3)); retorne; }
"""
    with pytest.raises(S0.Stage0Error) as exc_ar:
        S0.compile_source(src_arity, source_name="arity.ax")
    assert exc_ar.value.code == "AXIA-E1002"

    src_bad_type = """
fn dobra(a: Inteiro) -> Inteiro { retorne a + a; }
fn principais() -> Unit { imprimir(dobra("texto_invalido")); retorne; }
"""
    with pytest.raises(S0.Stage0Error) as exc_ty:
        S0.compile_source(src_bad_type, source_name="badtype.ax")
    assert exc_ty.value.code == "AXIA-E1003"

    # 5) Stage0_C99 (axia_c0.exe) tambem rejeita funcao inexistente + aridade ANTES de gerar .c
    c0 = SH.ensure_stage0_c99()
    p_undef = tmp_path / "undef.ax"
    p_outc = tmp_path / "undef.c"
    p_undef.write_text(src_undef, encoding="utf-8")
    r_c0 = subprocess.run([c0["exe"], "compile", str(p_undef), "-o", str(p_outc)],
                          capture_output=True, text=True, timeout=30)
    assert r_c0.returncode != 0
    assert "AXIA-E1001" in r_c0.stderr
    assert not p_outc.exists()

    p_typo = tmp_path / "typo.ax"
    p_typo.write_text(src_typo, encoding="utf-8")
    r_typo = subprocess.run([c0["exe"], "check", str(p_typo)], capture_output=True, text=True, timeout=30)
    assert r_typo.returncode != 0
    assert "calcular_media" in r_typo.stderr


# ---------------------------------------------------------------------------
# BLOCO 2 — Stress 1.000.000 iterações zero-leak (ARC + SSO + Arenas O(1))
# ---------------------------------------------------------------------------
def test_bloco2_stress_1m_iteracoes_texto_e_lista_zero_leak(tmp_path):
    src = """
importar std.win32;

fn principais() -> Unit {
    // Libera paginas de inicializacao CRT do Windows uma unica vez antes do loop de 1M
    win32.trim_working_set(0);
    let rss_0: f64 = win32.processo_ram_kb(0);
    mut rss_10k: f64 = 0.0;
    mut priv_10k: f64 = 0.0;
    mut rss_1m: f64 = 0.0;
    mut priv_1m: f64 = 0.0;
    mut acc_len: Inteiro = 0;
    mut i: Inteiro = 1;
    enquanto i <= 1000000 {
        let curto: Texto = "62.5 C";
        let longo: Texto = "sensor_temperatura_cpu_pacote_longo_acima_de_23_bytes_" + texto(i);
        let lista: Lista[Texto] = [curto, longo, "ok_sso"];
        acc_len = acc_len + tamanho_texto(longo) + lista_tamanho(lista);
        se i == 10000 {
            rss_10k = win32.processo_ram_kb(0);
            priv_10k = win32.processo_privada_kb(0);
        }
        se i == 1000000 {
            rss_1m = win32.processo_ram_kb(0);
            priv_1m = win32.processo_privada_kb(0);
        }
        i = i + 1;
    }
    // Tambem valida bloco arena O(1)
    mut j: Inteiro = 0;
    enquanto j < 10000 {
        arena tick {
            let s_ar: Texto = "arena_payload_maior_que_23_bytes_ciclo_" + texto(j);
            let l_ar: Lista[Texto] = [s_ar, "1.285 V"];
            acc_len = acc_len + lista_tamanho(l_ar);
        }
        j = j + 1;
    }
    let rss_final: f64 = win32.processo_ram_kb(0);
    let priv_final: f64 = win32.processo_privada_kb(0);
    imprimir("RSS_0_KB=" + formatar_f64(rss_0, 1));
    imprimir("RSS_10K_KB=" + formatar_f64(rss_10k, 1));
    imprimir("RSS_1M_KB=" + formatar_f64(rss_1m, 1));
    imprimir("RSS_FINAL_KB=" + formatar_f64(rss_final, 1));
    imprimir("PRIV_10K_KB=" + formatar_f64(priv_10k, 1));
    imprimir("PRIV_1M_KB=" + formatar_f64(priv_1m, 1));
    imprimir("PRIV_FINAL_KB=" + formatar_f64(priv_final, 1));
    imprimir("ACC=" + texto(acc_len));
    retorne;
}
"""
    exe = tmp_path / ("stress_1m.exe" if os.name == "nt" else "stress_1m")
    res = SH.compile_source_to_exe(src, exe, stage="c99", build_dir=tmp_path)
    assert Path(res["exe"]).exists()
    run = SH._run_measured([exe], timeout=120)
    assert run["rc"] == 0, run["stderr"]
    assert not run["python_children"]

    vals = {}
    for ln in run["stdout"].splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            vals[k.strip()] = v.strip()
    rss_10k_kb = float(vals["RSS_10K_KB"])
    rss_1m_kb = float(vals["RSS_1M_KB"])
    rss_final_kb = float(vals["RSS_FINAL_KB"])
    priv_10k_kb = float(vals["PRIV_10K_KB"])
    priv_1m_kb = float(vals["PRIV_1M_KB"])
    delta_kb = abs(rss_1m_kb - rss_10k_kb)
    delta_priv_kb = abs(priv_1m_kb - priv_10k_kb)

    assert rss_1m_kb / 1024.0 <= 4.0, f"RSS excedeu 4 MiB: {rss_1m_kb / 1024.0:.2f} MiB"
    assert rss_final_kb / 1024.0 <= 4.0, f"RSS final excedeu 4 MiB: {rss_final_kb / 1024.0:.2f} MiB"
    assert run["peak_rss_mib"] <= 4.0, f"Peak RSS externo excedeu 4 MiB: {run['peak_rss_mib']:.2f} MiB"
    assert delta_kb <= 64.0, f"Vazamento detectado entre 10k e 1M: delta={delta_kb:.1f} KiB (> 64 KiB)"
    assert delta_priv_kb <= 64.0, f"Vazamento privado detectado entre 10k e 1M: delta={delta_priv_kb:.1f} KiB"


# ---------------------------------------------------------------------------
# BLOCO 3 — Ponto flutuante f32/f64 nativo + preservação de @no_mul
# ---------------------------------------------------------------------------
def test_bloco3_float_f32_f64_nativo_e_preservacao_no_mul(tmp_path):
    src = """
@no_mul
fn soma_segura(a: Inteiro, b: Inteiro) -> Inteiro {
    retorne a + b + a;
}

fn principais() -> Unit {
    let t1: f64 = 61.20;
    let t2: f64 = 62.45;
    let t3: f64 = 63.70;
    let media_temp: f64 = (t1 + t2 + t3) / 3.0;
    let vcore: f64 = 1.285;
    let step: f64 = 1e-3;
    let v_adj: f64 = vcore + step;
    let ram_used: i64 = 6144;
    let ram_tot: i64 = 16384;
    let ram_pct: f64 = ((ram_used as f64) / (ram_tot as f64)) * 100.0;
    let f32_v: f32 = vcore as f32;
    let back_i: i64 = media_temp as i64;
    let s0: Inteiro = soma_segura(10, 5);
    imprimir("TEMP=" + formatar_f64(media_temp, 2));
    imprimir("VCORE=" + formatar_f64(v_adj, 3));
    imprimir("RAM_PCT=" + formatar_f64(ram_pct, 2));
    imprimir("F32=" + formatar_f64(f32_v as f64, 3));
    imprimir("BACK_I=" + texto(back_i));
    imprimir("SOMA0=" + texto(s0));
    retorne;
}
"""
    exe = tmp_path / ("float_test.exe" if os.name == "nt" else "float_test")
    res = SH.compile_source_to_exe(src, exe, stage="c99", build_dir=tmp_path)
    run = SH._run_measured([exe], timeout=30)
    assert run["rc"] == 0, run["stderr"]
    assert "TEMP=62.45" in run["stdout"]
    assert "VCORE=1.286" in run["stdout"]
    assert "RAM_PCT=37.50" in run["stdout"]
    assert "F32=1.285" in run["stdout"]
    assert "BACK_I=62" in run["stdout"]
    assert "SOMA0=25" in run["stdout"]
    assert run["peak_rss_mib"] < 8.0  # processo Windows mínimo

    # Audita assembly de `ax_fn_soma_segura` (@no_mul): ZERO MUL/IMUL/FMUL/MULSS/MULSD
    asm_path = tmp_path / "float_test.s"
    SH._run([SH.zig_executable(), "cc", "-O2", "-std=c99", "-I", str(SH.RUNTIME_DIR),
             "-S", "-o", str(asm_path), res["c_path"]])
    asm_txt = asm_path.read_text(encoding="utf-8", errors="ignore")
    in_fn = False
    mul_hits = []
    for ln in asm_txt.splitlines():
        raw = ln.split("#", 1)[0].strip()
        if raw.startswith("ax_fn_soma_segura:"):
            in_fn = True
            continue
        if in_fn and raw and not raw.startswith(".") and raw.endswith(":"):
            in_fn = False
        if in_fn and re.match(r"^(imul|mul|pmul|vpmul|fmul|vmul|mulss|mulsd)\w*", raw, re.I):
            mul_hits.append(raw)
    assert len(mul_hits) == 0, f"@no_mul violado no assembly: {mul_hits}"

    # Violacao de @no_mul com float '*' ainda e rejeitada estaticamente
    bad_no_mul = """
@no_mul
fn proibido(x: f64) -> f64 { retorne x * 2.0; }
fn principais() -> Unit { imprimir(proibido(1.5)); retorne; }
"""
    with pytest.raises(S0.Stage0Error) as exc_nm:
        S0.compile_source(bad_no_mul)
    assert exc_nm.value.code == "AXIA-E1006"


# ---------------------------------------------------------------------------
# BLOCO 4 — extern "C" FFI + std.win32 + examples/nexo_sensor_daemon.ax
# ---------------------------------------------------------------------------
def test_bloco4_extern_c_ffi_e_nexo_sensor_daemon_real(tmp_path):
    # 1) Teste real de extern "C" FFI chamando Win32 GetCurrentProcessId direto
    if os.name == "nt":
        ffi_src = """
extern "C" ("kernel32") fn GetCurrentProcessId() -> i64;
fn principais() -> Unit {
    let pid: i64 = GetCurrentProcessId();
    imprimir("FFI_PID=" + texto(pid));
    retorne;
}
"""
        ffi_exe = tmp_path / "ffi_pid.exe"
        SH.compile_source_to_exe(ffi_src, ffi_exe, stage="c99", build_dir=tmp_path)
        rr = SH._run_measured([ffi_exe], timeout=30)
        assert rr["rc"] == 0, rr["stderr"]
        m = re.search(r"FFI_PID=(\d+)", rr["stdout"])
        assert m and int(m.group(1)) > 0

    # 2) Compila e executa examples/nexo_sensor_daemon.ax nativamente
    daemon_ax = REPO_ROOT / "examples" / "nexo_sensor_daemon.ax"
    assert daemon_ax.exists()
    daemon_exe = tmp_path / ("nexo_sensor_daemon.exe" if os.name == "nt" else "nexo_sensor_daemon")
    res = SH.compile_source_to_exe(daemon_ax.read_text(encoding="utf-8"), daemon_exe, stage="c99", build_dir=tmp_path)
    assert res["exe_bytes"] < 100 * 1024, f"Executavel excedeu 100 KB: {res['exe_bytes']} B"

    run = SH._run_measured([daemon_exe, "--cycles", "3", "--interval-ms", "150", "--trim-self"], timeout=30)
    assert run["rc"] == 0, run["stderr"]
    assert not run["python_children"]
    lines = [ln.strip() for ln in run["stdout"].splitlines() if ln.strip().startswith("{")]
    assert len(lines) == 3
    recs = [json.loads(ln) for ln in lines]
    assert [r["cycle"] for r in recs] == [1, 2, 3]
    for r in recs:
        assert r["pid"] > 0
        assert r["cpu_cores"] >= 1
        assert 0.0 <= r["cpu_pct"] <= 100.0
        assert r["ram_total_mb"] > 1000.0
        assert 0.0 < r["ram_pct"] <= 100.0
        assert len(r["top_procs"]) >= 1
        assert r["daemon_rss_mb"] <= 3.0, f"Daemon RSS excedeu 3 MiB: {r['daemon_rss_mb']} MiB"


# ---------------------------------------------------------------------------
# BLOCO 5 — Mako Overdrive G2: PQ-LUT-16 Tiled Vega 7 (0 MUL, max_diff==0) + BitNest
# ---------------------------------------------------------------------------
def test_bloco5_pqlut16_tiled_vega7_e_bitnest_triplane():
    # 1) Auditoria e validação bit-exata (max_diff == 0) + 0 MUL + GPU real Vega 7
    bench = G2.benchmark_pqlut16_tiled(M=256, T_tokens=128, N_sub_groups=8, reps=10)
    assert bench["ok"] is True
    assert bench["max_diff"] == 0
    assert bench["bit_exact"] is True
    assert bench["m_tile"] >= 64
    assert bench["ddr4_amortization_factor"] >= 64
    assert bench["wgsl_audit"]["zero_mul_wgsl"] is True
    assert bench["wgsl_audit"]["lds_fits_vega7_64k"] is True
    assert bench["wgsl_audit"]["bank_conflict_free_indexing"] is True
    assert bench["c_ref_audit"]["zero_mul_assembly"] is True

    # 2) BitNest Tri-Plane / DCPV-3 proteções automáticas
    bn = G2.BitNestTriPlane(vfold_enabled=True)
    # Operação nominal: cert >= 65% -> r=128; Plano-1 <= 25% -> vfold ativo
    d_nom = bn.evaluate(cert_plano0_pct=78.0, escalate_plano1_pct=12.0)
    assert d_nom.rank_plano0 == 128 and d_nom.escalated_rank is False
    assert d_nom.vfold_active is True and d_nom.strict_unfolded_93l is False

    # Certificação Plano-0 < 65% -> auto-escalona para r=192
    d_low = bn.evaluate(cert_plano0_pct=58.5, escalate_plano1_pct=15.0)
    assert d_low.rank_plano0 == 192 and d_low.escalated_rank is True
    assert d_low.vfold_active is True

    # Escalonamento Plano-1 > 25% -> fallback automático para Modo Desdobrado Estrito 93/93L (0.000% deriva)
    d_fb = bn.evaluate(cert_plano0_pct=60.0, escalate_plano1_pct=28.0)
    assert d_fb.rank_plano0 == 192
    assert d_fb.vfold_active is False and d_fb.strict_unfolded_93l is True
    assert d_fb.active_layers == 93 and d_fb.state_drift_pct == 0.0

    # Chave explícita vfold_enabled=False -> sempre 93/93L com 0.000% deriva
    bn_off = G2.BitNestTriPlane(vfold_enabled=False)
    d_off = bn_off.evaluate(cert_plano0_pct=90.0, escalate_plano1_pct=5.0)
    assert d_off.vfold_active is False and d_off.strict_unfolded_93l is True
    assert d_off.active_layers == 93 and d_off.state_drift_pct == 0.0

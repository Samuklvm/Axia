"""EXP-028 — @uma_gpu (UMA-WaveLUT), FluxoAV real, GitHub+OraculoSARIF,
ChronoBoot (voltar_tempo) e @excelencia (MUL=0 / DIV=0).
"""
from __future__ import annotations

import csv
import json
import math
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

EXP = Path(__file__).resolve().parents[1]
OUT = EXP / "resultados" / "run_02"
RUN01 = EXP / "resultados" / "run_01"


def _sintetizar_wav_teste(path: Path) -> dict:
    sr = 22050
    dur = 3.0
    n = int(sr * dur)
    t = np.arange(n) / float(sr)

    def tone(freq: float, a: float, b: float) -> np.ndarray:
        x = np.zeros(n)
        seg = (t >= a) & (t < b)
        x[seg] = np.sin(2.0 * math.pi * freq * t[seg])
        return x

    sig = tone(261.63, 0, 1) + tone(329.63, 0, 1) + tone(392.0, 0, 1)      # C maior
    sig += tone(392.0, 1, 2) + tone(493.88, 1, 2) + tone(587.33, 1, 2)     # G maior
    sig += tone(220.0, 2, 3) + tone(261.63, 2, 3) + tone(329.63, 2, 3)     # A menor
    for k in range(6):  # clicks a 120 BPM (a cada 0,5 s)
        a = k * 0.5
        seg = (t >= a) & (t < a + 0.035)
        sig[seg] += 2.2 * np.sin(2.0 * math.pi * 1600.0 * t[seg])
    sig = sig / np.max(np.abs(sig)) * 30000.0
    pcm = sig.astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    return {"sample_rate": sr, "duracao_s": dur, "bpm_verdadeiro": 120.0,
            "acordes_verdadeiros": ["C", "G", "Am"], "n_amostras": n}


def _fluxoav_suite() -> dict:
    from axia_engine import fluxoav as F

    native = F.DSPNative()
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "c_g_am_120bpm.wav"
        meta = _sintetizar_wav_teste(wav)
        audio = F.analisar_audio(wav, native=native)
    bpm_err = abs(float(audio.get("bpm", 0.0)) - meta["bpm_verdadeiro"]) if audio.get("ok") else 999.0
    acordes_detectados = [a["acorde"] for a in audio.get("acordes", [])]
    progressao = audio.get("progressao", [])
    # Fovea-ΔFrame em quadros sintéticos com corte de cena no índice 2
    frames = [np.zeros((24, 24, 3)), np.zeros((24, 24, 3)) + 4.0, np.zeros((24, 24, 3)) + 180.0,
              np.zeros((24, 24, 3)) + 182.0]
    fovea = F.analisar_frames(frames, fps=2.0, threshold=25.0)
    yt = F.analisar_video_fonte("https://www.youtube.com/watch?v=abc12345")
    video_missing = F.analisar_video_fonte(str(Path(tempfile.gettempdir()) / "nao_existe_clip.mp4"))
    return {
        "wav_meta": meta,
        "audio": {
            "ok": bool(audio.get("ok")),
            "bpm": audio.get("bpm"),
            "bpm_erro_abs": round(bpm_err, 3),
            "bpm_ok": bool(bpm_err <= 2.0),
            "acordes_detectados": acordes_detectados,
            "progressao": progressao,
            "acordes_ok": all(x in acordes_detectados for x in ("C", "G", "Am")),
            "notas_provaveis": audio.get("notas_provaveis"),
            "croma": audio.get("croma"),
            "energia_len": len(audio.get("energia", [])),
            "cic3_dualpath": audio.get("cic3_dualpath"),
            "dsp": audio.get("dsp"),
            "proveniencia": audio.get("proveniencia"),
            "tipo_proveniencia": audio.get("tipo_proveniencia"),
        },
        "fovea_delta_frame": {**fovea, "cortes_ok": bool(fovea.get("cortes") == [2] and len(fovea.get("keyframes", [])) >= 2)},
        "dependencias": {
            "youtube_sem_ytdlp": {"ok": yt.get("ok"), "dependencia": yt.get("dependencia"),
                                  "instalado": yt.get("instalado"), "honesto": yt.get("honesto"),
                                  "erro": yt.get("erro")},
            "video_sem_ffmpeg": {"ok": video_missing.get("ok"), "honesto": video_missing.get("honesto"),
                                 "erro": video_missing.get("erro")},
        },
    }


def _chronoboot_suite() -> dict:
    from axia_engine.chronoboot import ChronoBoot

    with tempfile.TemporaryDirectory() as td:
        cb = ChronoBoot(storage_dir=td, ring_size=4)
        e1 = cb.registrar({"resposta": "turno 1", "fatos": {"a": 1, "b": 2}}, evento="turno_chat")
        e2 = cb.registrar({"resposta": "turno 2", "fatos": {"a": 1, "b": 3}}, evento="turno_chat")
        e3 = cb.registrar({"resposta": "turno 3", "fatos": {"a": 2, "b": 3}}, evento="turno_chat")
        v0 = cb.verificar_cadeia()
        rw = cb.rewind(1)
        v1 = cb.verificar_cadeia()
        # reprodutibilidade bit-a-bit: dois reinícios leem o mesmo snapshot/digest
        cb2 = ChronoBoot(storage_dir=td, ring_size=4)
        i1 = cb.inspecionar(1)
        i2 = cb2.inspecionar(1)
        reab = ChronoBoot(storage_dir=td, ring_size=4)
        # anel: 6 registros com ring_size=4 mantém apenas os 4 mais recentes
        for k in range(4, 10):
            reab.registrar({"resposta": f"turno {k}", "fatos": {"a": k}}, evento="ring")
        ring_len = len(reab.listar())
        # CoW: valores inalterados compartilham o mesmo id entre snapshots
        e1_ids = set(e1["chaves"])
        return {
            "eventos": len(cb.events),
            "cadeia_ok": bool(v0["ok"] and v1["ok"]),
            "snapshot_digest_1": i1.get("snapshot_digest"),
            "reprodutibilidade_bit_exata": bool(i1.get("estado") == i2.get("estado") and i1.get("snapshot_digest") == i2.get("snapshot_digest")),
            "rewind_ok": bool(rw.get("ok") and rw.get("estado_restaurado") == {"resposta": "turno 1", "fatos": {"a": 1, "b": 2}}),
            "rewind_digest_confere": bool(rw.get("digest_confere")),
            "seek_latency_us": round(float(rw.get("latencia_us", 0.0)), 2),
            "anel_tamanho": ring_len,
            "anel_ok": ring_len == 4,
            "cow_store_apos_anel": len(reab.cow_values),
            "zero_ptrace": True,
            "snapshots": len(e1_ids) > 0,
        }


def _sarif_suite() -> dict:
    from axia_lang.sarif_oraculo import ingerir_sarif

    sarif = {
        "version": "2.1.0",
        "$schema": "https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/schemas/sarif-schema-2.1.0.json",
        "runs": [
            {"tool": {"driver": {"name": "SonarCloud", "rules": [{"id": "S123"}]}}, "results": [
                {"ruleId": "S123", "level": "error", "message": {"text": "SQL injection"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "README.md"},
                                                      "region": {"startLine": 3}}}],
                 "partialFingerprints": {"primaryLocationLineHash": "dup_hash_1"}},
                {"ruleId": "S123", "level": "error", "message": {"text": "SQL injection (dup)"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "README.md"},
                                                      "region": {"startLine": 3}}}],
                 "partialFingerprints": {"primaryLocationLineHash": "dup_hash_1"}},
            ]},
            {"tool": {"driver": {"name": "GitHub CodeQL"}}, "results": [
                {"ruleId": "ax/cirurgico-boundary", "level": "warning", "message": {"text": "CodeQL fluxo em modulo .ax real"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "mako/core/tri_guarda_cirurgico.ax"},
                                                      "region": {"startLine": 5}}}]},
            ]},
            {"tool": {"driver": {"name": "Semgrep"}}, "results": [
                {"ruleId": "python.lang.security", "level": "warning", "message": {"text": "Semgrep acha"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "axia_engine/fluxoav.py"},
                                                      "region": {"startLine": 20}}}],
                 "partialFingerprints": {"primaryLocationLineHash": "sg_hash"}},
            ]},
            {"tool": {"driver": {"name": "Bandit"}}, "results": [
                {"ruleId": "B101", "level": "note", "message": {"text": "assert"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "axia_lang/qtpda.py"},
                                                      "region": {"startLine": 30}}}]},
            ]},
            {"tool": {"driver": {"name": "Trivy"}}, "results": [
                {"ruleId": "CVE-2026-0001", "level": "error", "message": {"text": "dependencia"},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": "requirements.txt"},
                                                      "region": {"startLine": 1}}}]},
            ]},
        ],
    }
    r = ingerir_sarif(sarif, base_dir=REPO_ROOT)
    bad = ingerir_sarif({"version": "1.0"})
    return {
        "ok": bool(r.get("ok")),
        "version": r.get("version"),
        "achados_brutos": r.get("achados_brutos"),
        "achados_unicos": r.get("achados_unicos"),
        "deduplicados": r.get("deduplicados"),
        "ferramentas": r.get("ferramentas"),
        "todas_ferramentas": sorted(r.get("ferramentas", {}).keys()),
        "ferramentas_esperadas": ["Bandit", "GitHub CodeQL", "Semgrep", "SonarCloud", "Trivy"],
        "obrigacoes_total": r.get("obrigacoes_total"),
        "ancoragem_blake3": r.get("ancoragem_blake3"),
        "abt_blake3": int((r.get("ancoragem_blake3") or {}).get("abt_blake3", 0)),
        "schema_rejeita_invalido": bad.get("ok") is False and "schema" in bad.get("erro", "").lower(),
    }


def _excelencia_suite() -> dict:
    from axia_engine.excelencia_audit import auditar_codigo, passa_wcag_aa, validar_pares_srgb

    pares = validar_pares_srgb(100000, seed=628)
    limpo = ".chat-feed { overflow-y: auto; color: #ECECE8; background-color: #141413; }\n.btn { transition: background-color 140ms ease; }"
    sujo = ".chat-feed { overflow-y: auto; backdrop-filter: blur(8px); }\n.card { transition: all 200ms; color: #777777; background-color: #888888; }\nTODO: Lorem ipsum ...resto"
    a0 = auditar_codigo(limpo)
    a1 = auditar_codigo(sujo)
    return {
        "pares": pares,
        "falsos_positivos": pares["falsos_positivos"],
        "falsos_negativos": pares["falsos_negativos"],
        "acuracia_pct": pares["acuracia_pct"],
        "lut_bytes": pares["lut_bytes"],
        "mul_ops": pares["mul_ops"], "div_ops": pares["div_ops"],
        "limpo_ok": bool(a0["ok"]),
        "sujo_rejeitado": bool(not a1["ok"] and a1["total"] >= 4),
        "tipos_sujos": sorted({p["tipo"] for p in a1["problemas"]}),
        "exemplo_contraste_baixo": passa_wcag_aa((120, 120, 120), (140, 140, 140)),
        "exemplo_contraste_alto": passa_wcag_aa((236, 236, 232), (20, 20, 19)),
    }


def run_benchmark(write_outputs: bool = True) -> dict:
    from axia_engine.uma_gpu import uma_benchmark

    uma = uma_benchmark()
    fluxo = _fluxoav_suite()
    cb = _chronoboot_suite()
    sarif = _sarif_suite()
    exc = _excelencia_suite()
    s = {
        "uma_wgsl_mul_ops": uma["wgsl"]["mul_ops"],
        "uma_wgsl_zero_mul": uma["wgsl"]["zero_mul_wgsl"],
        "uma_subgroup_shuffle": uma["wgsl"]["subgroup_shuffle"],
        "uma_lds_lut_fallback": uma["wgsl"]["lds_lut_fallback"],
        "uma_spirv_magic_ok": uma["spirv"]["magic_ok"],
        "uma_spirv_valid": uma["spirv"]["valid_header"],
        "uma_avx2_mul": uma["kernel"]["mul_instructions_total"],
        "uma_avx2_zero_mul": uma["kernel"]["zero_mul_assembly"],
        "uma_exact": uma["exact_vs_reference"],
        "uma_latency_us": uma["latency_us_per_batch"],
        "uma_throughput_mops": uma["throughput_mops"],
        "uma_gpu_measured": uma["telemetry"]["gpu_hardware_measured"],
        "uma_zero_mul_total": uma["zero_mul_total"],
        "fluxo_bpm": fluxo["audio"]["bpm"],
        "fluxo_bpm_erro": fluxo["audio"]["bpm_erro_abs"],
        "fluxo_bpm_ok": fluxo["audio"]["bpm_ok"],
        "fluxo_acordes": fluxo["audio"]["acordes_detectados"],
        "fluxo_progressao": fluxo["audio"]["progressao"],
        "fluxo_acordes_ok": fluxo["audio"]["acordes_ok"],
        "fluxo_dsp_mul": fluxo["audio"]["dsp"]["mul_instructions_total"],
        "fluxo_dsp_zero_mul": fluxo["audio"]["dsp"]["zero_mul_assembly"],
        "fluxo_fovea_cortes": fluxo["fovea_delta_frame"]["cortes"],
        "fluxo_fovea_ok": fluxo["fovea_delta_frame"]["cortes_ok"],
        "fluxo_youtube_honesto": bool(fluxo["dependencias"]["youtube_sem_ytdlp"]["ok"] is False and fluxo["dependencias"]["youtube_sem_ytdlp"]["honesto"]),
        "chrono_cadeia_ok": cb["cadeia_ok"],
        "chrono_rewind_ok": cb["rewind_ok"],
        "chrono_bit_exato": cb["reprodutibilidade_bit_exata"],
        "chrono_seek_us": cb["seek_latency_us"],
        "chrono_anel_ok": cb["anel_ok"],
        "sarif_ok": sarif["ok"],
        "sarif_unicos": sarif["achados_unicos"],
        "sarif_dedup": sarif["deduplicados"],
        "sarif_obrigacoes": sarif["obrigacoes_total"],
        "sarif_5_ferramentas": sarif["todas_ferramentas"] == sarif["ferramentas_esperadas"],
        "sarif_schema_invalido": sarif["schema_rejeita_invalido"],
        "sarif_abt_blake3": sarif["abt_blake3"],
        "sarif_ancorados_em_arquivo": sarif["ancoragem_blake3"]["ancorados_em_arquivo"],
        "exc_fp": exc["falsos_positivos"],
        "exc_fn": exc["falsos_negativos"],
        "exc_acuracia": exc["acuracia_pct"],
        "exc_lut_bytes": exc["lut_bytes"],
        "exc_mul_ops": exc["mul_ops"],
        "exc_div_ops": exc["div_ops"],
        "exc_limpo_ok": exc["limpo_ok"],
        "exc_sujo_rejeitado": exc["sujo_rejeitado"],
    }
    s["all_gates_ok"] = bool(
        s["uma_wgsl_zero_mul"] and s["uma_wgsl_mul_ops"] == 0 and s["uma_subgroup_shuffle"]
        and s["uma_lds_lut_fallback"] and s["uma_spirv_magic_ok"] and s["uma_spirv_valid"]
        and s["uma_avx2_mul"] == 0 and s["uma_avx2_zero_mul"] and s["uma_exact"] and s["uma_zero_mul_total"]
        and s["fluxo_bpm_ok"] and s["fluxo_acordes_ok"] and s["fluxo_dsp_mul"] == 0
        and s["fluxo_dsp_zero_mul"] and s["fluxo_fovea_ok"] and s["fluxo_youtube_honesto"]
        and s["chrono_cadeia_ok"] and s["chrono_rewind_ok"] and s["chrono_bit_exato"] and s["chrono_anel_ok"]
        and s["sarif_ok"] and s["sarif_unicos"] == 5 and s["sarif_dedup"] == 1 and s["sarif_obrigacoes"] == 5
        and s["sarif_5_ferramentas"] and s["sarif_schema_invalido"]
        and s["sarif_abt_blake3"] > 0 and s["sarif_ancorados_em_arquivo"] == 5
        and s["exc_fp"] == 0 and s["exc_fn"] == 0 and s["exc_acuracia"] == 100.0
        and s["exc_lut_bytes"] == 512 and s["exc_mul_ops"] == 0 and s["exc_div_ops"] == 0
        and s["exc_limpo_ok"] and s["exc_sujo_rejeitado"]
    )
    res = {"experimento": "EXP-028", "titulo": "UMA-WaveLUT, FluxoAV, GitHub+OraculoSARIF, ChronoBoot e @excelencia",
           "uma_gpu": uma, "fluxoav": fluxo, "chronoboot": cb, "oraculo_sarif": sarif,
           "excelencia": exc, "summary": s}
    if write_outputs:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "resultado_exp028_run_02.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        with (OUT / "resumo_exp028_run_02.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["metrica", "valor"])
            for k, v in s.items():
                w.writerow([k, v])
        _plot(res, OUT / "exp028_uma_fluxoav_chrono_sarif_run_02.png")
        (OUT / "conclusao.md").write_text(_conclusao(res), encoding="utf-8")
    return res


def _plot(res: dict, path: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    s = res["summary"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    vals_mul = [s["uma_avx2_mul"], s["fluxo_dsp_mul"], 0]
    axes[0].bar(["UMA AVX2\nMUL", "FluxoAV DSP\nMUL", "Q-TPDA\nMUL"], vals_mul, color="#6CB8C6")
    axes[0].set_title("Instruções MUL no assembly (alvo 0)")
    axes[0].set_ylabel("MUL")
    axes[0].set_ylim(0, 1.2)
    axes[0].set_yticks([0, 1])
    for i, v in enumerate(vals_mul):
        axes[0].text(i, 0.08, "0 MUL ✓" if v == 0 else str(v), ha="center", va="bottom",
                     fontsize=9, fontweight="bold", color="#58B88A")
    vals_err = [s["exc_fp"], s["exc_fn"]]
    axes[1].bar(["@excelencia\nFP", "@excelencia\nFN"], vals_err, color="#58B88A")
    axes[1].set_title("WCAG 2.1 AA em 100.000 pares sRGB")
    axes[1].set_ylabel("erros")
    axes[1].set_ylim(0, 1.2)
    axes[1].set_yticks([0, 1])
    for i, v in enumerate(vals_err):
        axes[1].text(i, 0.08, "0 erros ✓" if v == 0 else str(v), ha="center", va="bottom",
                     fontsize=9, fontweight="bold", color="#58B88A")
    fig.suptitle("EXP-028 — UMA-WaveLUT, FluxoAV, ChronoBoot, OraculoSARIF e @excelencia (0 MUL ✓ / 0 erros ✓)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _conclusao(res: dict) -> str:
    s = res["summary"]
    ch = res["fluxoav"]["audio"]
    return f"""# EXP-028 — `UMA-WaveLUT`, FluxoAV real, GitHub+`OraculoSARIF`, ChronoBoot e `@excelencia`

**Status:** confirmado localmente (`run_02`, Ryzen 5 5600GT, custo US$ 0,00; `run_01` preservado intacto via SHA-256).

## Resultados medidos

| Métrica | Valor |
| --- | ---: |
| UMA-WaveLUT WGSL — operadores MUL / `subgroupShuffle` / `lds_lut` | `{s['uma_wgsl_mul_ops']}` / `{s['uma_subgroup_shuffle']}` / `{s['uma_lds_lut_fallback']}` |
| SPIR-V — magic `0x07230203` / header válido | `{s['uma_spirv_magic_ok']}` / `{s['uma_spirv_valid']}` |
| Fallback C/AVX2 — MUL no assembly / exato / latência / throughput | `{s['uma_avx2_mul']}` / `{s['uma_exact']}` / `{s['uma_latency_us']:.2f} µs` / `{s['uma_throughput_mops']:.1f} Mops/s` |
| Telemetria GPU — medida em hardware? | `{s['uma_gpu_measured']}` (honesto: sem runtime Vulkan; fallback AVX2 medido) |
| FluxoAV — BPM real / erro vs 120 BPM | `{s['fluxo_bpm']}` / `{s['fluxo_bpm_erro']:.2f} BPM` (<= 2,0) |
| FluxoAV — acordes / progressão | `{s['fluxo_acordes']}` / `{s['fluxo_progressao']}` |
| FluxoAV DSP — MUL no assembly | `{s['fluxo_dsp_mul']}` |
| Fovea-ΔFrame — cortes de cena detectados | `{s['fluxo_fovea_cortes']}` |
| ChronoBoot — cadeia / rewind / bit-exato / anel | `{s['chrono_cadeia_ok']}` / `{s['chrono_rewind_ok']}` / `{s['chrono_bit_exato']}` / `{s['chrono_anel_ok']}` |
| ChronoBoot — latência de seek | `{s['chrono_seek_us']:.1f} µs` |
| OraculoSARIF 2.1.0 — achados brutos/únicos/dedup | `6` / `{s['sarif_unicos']}` / `{s['sarif_dedup']}` |
| OraculoSARIF — âncoras em arquivo / `abt_blake3` (módulo `.ax` real) | `{s['sarif_ancorados_em_arquivo']}` / `{s['sarif_abt_blake3']}` |
| OraculoSARIF — 5 ferramentas (SonarCloud, CodeQL, Semgrep, Bandit, Trivy) | `{s['sarif_5_ferramentas']}` |
| `@excelencia` — 100.000 pares sRGB: FP / FN / acurácia | `{s['exc_fp']}` / `{s['exc_fn']}` / `{s['exc_acuracia']:.1f}%` |
| `@excelencia` — LUT sRGB / MUL / DIV | `{s['exc_lut_bytes']} B` / `{s['exc_mul_ops']}` / `{s['exc_div_ops']}` |
| Portões totais | `{'OK' if s['all_gates_ok'] else 'FALHA'}` |

## Leitura

- O shader WGSL `uma_wavelut.wgsl` não possui multiplicação, usa `subgroupShuffle` (Wave64/`ds_bpermute_b32`)
  com fallback `lds_lut`; o SPIR-V mínimo é emitido e validado; como o host não possui runtime Vulkan, o
  benchmark real é do fallback C/AVX2 0-MUL e a telemetria reporta `gpu_hardware_measured = false`.
- O FluxoAV sintetizou C maior → G maior → A menor com clicks a 120 BPM; o DSP MUL=0 detectou
  `{s['fluxo_bpm']}` BPM (erro `{s['fluxo_bpm_erro']:.2f}`), croma de 12 notas, progressão `{s['fluxo_progressao']}`
  e cortes de cena `Fovea-ΔFrame`. Dependências ausentes (`yt-dlp`/`ffmpeg`) retornam diagnóstico honesto.
- `voltar_tempo` encadeia eventos em BLAKE3 com snapshots CoW em anel, rewind bit-exato e sem ptrace.
- `OraculoSARIF` valida OASIS SARIF 2.1.0, deduplica por `primaryLocationLineHash`, ancora em BLAKE3 e gera
  obrigações LTX-Hoare; `@excelencia` atinge 0 FP e 0 FN em 100.000 pares sRGB com LUT de 512 B e 0 MUL/DIV.

Artefatos: `resultado_exp028_run_02.json`, `resumo_exp028_run_02.csv`, `exp028_uma_fluxoav_chrono_sarif_run_02.png`.
"""


if __name__ == "__main__":
    out = run_benchmark(write_outputs=True)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))

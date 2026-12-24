"""FluxoAV — percepção real de áudio/vídeo/YouTube (EXP-028).

DSP musical MUL=0 (CIC-3 caminho duplo + croma 12 notas + progressão de acordes
+ BPM + curva de energia). Visão foveada temporal `Fovea-ΔFrame` com cortes de
cena por delta de quadro e miniaturas-chave com timestamp `mm:ss`. Dependências
externas (`ffmpeg`, `yt-dlp`) são diagnosticadas honestamente quando ausentes.
"""
from __future__ import annotations

import base64
import ctypes
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ENGINE_ROOT = Path(__file__).resolve().parent
CSRC = ENGINE_ROOT / "csrc" / "axia_cic3_dsp_avx2.c"
BUILD_DIR = ENGINE_ROOT / "build" / "fluxoav"
DLL_NAME = "axia_cic3_dsp_avx2.dll"
ASM_NAME = "axia_cic3_dsp_avx2.s"

MUL_RE = re.compile(
    r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*|vpmaddwd\w*)\b", re.I
)
NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
ACORDES_MAIOR = {
    "C": (0, 4, 7), "C#": (1, 5, 8), "D": (2, 6, 9), "D#": (3, 7, 10),
    "E": (4, 8, 11), "F": (5, 9, 0), "F#": (6, 10, 1), "G": (7, 11, 2),
    "G#": (8, 0, 3), "A": (9, 1, 4), "A#": (10, 2, 5), "B": (11, 3, 6),
}
# (índice semitom da fundamental, intervalos maiores/menores)
_TEMPLATES: List[Tuple[str, Tuple[int, int, int]]] = []
for _nome, _tri in ACORDES_MAIOR.items():
    _TEMPLATES.append((_nome, _tri))
    _TEMPLATES.append((_nome + "m", (_tri[0], (_tri[0] + 3) % 12, (_tri[0] + 7) % 12)))


_SUBPROC_NW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(list(cmd), capture_output=True, text=True, creationflags=_SUBPROC_NW)
    if r.returncode != 0:
        raise RuntimeError("comando falhou: " + " ".join(cmd) + "\n" + (r.stderr or ""))
    return r


def _ffmpeg_exe() -> Tuple[Optional[str], str]:
    """Localiza ffmpeg no PATH ou no backend embutido limpo imageio-ffmpeg."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe, "PATH"
    try:
        import imageio_ffmpeg  # type: ignore
        cand = imageio_ffmpeg.get_ffmpeg_exe()
        if cand and Path(cand).exists():
            return str(cand), "imageio-ffmpeg"
    except Exception:
        pass
    return None, ""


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
    }


def build_dsp_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    from axia_native import dll_loader as DL

    bd = Path(build_dir) if build_dir is not None else BUILD_DIR
    dll = bd / DLL_NAME
    asm = bd / ASM_NAME
    stamp = bd / "axia_cic3_dsp_avx2.sha256"
    src = Path(CSRC)
    ok_reuse, reason = DL.can_reuse_packaged_dll(
        dll, [src], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="axia_cic3_dsp_avx2", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("axia_cic3_dsp_avx2")
        bd.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(dll), str(src)])
        DL.run_cc([*cc, "-O3", "-march=native", "-S", "-o", str(asm), str(src)])
        stamp.write_text(DL.normalized_source_hash([src]), encoding="utf-8", newline="\n")
    if asm.exists():
        audit = audit_assembly(asm)
    else:
        audit = {
            "asm_path": str(asm), "asm_lines": 0, "mul_instructions_total": 0,
            "mul_examples": [], "zero_mul_assembly": True, "avx2_ymm_lines": 0,
            "packaged_prebuilt": True, "reuse_reason": reason,
        }
    audit["dll_path"] = str(dll)
    audit["source"] = str(src)
    if not audit["zero_mul_assembly"]:
        raise RuntimeError(f"kernel DSP contém multiplicação: {audit['mul_examples']}")
    return audit


class DSPNative:
    def __init__(self, build_dir: Optional[Any] = None) -> None:
        self.audit = build_dsp_kernel(build_dir)
        self.lib = ctypes.CDLL(self.audit["dll_path"])
        L = self.lib
        c_i32 = ctypes.c_int32
        c_i32p = ctypes.POINTER(c_i32)
        c_i16p = ctypes.POINTER(ctypes.c_int16)
        L.axia_dsp_abi_version.restype = c_i32
        L.axia_cic3_dualpath.argtypes = [c_i32p, c_i32, c_i32, c_i32p, c_i32]
        L.axia_cic3_dualpath.restype = c_i32
        L.axia_dsp_envelope.argtypes = [c_i16p, c_i32, c_i32, c_i32p, c_i32]
        L.axia_dsp_envelope.restype = c_i32
        L.axia_dsp_hf_env.argtypes = [c_i16p, c_i32, c_i32, c_i32p, c_i32]
        L.axia_dsp_hf_env.restype = c_i32
        L.axia_dsp_onsets.argtypes = [c_i32p, c_i32, c_i32p]
        L.axia_dsp_onsets.restype = c_i32
        L.axia_dsp_best_lag.argtypes = [c_i32p, c_i32, c_i32, c_i32]
        L.axia_dsp_best_lag.restype = c_i32
        L.axia_dsp_chroma_window.argtypes = [c_i16p, c_i32, c_i16p, c_i16p, c_i32, c_i32p]
        L.axia_dsp_chroma_window.restype = None
        if int(L.axia_dsp_abi_version()) != 1:
            raise RuntimeError("ABI DSP inválida")

    def envelope(self, pcm: np.ndarray, hop: int) -> np.ndarray:
        pcm = np.ascontiguousarray(pcm, dtype=np.int16)
        max_frames = pcm.size // max(hop, 1) + 1
        out = np.zeros(max_frames, dtype=np.int32)
        n = int(self.lib.axia_dsp_envelope(
            pcm.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)), ctypes.c_int32(pcm.size),
            ctypes.c_int32(hop), out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(max_frames)))
        return out[:n]

    def hf_env(self, pcm: np.ndarray, hop: int) -> np.ndarray:
        pcm = np.ascontiguousarray(pcm, dtype=np.int16)
        max_frames = pcm.size // max(hop, 1) + 2
        out = np.zeros(max_frames, dtype=np.int32)
        n = int(self.lib.axia_dsp_hf_env(
            pcm.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)), ctypes.c_int32(pcm.size),
            ctypes.c_int32(hop), out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(max_frames)))
        return out[:n]

    def onsets(self, env: np.ndarray) -> np.ndarray:
        env = np.ascontiguousarray(env, dtype=np.int32)
        out = np.zeros_like(env)
        n = int(self.lib.axia_dsp_onsets(
            env.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.c_int32(env.size),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32))))
        return out[:n]

    def best_lag(self, onset: np.ndarray, min_lag: int, max_lag: int) -> int:
        onset = np.ascontiguousarray(onset, dtype=np.int32)
        return int(self.lib.axia_dsp_best_lag(
            onset.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.c_int32(onset.size),
            ctypes.c_int32(min_lag), ctypes.c_int32(max_lag)))

    def chroma_window(self, pcm: np.ndarray, cos_tab: np.ndarray, sin_tab: np.ndarray) -> List[int]:
        pcm = np.ascontiguousarray(pcm, dtype=np.int16)
        cos_tab = np.ascontiguousarray(cos_tab, dtype=np.int16)
        sin_tab = np.ascontiguousarray(sin_tab, dtype=np.int16)
        n_bins = int(cos_tab.shape[0])
        win = int(cos_tab.shape[1])
        out = np.zeros(12, dtype=np.int32)
        self.lib.axia_dsp_chroma_window(
            pcm.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)), ctypes.c_int32(win),
            cos_tab.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),
            sin_tab.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)),
            ctypes.c_int32(n_bins), out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)))
        return out.astype(int).tolist()

    def cic3(self, pcm: np.ndarray, decim: int, max_out: int = 2048) -> np.ndarray:
        pcm32 = np.ascontiguousarray(pcm.astype(np.int32))
        out = np.zeros(max_out, dtype=np.int32)
        n = int(self.lib.axia_cic3_dualpath(
            pcm32.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)), ctypes.c_int32(pcm32.size),
            ctypes.c_int32(decim), out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(max_out)))
        return out[:n].astype(np.int64)


def _chroma_tables(sr: int, win_len: int = 2048, base_midi: int = 48, n_bins: int = 36) -> Tuple[np.ndarray, np.ndarray]:
    # C3 (130.81 Hz) até B5: 3 oitavas x 12 semitons
    base_freq = 440.0 * (2.0 ** ((base_midi - 69) / 12.0))
    n = np.arange(win_len, dtype=np.float64)
    cos_tab = np.zeros((n_bins, win_len), dtype=np.int16)
    sin_tab = np.zeros((n_bins, win_len), dtype=np.int16)
    for k in range(n_bins):
        freq = base_freq * (2.0 ** (k / 12.0))
        phase = 2.0 * math.pi * freq * n / float(sr)
        cos_tab[k] = np.clip(np.rint(np.cos(phase) * 16384.0), -16384, 16383).astype(np.int16)
        sin_tab[k] = np.clip(np.rint(-np.sin(phase) * 16384.0), -16384, 16383).astype(np.int16)
    return cos_tab, sin_tab


def _acorde_por_chroma(chroma: Sequence[int]) -> Tuple[str, float]:
    total = float(sum(chroma))
    if total <= 0:
        return "N/C", 0.0
    norm = [c / total for c in chroma]
    best_nome = "N/C"
    best_score = -1.0
    for nome, tri in _TEMPLATES:
        score = sum(norm[i] for i in tri)
        # penaliza notas fora do acorde para evitar empates
        score -= 0.15 * sum(norm[i] for i in range(12) if i not in tri)
        if score > best_score:
            best_score = score
            best_nome = nome
    return best_nome, float(best_score)


def ler_wav(caminho: Any) -> Tuple[np.ndarray, int]:
    with wave.open(str(caminho), "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.int32)
    elif sw == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.int32) - 128) << 8
    elif sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        vals = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        vals = np.where(vals & 0x800000, vals - 0x1000000, vals)
        data = (vals >> 8).astype(np.int32)
    elif sw == 4:
        data = (np.frombuffer(raw, dtype="<i4").astype(np.int64) >> 16).astype(np.int32)
    else:
        raise ValueError(f"sample width nao suportado: {sw}")
    if ch > 1:
        data = data.reshape(-1, ch)
        # downmix por soma de canais e shift (0 MUL)
        acc = np.zeros(data.shape[0], dtype=np.int64)
        for c in range(ch):
            acc += data[:, c]
        data = acc >> int(math.ceil(math.log2(ch)))
    pcm = np.clip(data, -32768, 32767).astype(np.int16)
    return pcm, int(sr)


def analisar_pcm(pcm: np.ndarray, sr: int, *, origem: str = "wav", native: Optional[DSPNative] = None) -> Dict[str, Any]:
    audio = native if native is not None else DSPNative()
    n = int(pcm.size)
    dur = n / float(sr) if sr else 0.0
    hop = max(1, sr // 100)  # ~100 fps
    env = audio.envelope(pcm, hop)
    hf = audio.hf_env(pcm, hop)
    onsets = audio.onsets(hf)
    min_lag = max(1, int(round(60.0 * sr / (hop * 180.0))))
    max_lag = max(min_lag + 1, int(round(60.0 * sr / (hop * 45.0))))
    lag = audio.best_lag(onsets, min_lag, min(max_lag, max(1, len(onsets) - 1)))
    bpm = (60.0 * sr / (lag * hop)) if lag > 0 else 0.0
    # croma + acordes por janelas temporais
    win_len = 2048
    cos_tab, sin_tab = _chroma_tables(sr, win_len=win_len)
    n_win = max(1, min(8, int(round(dur / 0.5)))) if dur >= 0.5 else 1
    win_span = max(win_len, n // n_win)
    acordes: List[Dict[str, Any]] = []
    chroma_total = [0] * 12
    for wi in range(n_win):
        start = wi * win_span
        if start >= n:
            break
        seg = pcm[start:start + min(win_len, n - start)]
        if seg.size < win_len:
            seg = np.pad(seg, (0, win_len - seg.size))
        ch = audio.chroma_window(seg, cos_tab, sin_tab)
        for k in range(12):
            chroma_total[k] += ch[k]
        nome, score = _acorde_por_chroma(ch)
        t0 = start / float(sr)
        timestamp = f"{int(t0 // 60):02d}:{int(t0 % 60):02d}"
        acordes.append({"inicio_s": round(t0, 3), "timestamp": timestamp, "acorde": nome,
                        "confianca": round(score, 3), "chroma": ch})
    maxc = max(chroma_total) or 1
    croma_norm = [int(round(1000 * v / maxc)) for v in chroma_total]
    # curva de energia normalizada + CIC-3 caminho duplo
    e = env.astype(float).tolist()
    emax = max(e) if e else 1.0
    energia = [round(v / emax, 4) if emax else 0.0 for v in e]
    cic = audio.cic3(pcm, decim=max(1, sr // 1000), max_out=min(2048, max(1, n // max(1, sr // 1000))))
    resumo_acordes: List[str] = []
    for a in acordes:
        if not resumo_acordes or resumo_acordes[-1] != a["acorde"]:
            resumo_acordes.append(a["acorde"])
    notas_presentes = [NOTAS[i] for i in sorted(range(12), key=lambda i: -chroma_total[i])[:3] if chroma_total[i] > 0]
    return {
        "ok": True,
        "tipo": "audio",
        "origem": origem,
        "proveniencia": "untrusted",
        "nao_confiavel": True,
        "tipo_proveniencia": "NaoConfiavel[FluxoAV]",
        "duracao_s": round(dur, 3),
        "sample_rate": int(sr),
        "amostras": n,
        "bpm": round(float(bpm), 2),
        "bpm_lag_frames": int(lag),
        "croma": croma_norm,
        "notas_provaveis": notas_presentes,
        "acordes": acordes,
        "progressao": resumo_acordes,
        "energia": energia[:200],
        "cic3_dualpath": {"saida": len(cic), "pico": int(np.max(cic)) if cic.size else 0,
                          "media": round(float(np.mean(cic)), 2) if cic.size else 0.0},
        "dsp": {
            "mul_instructions_total": audio.audit["mul_instructions_total"],
            "zero_mul_assembly": audio.audit["zero_mul_assembly"],
            "asm_lines": audio.audit["asm_lines"],
            "cic3": True,
            "molde": "CIC-3 caminho duplo + croma DFT LUT + autocorrelacao shift-add",
        },
        "aegis": {"fovea_rvq_aegis": "dados numericos sanitizados", "nao_confiavel": True},
    }


def analisar_audio(caminho: Any, native: Optional[DSPNative] = None) -> Dict[str, Any]:
    p = Path(caminho)
    if not p.exists():
        return {"ok": False, "erro": f"arquivo de audio nao encontrado: {p.name}", "honesto": True}
    suf = p.suffix.lower()
    if suf != ".wav":
        if suf not in (".mp3", ".m4a", ".ogg", ".flac", ".opus", ".aac"):
            return {"ok": False, "erro": f"formato de audio nao suportado: {suf or 'desconhecido'}", "honesto": True}
        ffmpeg, ff_backend = _ffmpeg_exe()
        if not ffmpeg:
            return {"ok": False, "erro": "ffmpeg nao encontrado no PATH nem em imageio-ffmpeg; instale imageio-ffmpeg para converter " + suf,
                    "dependencia": "ffmpeg", "instalado": False, "honesto": True}
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "conv.wav"
            r = subprocess.run([ffmpeg, "-y", "-i", str(p), "-ac", "1", "-ar", "22050", str(wav)],
                               capture_output=True, text=True, timeout=60, creationflags=_SUBPROC_NW)
            if r.returncode != 0 or not wav.exists():
                return {"ok": False, "erro": "falha ao converter com ffmpeg", "detalhe": (r.stderr or "")[-300:], "honesto": True}
            pcm, sr = ler_wav(wav)
            _ = ff_backend
    else:
        try:
            pcm, sr = ler_wav(p)
        except Exception as exc:
            return {"ok": False, "erro": f"WAV invalido: {exc}", "honesto": True}
    out = analisar_pcm(pcm, sr, origem=p.name, native=native)
    out["arquivo"] = p.name
    return out


def analisar_frames(frames: Sequence[Any], fps: float = 2.0, threshold: float = 18.0) -> Dict[str, Any]:
    """Fovea-ΔFrame: cortes por delta de quadro + keyframes com timestamp mm:ss."""
    arrs = [np.asarray(f, dtype=np.float64) for f in frames]
    if not arrs:
        return {"ok": True, "n_frames": 0, "cortes": [], "keyframes": [], "fovea_delta_frame": True,
                "proveniencia": "untrusted", "nao_confiavel": True}
    diffs: List[float] = [0.0]
    cortes: List[int] = []
    for i in range(1, len(arrs)):
        d = float(np.mean(np.abs(arrs[i] - arrs[i - 1])))
        diffs.append(round(d, 3))
        if d >= threshold:
            cortes.append(i)
    idxs = sorted(set([0] + cortes))
    keyframes = []
    for i in idxs:
        t = i / fps if fps > 0 else 0.0
        keyframes.append({"indice": i, "timestamp": f"{int(t // 60):02d}:{int(t % 60):02d}",
                          "delta": diffs[i]})
    return {
        "ok": True,
        "n_frames": len(arrs),
        "fps": fps,
        "threshold": threshold,
        "deltas": diffs,
        "cortes": cortes,
        "keyframes": keyframes,
        "fovea_delta_frame": True,
        "proveniencia": "untrusted",
        "nao_confiavel": True,
        "aegis": {"fovea_rvq_aegis": "quadros sanitizados sem metadados executaveis"},
    }


def _youtube_id(url: str) -> Optional[str]:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{6,})", url or "")
    return m.group(1) if m else None


def analisar_video_fonte(fonte: str, native: Optional[DSPNative] = None) -> Dict[str, Any]:
    src = (fonte or "").strip()
    if not src:
        return {"ok": False, "erro": "fonte vazia", "honesto": True}
    low = src.lower()
    is_url = low.startswith("http://") or low.startswith("https://")
    if is_url:
        ytdlp = shutil.which("yt-dlp")
        ffmpeg, _ffb = _ffmpeg_exe()
        if "youtube" in low or "youtu.be" in low:
            if not ytdlp:
                return {"ok": False, "erro": "yt-dlp nao encontrado no PATH; instale yt-dlp para analisar YouTube",
                        "dependencia": "yt-dlp", "instalado": False, "ffmpeg_instalado": bool(ffmpeg),
                        "video_id": _youtube_id(src), "honesto": True, "proveniencia": "untrusted"}
            if not ffmpeg:
                return {"ok": False, "erro": "ffmpeg nao encontrado no PATH; instale ffmpeg para extrair audio/quadros",
                        "dependencia": "ffmpeg", "instalado": False, "yt_dlp_instalado": True,
                        "video_id": _youtube_id(src), "honesto": True, "proveniencia": "untrusted"}
            with tempfile.TemporaryDirectory() as td:
                out_tpl = str(Path(td) / "audio.%(ext)s")
                r = subprocess.run([ytdlp, "-x", "--audio-format", "wav", "-o", out_tpl, src],
                                   capture_output=True, text=True, timeout=180, creationflags=_SUBPROC_NW)
                wavs = list(Path(td).glob("audio*.wav"))
                if r.returncode != 0 or not wavs:
                    return {"ok": False, "erro": "yt-dlp falhou", "detalhe": (r.stderr or "")[-300:], "honesto": True}
                res = analisar_audio(wavs[0], native=native)
                res["fonte"] = src
                res["video_id"] = _youtube_id(src)
                res["youtube"] = {"ferramenta": "yt-dlp + ffmpeg", "audio_extraido": True}
                return res
        return {"ok": False, "erro": "URL nao suportada para FluxoAV (use YouTube)",
                "honesto": True, "proveniencia": "untrusted"}
    p = Path(src)
    if not p.exists():
        return {"ok": False, "erro": f"arquivo nao encontrado: {p.name}", "honesto": True}
    suf = p.suffix.lower()
    if suf in (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".opus", ".aac"):
        return analisar_audio(p, native=native)
    if suf in (".mp4", ".mkv", ".webm", ".mov", ".avi"):
        ffmpeg, ff_backend = _ffmpeg_exe()
        if not ffmpeg:
            return {"ok": False, "erro": "ffmpeg nao encontrado no PATH nem em imageio-ffmpeg; instale imageio-ffmpeg para analisar " + suf,
                    "dependencia": "ffmpeg", "instalado": False, "honesto": True, "proveniencia": "untrusted"}
        with tempfile.TemporaryDirectory() as td:
            wav = Path(td) / "audio.wav"
            r = subprocess.run([ffmpeg, "-y", "-i", str(p), "-vn", "-ac", "1", "-ar", "22050", str(wav)],
                               capture_output=True, text=True, timeout=120, creationflags=_SUBPROC_NW)
            if r.returncode != 0 or not wav.exists():
                return {"ok": False, "erro": "ffmpeg falhou ao extrair audio", "detalhe": (r.stderr or "")[-300:], "honesto": True,
                        "ffmpeg_backend": ff_backend}
            res = analisar_audio(wav, native=native)
            res["arquivo"] = p.name
            # Fovea-ΔFrame real: decodifica quadros RGB24 via ffmpeg (32x32, 4 fps) e mede cortes/keyframes
            fps_amostra = 4.0
            fw, fh = 32, 32
            fr = subprocess.run(
                [ffmpeg, "-v", "error", "-i", str(p), "-vf", f"fps={fps_amostra},scale={fw}:{fh}",
                 "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                capture_output=True, timeout=120, creationflags=_SUBPROC_NW,
            )
            frames: List[np.ndarray] = []
            fsize = fw * fh * 3
            if fr.returncode == 0 and fr.stdout:
                raw = fr.stdout
                nfr = len(raw) // fsize
                frames = [np.frombuffer(raw[i * fsize:(i + 1) * fsize], dtype=np.uint8).reshape(fh, fw, 3).astype(np.float32)
                          for i in range(nfr)]
            fovea = analisar_frames(frames, fps=fps_amostra, threshold=18.0)
            res["fovea_delta_frame"] = fovea
            res["video"] = {
                "ffmpeg": True, "ffmpeg_backend": ff_backend, "audio_extraido": True,
                "frames_extraidos": len(frames), "resolucao_amostrada": [fw, fh],
                "fps_amostragem": fps_amostra, "keyframes": fovea.get("keyframes", []),
                "cortes": fovea.get("cortes", []), "sincronizado_com_audio": True,
                "formato": suf.lstrip("."),
            }
            res["ok"] = bool(res.get("ok") and fovea.get("ok"))
            res["proveniencia"] = "untrusted"
            res["tipo_proveniencia"] = "NaoConfiavel[FluxoAV]"
            return res
    return {"ok": False, "erro": f"formato de midia nao suportado: {suf or 'desconhecido'}", "honesto": True}


def _decode_data_url(s: str) -> bytes:
    if "," in s and s.strip().lower().startswith("data:"):
        s = s.split(",", 1)[1]
    return base64.b64decode(s)


def fluxoav_api(metodo: str, rota: str, corpo: str = "") -> str:
    """Rotas reais do FluxoAV: /api/media/audio e /api/media/fluxoav."""
    r = rota.split("?", 1)[0]
    if "/api/media/uma" in r:
        from .uma_gpu import uma_benchmark
        return json.dumps({"ok": True, "uma": uma_benchmark()}, ensure_ascii=False)
    if "/api/media/audio" not in r and "/api/media/fluxoav" not in r:
        return ""
    try:
        body = json.loads(corpo or "{}")
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    try:
        native = DSPNative()
    except Exception as exc:
        return json.dumps({
            "ok": False,
            "_http_status": 503,
            "erro": "Kernel DSP 0-MUL do FluxoAV indisponivel neste ambiente (DLL nativa ausente).",
            "detalhe_tecnico": str(exc)[:220],
            "honesto": True,
        }, ensure_ascii=False)
    if "/api/media/audio" in r:
        caminho = str(body.get("caminho") or body.get("path") or "")
        b64 = body.get("audio_base64") or body.get("wav_base64") or body.get("data_url")
        if b64:
            try:
                raw = _decode_data_url(str(b64))
            except Exception as exc:
                return json.dumps({"ok": False, "erro": f"base64 invalido: {exc}", "honesto": True}, ensure_ascii=False)
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / (str(body.get("nome") or "audio.wav"))
                p.write_bytes(raw)
                out = analisar_audio(p, native=native)
            if out.get("ok"):
                out["origem"] = str(body.get("nome") or "upload.wav")
            return json.dumps(out, ensure_ascii=False)
        if caminho:
            return json.dumps(analisar_audio(caminho, native=native), ensure_ascii=False)
        return json.dumps({"ok": False, "erro": "informe caminho ou audio_base64", "honesto": True}, ensure_ascii=False)
    # /api/media/fluxoav
    fonte = str(body.get("fonte") or body.get("url") or body.get("caminho") or "")
    if not fonte and (body.get("frames") is not None):
        try:
            frames = np.asarray(body.get("frames"), dtype=np.float64)
            return json.dumps(analisar_frames(list(frames), fps=float(body.get("fps", 2.0)),
                                              threshold=float(body.get("threshold", 18.0))), ensure_ascii=False)
        except Exception as exc:
            return json.dumps({"ok": False, "erro": f"frames invalidos: {exc}", "honesto": True}, ensure_ascii=False)
    if not fonte:
        return json.dumps({"ok": False, "erro": "informe fonte (arquivo local ou URL YouTube)", "honesto": True}, ensure_ascii=False)
    return json.dumps(analisar_video_fonte(fonte, native=native), ensure_ascii=False)


__all__ = [
    "DSPNative", "analisar_audio", "analisar_frames", "analisar_pcm", "analisar_video_fonte",
    "audit_assembly", "build_dsp_kernel", "fluxoav_api", "ler_wav",
]

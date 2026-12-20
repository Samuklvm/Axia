import json
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp028 as r


def test_exp028_uma_fluxoav_chronoboot_sarif_excelencia():
    res = r.run_benchmark(write_outputs=False)
    s = res["summary"]
    uma = res["uma_gpu"]
    assert uma["wgsl"]["zero_mul_wgsl"] is True and uma["wgsl"]["mul_ops"] == 0
    assert uma["wgsl"]["subgroup_shuffle"] is True and uma["wgsl"]["lds_lut_fallback"] is True
    assert uma["spirv"]["magic_ok"] is True and uma["spirv"]["valid_header"] is True
    assert uma["kernel"]["mul_instructions_total"] == 0 and uma["kernel"]["zero_mul_assembly"] is True
    assert uma["exact_vs_reference"] is True and uma["zero_mul_total"] is True
    assert uma["telemetry"]["gpu_hardware_measured"] is False
    assert uma["telemetry"]["backend_medido"] == "avx2_fallback_0mul"
    fl = res["fluxoav"]
    assert fl["audio"]["ok"] is True and fl["audio"]["bpm_ok"] is True
    assert fl["audio"]["bpm_erro_abs"] <= 2.0
    assert fl["audio"]["acordes_ok"] is True and fl["audio"]["progressao"] == ["C", "G", "Am"]
    assert fl["audio"]["dsp"]["mul_instructions_total"] == 0 and fl["audio"]["dsp"]["zero_mul_assembly"] is True
    assert fl["audio"]["proveniencia"] == "untrusted"
    assert fl["audio"]["tipo_proveniencia"] == "NaoConfiavel[FluxoAV]"
    assert fl["fovea_delta_frame"]["cortes_ok"] is True
    assert fl["dependencias"]["youtube_sem_ytdlp"]["ok"] is False
    assert fl["dependencias"]["youtube_sem_ytdlp"]["honesto"] is True
    assert fl["dependencias"]["youtube_sem_ytdlp"]["dependencia"] == "yt-dlp"
    cb = res["chronoboot"]
    assert cb["cadeia_ok"] is True and cb["rewind_ok"] is True and cb["reprodutibilidade_bit_exata"] is True
    assert cb["rewind_digest_confere"] is True and cb["anel_ok"] is True and cb["zero_ptrace"] is True
    sa = res["oraculo_sarif"]
    assert sa["ok"] is True and sa["achados_brutos"] == 6 and sa["achados_unicos"] == 5 and sa["deduplicados"] == 1
    assert sa["todas_ferramentas"] == sa["ferramentas_esperadas"]
    assert sa["obrigacoes_total"] == 5 and sa["ancoragem_blake3"]["ancorados_em_arquivo"] == 5
    assert sa["ancoragem_blake3"]["abt_blake3"] > 0 and sa["abt_blake3"] > 0
    assert sa["schema_rejeita_invalido"] is True
    ex = res["excelencia"]
    assert ex["falsos_positivos"] == 0 and ex["falsos_negativos"] == 0 and ex["acuracia_pct"] == 100.0
    assert ex["lut_bytes"] == 512 and ex["mul_ops"] == 0 and ex["div_ops"] == 0
    assert ex["limpo_ok"] is True and ex["sujo_rejeitado"] is True
    assert s["all_gates_ok"] is True
    out = r.OUT / "resultado_exp028_run_02.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["all_gates_ok"] is True
        assert d["summary"]["sarif_abt_blake3"] > 0
        assert (r.OUT / "resumo_exp028_run_02.csv").exists()
    assert (r.RUN01 / "resultado_exp028_run_01.json").exists()


def test_github_bridge_token_isolado_untrusted_e_honesto():
    from axia_lang import github_bridge as G

    # sem gh/token no ambiente => erro honesto, sem fingir sucesso
    with mock.patch.dict("os.environ", {}, clear=True):
        r0 = G.inspect_github({"repo": "Samuklvm/Axia"})
    assert r0["ok"] is False and r0["honesto"] is True and r0["token_exposto"] is False
    assert "gh" in r0["erro"]

    class FakeResp:
        status_code = 200
        def __init__(self, data): self._d = data
        def json(self): return self._d

    token = "ghp_SEGREDO_SUPERSECRETO_123"
    def fake_get(url, headers=None, params=None, timeout=8):
        assert headers["Authorization"] == f"Bearer {token}"
        if url.endswith("/repos/Samuklvm/Axia"):
            return FakeResp({"full_name": "Samuklvm/Axia", "description": "<script>alert(1)</script> repo", "language": "Python", "stargazers_count": 7, "default_branch": "main"})
        if url.endswith("/pulls"):
            return FakeResp([{"number": 6, "title": "PR <b>tok</b> " + token, "state": "open", "user": {"login": "dev"}}])
        if url.endswith("/issues"):
            return FakeResp([{"number": 9, "title": "Issue", "state": "open"}])
        if url.endswith("/actions/runs"):
            return FakeResp({"workflow_runs": [{"name": "CI", "status": "completed", "conclusion": "success", "head_branch": "main"}]})
        return FakeResp({})

    with mock.patch("axia_lang.github_bridge.requests.get", side_effect=fake_get):
        r1 = G.inspect_github({"repo": "Samuklvm/Axia", "token": token})
    assert r1["ok"] is True
    assert r1["token_isolado"] is True and r1["token_exposto"] is False
    assert token not in json.dumps(r1, ensure_ascii=False)
    assert r1["proveniencia"] == "untrusted" and r1["nao_confiavel"] is True
    assert "<script>" not in r1["repositorio"]["descricao"]
    assert "<b>" not in r1["pulls"][0]["titulo"]
    assert r1["ci"][0]["conclusao"] == "success"

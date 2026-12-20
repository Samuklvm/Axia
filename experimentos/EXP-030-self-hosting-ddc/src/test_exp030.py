import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp030 as r


def test_exp030_selfhosting_ddc_stage1_eq_stage2_e_runtime_nativo():
    res = r.run_benchmark(write_outputs=False)
    s = res["summary"]
    assert s["stage0_outputs_equal"] is True
    assert s["stage1_exes_equal"] is True
    assert s["stage1_eq_stage2"] is True and s["ddc_fixed_point"] is True
    assert s["stage1_output_sha256"] == s["stage2_output_sha256"]
    assert len(s["stage1_output_sha256"]) == 64
    assert s["compile_ram_ok"] is True and s["compile_ram_mib"] < 32.0
    assert s["cold_boot_ok"] is True and s["cold_boot_ms"] < 20.0
    assert s["programs_total"] >= 4 and s["programs_ok"] == s["programs_total"]
    assert s["programs_without_python"] is True
    assert s["python_children_during_compile"] is False
    assert s["arith_zero_mul"] is True and s["mul_zero_static_rejects"] is True
    assert s["bilingual_pt_en_ok"] is True and s["blake3_canonical_ok"] is True
    assert s["all_gates_ok"] is True
    assert all(p["executou_sem_python"] and p["ok"] for p in res["programs"])
    out = r.OUT / "resultado_exp030_run_01.json"
    if out.exists():
        d = json.loads(out.read_text(encoding="utf-8"))
        assert d["summary"]["ddc_fixed_point"] is True
        assert (r.OUT / "resumo_exp030_run_01.csv").exists()
        assert (r.OUT / "conclusao.md").exists()
        s1 = r.OUT / "stage1_output.c"
        s2 = r.OUT / "stage2_output.c"
        if s1.exists() and s2.exists():
            h1 = hashlib.sha256(s1.read_bytes()).hexdigest()
            h2 = hashlib.sha256(s2.read_bytes()).hexdigest()
            assert h1 == h2
            # run_01 preservado: hash do artefato historico confere com o proprio JSON
            assert h1 == d["summary"]["stage1_output_sha256"]
            # DDC fresco (versao atual) e bit-exato Stage1 == Stage2 (hash muda com a string de versao)
            assert s["stage1_output_sha256"] == s["stage2_output_sha256"]

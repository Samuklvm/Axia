import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp012 as r

def test_exp012_rpsp_mgg_hogw_slp_walsh_hopf_zero_mul():
    b = r.zig_build()
    assert b["zero_mul_assembly"] and b["mul_instructions_total"] == 0, b
    A = r.trail_a()
    assert A["mgg_matriz_bytes"] == 0 and A["tans_overhead_le_0_05"] is True
    for key in ("NARMA-10", "NARMA-20"):
        assert A[key]["degradacao_fora_janela"] is True, (key, A[key])
    assert max(A["NARMA-10"]["ganho_borda_caos_pct"], A["NARMA-20"]["ganho_borda_caos_pct"]) >= 20.0, A["NARMA-10"]["ganho_borda_caos_pct"]
    B = r.trail_b(r.load_dll("hogw_slp"))
    assert B["slp_error_numerico_exato"] == 0
    assert B["density_bpw"] <= 0.15
    assert B["walsh_paridade_exata_pct"] == 100.0
    assert B["hopf_under_1e_3"] is True
    assert B["menos_somas_que_csr"] is True
    assert B["slp_mais_rapido_que_csr"] is True

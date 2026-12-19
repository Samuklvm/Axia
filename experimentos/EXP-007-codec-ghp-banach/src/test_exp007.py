import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_exp007 as r

def test_exp007_kernel_zero_mul_wavelet_exata_golay_perfeito():
    build = r.zig_build()
    assert build["zero_mul_assembly"] is True, build["mul_examples"]
    assert build["mul_instructions_total"] == 0
    dll = r.load_dll(); bench = r.run_benchmark(dll, n_blocks=80, seed=7)
    assert bench["wavelet53_reconstruction_max_error"] == 0
    assert bench["bpw_sem_kb"] < 0.9063 and bench["bpw_com_kb_4bits"] < 0.9063
    assert bench["bpw_com_kb_4bits"] > 0.5 and bench["bpw_sem_kb"] < bench["bpw_com_kb_4bits"]
    cw, dmin = r.GOLAY
    assert len(cw) == 729 and dmin == 5
    info = {(0,0,0,0,0,0): None}
    for sym in [(0,0,0,0,0,0), (1,0,0,0,0,0), (2,1,0,0,1,2)]:
        code = r.encode_golay_ternary(sym)
        dec, dist = r.decode_nearest(code)
        assert dec == tuple(sym) and dist == 0
    res = Path(r.EXP) / "resultados" / "run_01" / "resultado_exp007_run_01.json"
    if res.exists():
        import json
        d = json.loads(res.read_text(encoding="utf-8"))
        assert d["build"]["mul_instructions_total"] == 0
        assert d["golay"]["n_codewords"] == 729 and d["golay"]["min_distance"] == 5

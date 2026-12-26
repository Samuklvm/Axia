"""O índice da busca preparada só é usado por solicitação explícita."""
from pathlib import Path

import pytest

from axia_lang.parser import parse_file, parse_source
from axia_lang.runtime import Runtime
from axia_lang.typechecker import check_program, AxiaTypeError, AxiaGeometryError


def test_example(tmp_path):
    p = parse_file(Path(__file__).resolve().parents[1] / "examples/cortex_indice_l1.ax")
    check_program(p)
    with Runtime(p, tmp_path) as vm:
        vm.run()
        assert vm.audit["topk_preparado"] == vm.audit["topk_calls"] == 64


@pytest.mark.parametrize("body,error", [
    ("let m = c.preparar_indice_l1(curto);", AxiaGeometryError),
    ("let r = c.topk_l1_preparado(q, q, k=10);", AxiaTypeError),
    ("let m = c.preparar_indice_l1(q); let r = c.topk_l1_preparado(curto, m, k=1);", AxiaGeometryError),
    ('let m = c.preparar_indice_l1(q); let r = c.topk_l1_preparado(q, m, k="3");', AxiaTypeError),
])
def test_shape_and_index_type(body, error):
    src = """importar axia.nucleo;
    fn f(c: CortexQ16 @ cpu.q16(mul=0), q: Tensor[Q16[d=32]], curto: Tensor[Q16[d=8]]) -> Unit {
    """ + body + """ }
    fn principais() -> Unit @ cpu {}"""
    with pytest.raises(error):
        check_program(parse_source(src))

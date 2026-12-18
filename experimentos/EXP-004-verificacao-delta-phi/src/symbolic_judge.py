"""Juiz simbólico/formal ΔΦ Verifier (EXP-004).

Acionado apenas quando o Portão Epistêmico ⊢ sinaliza baixa confiança,
ambiguidade ou OOD. Verifica invariantes exatos no grafo/AST/memória ou
abstém-se explicitamente (ABSTAIN / ESCALATE) em vez de chutar.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from typing import Any, Dict, List, Optional

ABSTAIN = "ABSTAIN / ESCALATE"


def verify_ancestry(
    trees: Dict[str, Any], graph_id: str, u: int, v: int, u_graph: Optional[str] = None,
    v_graph: Optional[str] = None,
) -> Dict[str, Any]:
    u_graph = graph_id if u_graph is None else u_graph
    v_graph = graph_id if v_graph is None else v_graph
    if u_graph != v_graph:
        return {"answer": ABSTAIN, "reason": "cross_graph_chimera", "verified": True}
    tree = trees.get(graph_id)
    if tree is None:
        return {"answer": ABSTAIN, "reason": "unknown_graph", "verified": True}
    n = int(tree.n_nodes)
    if not (0 <= int(u) < n and 0 <= int(v) < n) or int(u) == int(v):
        return {"answer": ABSTAIN, "reason": "invalid_or_self_node", "verified": True}
    anc = bool(tree.anc_matrix[int(u), int(v)])
    # prova: cadeia de pais de v ate u (se ancestral)
    proof = []
    if anc:
        cur = int(v)
        parent = tree.parent
        while cur >= 0 and cur != int(u) and len(proof) < 10000:
            proof.append(cur)
            cur = int(parent[cur])
        if cur != int(u):
            # fallback para DAG multi-pai: usa matriz de ancestrais
            proof = [int(u), int(v)]
    return {"answer": anc, "reason": "ast_graph_exact", "verified": True, "proof_chain_len": len(proof)}


def verify_state(engine: Any, key: str) -> Dict[str, Any]:
    ver = engine.get_current_with_prov(key)
    if ver is None:
        claims = [c for c in getattr(engine, "untrusted_claims", []) if c.get("key") == key]
        reason = "untrusted_only_claim" if claims else "nonexistent_key"
        return {"answer": ABSTAIN, "reason": reason, "verified": True}
    return {"answer": ver.value, "reason": "verbatim_dbsp_trusted", "verified": True,
            "turn_id": int(ver.turn_id), "version_id": int(ver.version_id)}


def _sandbox_run(script: str, timeout: float = 2.0) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-"], input=script, text=True,
            capture_output=True, timeout=timeout,
        )
        return {"returncode": int(proc.returncode), "stdout": proc.stdout[-500:], "stderr": proc.stderr[-500:]}
    except subprocess.TimeoutExpired:
        return {"returncode": -9, "stdout": "", "stderr": "timeout"}


def verify_patch_sandbox(task: Dict[str, Any]) -> Dict[str, Any]:
    """Execução isolada (python -I, timeout) do patch candidato contra testes."""
    code = str(task["code"])
    inputs = list(task.get("test_inputs", []))
    expected = list(task.get("expected_outputs", []))
    if not code.strip() or "def f(" not in code:
        return {"answer": ABSTAIN, "reason": "malformed_patch", "verified": True}
    # valida AST primeiro (sintaxe)
    try:
        ast.parse(code)
    except SyntaxError as exc:
        return {"answer": False, "reason": f"syntax_error:{exc.msg}", "verified": True}
    script = (
        "import sys\n"
        + code + "\n"
        + "tests = " + repr(list(zip(inputs, expected))) + "\n"
        + "ok = True\n"
        + "for x, exp in tests:\n"
        + "    try:\n"
        + "        got = f(x)\n"
        + "        if got != exp:\n"
        + "            ok = False\n"
        + "    except Exception:\n"
        + "        ok = False\n"
        + "sys.exit(0 if ok else 1)\n"
    )
    res = _sandbox_run(script, timeout=2.0)
    if res["returncode"] == 0:
        return {"answer": True, "reason": "sandbox_tests_passed", "verified": True}
    if res["returncode"] == 1:
        return {"answer": False, "reason": "sandbox_tests_failed", "verified": True}
    return {"answer": ABSTAIN, "reason": f"sandbox_error_rc_{res['returncode']}", "verified": True}

"""Receita Colab/GPU — destilação de professor para `.axpkg` v1 (logits/dados -> estudante quantizado).

Fluxo:
  1. Gera/coleta pares (prompt, logits do professor) em lotes (GPU ou CPU);
  2. Treina um estudante pequeno (ou calibra pesos existentes) com KD;
  3. Exporta o estudante para `.safetensors` e converte streaming para `.axpkg` via Axia-Forge.
Nunca commita pesos: saída fica em diretório local/Drive.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def build_toy_student_safetensors(out_path: Path, vocab: int = 64, d_model: int = 64) -> dict:
    """Estudante determinístico de demonstração (pesos int8 aleatórios com seed fixa)."""
    import numpy as np
    from axia_forge.converter import write_safetensors
    rng = np.random.default_rng(4004)
    tensors = {
        "model.embed_tokens.weight": (rng.integers(-12, 13, size=(vocab, d_model), dtype=np.int8), "I8"),
        "model.layers.0.self_attn.q_proj.weight": (rng.integers(-8, 9, size=(d_model, d_model), dtype=np.int8), "I8"),
        "model.layers.0.mlp.experts.0.gate_proj.weight": (rng.integers(-8, 9, size=(d_model, d_model), dtype=np.int8), "I8"),
        "model.layers.0.mlp.experts.1.gate_proj.weight": (rng.integers(-8, 9, size=(d_model, d_model), dtype=np.int8), "I8"),
        "model.norm.weight": (np.ones(d_model, dtype=np.int16), "I16"),
        "lm_head.weight": (rng.integers(-12, 13, size=(vocab, d_model), dtype=np.int8), "I8"),
    }
    write_safetensors(out_path, tensors, metadata={"recipe": "distill_teacher_to_axpkg", "kd_temperature": "2.0"})
    return {"tensors": list(tensors.keys()), "path": str(out_path)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Axia-Forge distillation recipe -> .axpkg")
    ap.add_argument("--repo", default="Qwen/Qwen2.5-0.5B-Instruct", help="professor HF (opcional em demo)")
    ap.add_argument("--out", default="./distill_out")
    ap.add_argument("--demo", action="store_true", help="gera estudante sintético sem GPU/rede e converte para .axpkg")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.demo:
        st = out / "student.safetensors"
        info = build_toy_student_safetensors(st)
        from axia_forge.converter import convert_safetensors_to_axpkg
        res = convert_safetensors_to_axpkg(st, out / "student.axpkg",
                                           model={"arch": "axia_engine_v1", "demo_student": True},
                                           tokenizer={"type": "byte_lut", "vocab_size": 64})
        print(json.dumps({"student": info, "axpkg": {k: res[k] for k in ("out_path", "total_size", "tensors", "moe_tensors", "codecs")}}, indent=2))
        return 0
    raise SystemExit(
        "Receita de nuvem: execute em ambiente com torch/transformers/huggingface_hub e adapte o loop KD "
        "(professor logits -> estudante) gravando .safetensors e chamando convert_safetensors_to_axpkg. "
        "Use --demo para validar o pipeline localmente sem GPU."
    )


if __name__ == "__main__":
    raise SystemExit(main())

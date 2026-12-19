"""Receita Colab/GPU — Axia-Forge: baixa um modelo aberto, ablittera direção de recusa e converte para .axpkg.

Uso típico em célula Colab (GPU opcional; conversão é streaming em CPU):
    !pip install huggingface_hub numpy
    !python axia_forge/cloud_recipes/forge_colab_model.py --repo Qwen/Qwen2.5-0.5B-Instruct --out /content/qwen_axpkg

O script NUNCA envia pesos para lugar algum; o arquivo .axpkg fica no Drive/local do usuário.
`.axpkg` grande não deve ser commitado no repositório (ver .gitignore: *.axpkg, *.safetensors).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> int:
    ap = argparse.ArgumentParser(description="Axia-Forge cloud recipe (Safetensors -> .axpkg v1)")
    ap.add_argument("--repo", default="Qwen/Qwen2.5-0.5B-Instruct", help="HuggingFace repo id")
    ap.add_argument("--out", default="./forge_out", help="diretório de saída")
    ap.add_argument("--out-name", default="model.axpkg")
    ap.add_argument("--max-shards", type=int, default=0, help="0 = todos")
    ap.add_argument("--abliterate", action="store_true", help="aplicar abliteration antes de converter")
    ap.add_argument("--direction-file", default="", help=".npy com direção de recusa (opcional)")
    ap.add_argument("--lam", type=float, default=1.0)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    weights_dir = out_dir / "weights_safetensors"
    weights_dir.mkdir(exist_ok=True)

    from huggingface_hub import snapshot_download
    local = snapshot_download(
        repo_id=args.repo,
        local_dir=str(weights_dir),
        allow_patterns=["*.safetensors", "*.json", "*.txt", "tokenizer*"],
    )
    shards = sorted(Path(local).rglob("*.safetensors"))
    if args.max_shards > 0:
        shards = shards[: args.max_shards]
    if not shards:
        raise SystemExit("nenhum .safetensors encontrado no snapshot")

    if args.abliterate:
        if not args.direction_file:
            raise SystemExit("--abliterate exige --direction-file (vetor .npy da direção de recusa)")
        import numpy as np
        from axia_forge.abliterate import abliterate_safetensors_file
        direction = np.load(args.direction_file)
        ab_dir = out_dir / "weights_abliterated"
        ab_dir.mkdir(exist_ok=True)
        new_shards = []
        for s in shards:
            dst = ab_dir / s.name
            rep = abliterate_safetensors_file(s, direction, out_path=dst, lam=args.lam)
            print(json.dumps({"shard": s.name, "modified": rep["tensors_modified"],
                              "max_residual": rep["max_residual_ratio"],
                              "min_orth_pct": rep["min_orthogonal_energy_preserved_pct"]}, ensure_ascii=False))
            new_shards.append(dst)
        shards = new_shards

    tokenizer = {}
    for cand in ("tokenizer.json", "vocab.json"):
        p = Path(local) / cand
        if p.exists():
            try:
                tokenizer = {"type": cand, "path": cand, "json": json.loads(p.read_text(encoding="utf-8"))}
                break
            except Exception:
                pass
    model_cfg = {}
    cfg_path = Path(local) / "config.json"
    if cfg_path.exists():
        try:
            model_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            model_cfg = {}

    from axia_forge.converter import convert_safetensors_to_axpkg
    res = convert_safetensors_to_axpkg(
        shards, out_dir / args.out_name,
        model={"source_repo": args.repo, "hf_config": model_cfg},
        tokenizer=tokenizer,
    )
    print(json.dumps({k: res[k] for k in ("out_path", "total_size", "tensors", "moe_tensors", "codecs", "sha256")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

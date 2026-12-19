"""Colab T4: projecoes de adaptacao CLS-Lie sobre W_Q/W_K/W_V/W_O (script pronto, nao roda na CPU local).
Uso: python colab_lie_projections.py --model Qwen/Qwen2.5-0.5B"""
import argparse, torch
from transformers import AutoModelForCausalLM

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--model", default="Qwen/Qwen2.5-0.5B"); args = ap.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=torch.float16).to(device)
    for layer in model.model.layers:
        for name in ("q_proj", "k_proj", "v_proj", "o_proj"):
            m = getattr(layer.self_attn, name)
            W = m.weight.data.float()
            # projecao por cisalhamentos (I + N_a) de baixo posto; aplica em bf16/fp16
            for _ in range(4):
                N = torch.triu(torch.randn_like(W) * 0.01, diagonal=1)
                W = W + N @ W
            m.weight.data.copy_(W.to(m.weight.dtype))
        break  # exemplo em 1 camada; remover break para todas
    model.save_pretrained("cls_lie_projections")

if __name__ == "__main__":
    main()
